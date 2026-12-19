"""
Maestro Safety & Supervisory Backend (EU Machinery Regulation 2023/1230 Aligned)
- Tamper-evident SHA-256 hash-chained audit ledger (Annex III §1.1.9 & §1.2.1)
- Smart escalation grouping: brief hand passes recover locally; persistent/repeated
  intrusions group into ONE supervisor alert requiring explicit safe resume.
- Live Web Dashboard at http://127.0.0.1:8000 (100% offline-safe for OGR Torino demo)
"""

import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn


class MaestroState:
    def __init__(self, log_path: Path):
        self.lock = threading.Lock()
        self.log_path = log_path
        self.events: List[Dict[str, Any]] = []
        self.prev_hash = "0" * 64

        # Live cobot station state
        self.robot_id = "KUKA-LBR-iisy-6-R1300 (Lab Station 1)"
        self.zone_state = "SAFE"  # SAFE | APPROACH | INTRUSION
        self.robot_paused = False
        self.resume_locked = False  # True when supervisor must confirm resume
        self.bridge_mode = "iiqworks_click"
        self.cameras_active: List[str] = []
        self.intrusion_timestamps: List[float] = []
        self.intrusion_started_at: Optional[float] = None
        self.escalated_for_current = False

        # Counters for Morning Brief / Shift KPIs
        self.stats = {
            "total_vision_checks": 0,
            "approach_warnings_suppressed": 0,
            "brief_stops_auto_recovered": 0,
            "grouped_supervisor_alerts": 0,
            "hardware_torque_events": 0,
            "missed_hazards": 0,
            "tubes_protected": 0,
        }
        self.pending_command: Optional[str] = None  # "RESUME" | "STOP" from Web UI

        self.log_event(
            "SYSTEM_START",
            "INFO",
            "Maestro Double-Safety Guardian initialized (Layer 1: Multi-Camera Vision Pre-Stop | Layer 2: KUKA LBR iisy 6 Torque Safety PLC untouched)",
            {"eu_reg": "EU 2023/1230 Annex III §1.2.1 & §1.1.9", "art18_modification": False},
        )

    def _compute_hash(self, entry_without_hash: Dict[str, Any]) -> str:
        canonical = json.dumps(entry_without_hash, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def log_event(
        self,
        event_type: str,
        severity: str,
        message: str,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        with self.lock:
            entry = {
                "seq": len(self.events) + 1,
                "ts_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "robot_id": self.robot_id,
                "event_type": event_type,
                "severity": severity,
                "message": message,
                "meta": meta or {},
                "prev_hash": self.prev_hash,
            }
            entry_hash = self._compute_hash(entry)
            entry["sha256"] = entry_hash
            self.prev_hash = entry_hash
            self.events.append(entry)
            payload = json.dumps(self.events, indent=2)
            threading.Thread(target=self._flush_disk, args=(payload,), daemon=True).start()
            return entry

    def _flush_disk(self, payload: str):
        try:
            self.log_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def verify_chain(self) -> Dict[str, Any]:
        with self.lock:
            expected_prev = "0" * 64
            for item in self.events:
                if item.get("prev_hash") != expected_prev:
                    return {"valid": False, "broken_at_seq": item.get("seq"), "total_entries": len(self.events)}
                copy = {k: v for k, v in item.items() if k != "sha256"}
                if self._compute_hash(copy) != item.get("sha256"):
                    return {"valid": False, "broken_at_seq": item.get("seq"), "total_entries": len(self.events)}
                expected_prev = item["sha256"]
            return {"valid": True, "total_entries": len(self.events), "head_hash": expected_prev[:16]}

    def pop_pending_command(self) -> Optional[str]:
        with self.lock:
            cmd = self.pending_command
            self.pending_command = None
            return cmd

    def request_command(self, cmd: str, visibility_verified: bool = False) -> Dict[str, Any]:
        with self.lock:
            cmd = cmd.upper()
            if cmd == "RESUME":
                if self.zone_state == "INTRUSION":
                    return {
                        "ok": False,
                        "reason": "BLOCKED (EU 2023/1230 §1.2.1 / §3.2.4): Hand still inside safety zone!",
                    }
                if not visibility_verified:
                    return {
                        "ok": False,
                        "reason": "BLOCKED (EU 2023/1230 §3.2.4): Supervisor must confirm direct/indirect visibility before remote Start/Resume.",
                    }
                self.pending_command = "RESUME"
                self.resume_locked = False
                return {"ok": True, "action": "RESUME_QUEUED"}
            if cmd == "STOP":
                self.pending_command = "STOP"
                self.resume_locked = True
                return {"ok": True, "action": "STOP_QUEUED"}
            # Any non-whitelisted command is explicitly rejected per §3.2.4!
            return {
                "ok": False,
                "reason": f"BLOCKED (EU 2023/1230 §3.2.4): Remote command '{cmd}' is forbidden. Only STOP, SAFE_STATE, or visibility-verified RESUME are permitted.",
            }

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "robot_id": self.robot_id,
                "zone_state": self.zone_state,
                "robot_paused": self.robot_paused,
                "resume_locked": self.resume_locked,
                "bridge_mode": self.bridge_mode,
                "cameras_active": list(self.cameras_active),
                "stats": dict(self.stats),
                "recent_events": list(reversed(self.events[-20:])),
                "audit_total": len(self.events),
                "head_hash": self.prev_hash[:16],
            }


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Maestro · EU 2027 Cobot Safety Console</title>
<style>
  * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, sans-serif; }
  body { margin: 0; background: #0b1020; color: #e8eefc; padding: 20px; }
  .top { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #223052; padding-bottom: 14px; margin-bottom: 18px; }
  .badge { padding: 6px 12px; border-radius: 999px; font-weight: 700; font-size: 13px; letter-spacing: .5px; }
  .b-safe { background: #103b2a; color: #4ade80; border: 1px solid #22c55e; }
  .b-warn { background: #42300b; color: #facc15; border: 1px solid #eab308; }
  .b-stop { background: #4c1118; color: #fb7185; border: 1px solid #f43f5e; animation: pulse 1s infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .6; } }
  .grid { display: grid; grid-template-columns: 1.1fr 1fr; gap: 16px; }
  .card { background: #121a31; border: 1px solid #233154; border-radius: 12px; padding: 16px; }
  h2 { margin: 0 0 12px; font-size: 16px; color: #93c5fd; text-transform: uppercase; letter-spacing: .6px; }
  .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 14px; }
  .kpi { background: #0d1427; border: 1px solid #1e2a4a; border-radius: 8px; padding: 10px; text-align: center; }
  .kpi .num { font-size: 24px; font-weight: 800; color: #fff; }
  .kpi .lbl { font-size: 11px; color: #94a3b8; margin-top: 2px; }
  .controls { display: flex; flex-direction: column; gap: 10px; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  button { border: none; border-radius: 8px; padding: 10px 14px; font-weight: 700; cursor: pointer; font-size: 13px; }
  .btn-stop { background: #e11d48; color: white; }
  .btn-resume { background: #16a34a; color: white; }
  .btn-illegal { background: #334155; color: #fca5a5; border: 1px dashed #f43f5e; }
  .btn-verify { background: #2563eb; color: white; }
  #feedback { padding: 10px; border-radius: 8px; font-size: 13px; display: none; }
  .fb-ok { background: #0f3626; color: #86efac; border: 1px solid #22c55e; }
  .fb-err { background: #451018; color: #fda4af; border: 1px solid #f43f5e; }
  .log { max-height: 360px; overflow-y: auto; font-family: Consolas, monospace; font-size: 12px; }
  .ev { padding: 7px 8px; border-bottom: 1px solid #1c2744; }
  .ev-CRITICAL, .ev-ALERT { border-left: 3px solid #f43f5e; background: rgba(244,63,94,.08); }
  .ev-WARNING { border-left: 3px solid #eab308; }
  .ev-INFO { border-left: 3px solid #38bdf8; }
  .hash { color: #64748b; font-size: 11px; }
  label { font-size: 13px; color: #cbd5e1; display: flex; align-items: center; gap: 8px; cursor: pointer; }
</style>
</head>
<body>
  <div class="top">
    <div>
      <div style="font-size:20px;font-weight:800;">MAESTRO · Double-Safety Cobot Supervisor</div>
      <div style="font-size:12px;color:#94a3b8;">KUKA LBR iisy 6 R1300 (Test-Tube Cell) · EU Machinery Reg (EU) 2023/1230 Aligned · Zero Art. 18 PLC Modification</div>
    </div>
    <div id="statusBadge" class="badge b-safe">SAFE · RUNNING</div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>Live Supervisory Controls (§3.2.4 & §1.2.1 Guardrail)</h2>
      <div class="kpis">
        <div class="kpi"><div class="num" id="kRecover">0</div><div class="lbl">Local Safe Recoveries<br>(No Human Woken)</div></div>
        <div class="kpi"><div class="num" id="kAlerts">0</div><div class="lbl">Grouped Supervisor<br>Escalations</div></div>
        <div class="kpi"><div class="num" id="kMissed">0</div><div class="lbl">Missed Hand<br>Hazards</div></div>
      </div>
      <div class="controls">
        <label>
          <input type="checkbox" id="visCheck" />
          <span><strong>EU §3.2.4 Visibility Check:</strong> I confirm direct/indirect camera view of the test-tube workspace is clear & protective devices are active.</span>
        </label>
        <div class="row">
          <button class="btn-stop" onclick="sendCmd('STOP')">HOLD / SAFE STOP</button>
          <button class="btn-resume" onclick="sendCmd('RESUME')">SAFE RESUME</button>
          <button class="btn-illegal" onclick="sendCmd('OVERRIDE_SPEED_200')">Test Forbidden Remote Override</button>
          <button class="btn-verify" onclick="verifyChain()">Verify SHA-256 Chain (§1.1.9)</button>
        </div>
        <div id="feedback"></div>
        <div style="font-size:12px;color:#94a3b8;margin-top:6px;">
          <strong>Double Safety Architecture:</strong><br/>
          • <b>Layer 1 (Contactless Pre-Stop):</b> Dynamic multi-camera (Smartphone/PC) MediaPipe Hand Guard halts pick-and-place <i>before</i> contact.<br/>
          • <b>Layer 2 (Hardware Safety):</b> KUKA LBR iisy 6 R1300 certified 6-axis joint torque safety controller (PL d / Cat. 3) remains untouched.
        </div>
      </div>
    </div>

    <div class="card">
      <h2>Tamper-Evident Audit Ledger (§1.1.9 / §1.2.1) — Head: <span id="headHash">-</span></h2>
      <div class="log" id="logList"></div>
    </div>
  </div>

<script>
async function sendCmd(cmd) {
  const vis = document.getElementById('visCheck').checked;
  const r = await fetch(`/api/command?cmd=${encodeURIComponent(cmd)}&visibility_verified=${vis}`, { method: 'POST' });
  const d = await r.json();
  const fb = document.getElementById('feedback');
  fb.style.display = 'block';
  if (d.ok) {
    fb.className = 'fb-ok';
    fb.textContent = 'ALLOWED: ' + d.action;
  } else {
    fb.className = 'fb-err';
    fb.textContent = d.reason;
  }
}
async function verifyChain() {
  const r = await fetch('/api/verify');
  const d = await r.json();
  const fb = document.getElementById('feedback');
  fb.style.display = 'block';
  fb.className = d.valid ? 'fb-ok' : 'fb-err';
  fb.textContent = d.valid
    ? `AUDIT CHAIN INTACT (§1.1.9): ${d.total_entries} SHA-256 linked records verified (head ${d.head_hash}...).`
    : `TAMPERING DETECTED at sequence #${d.broken_at_seq}!`;
}
async function poll() {
  try {
    const r = await fetch('/api/state');
    const d = await r.json();
    document.getElementById('kRecover').textContent = d.stats.brief_stops_auto_recovered;
    document.getElementById('kAlerts').textContent = d.stats.grouped_supervisor_alerts;
    document.getElementById('kMissed').textContent = d.stats.missed_hazards;
    document.getElementById('headHash').textContent = d.head_hash + '…';

    const b = document.getElementById('statusBadge');
    if (d.zone_state === 'INTRUSION' || d.robot_paused) {
      b.className = 'badge b-stop';
      b.textContent = d.resume_locked ? 'STOPPED · SUPERVISOR CONFIRM REQUIRED' : 'SAFETY HOLD · HAND IN ZONE';
    } else if (d.zone_state === 'APPROACH') {
      b.className = 'badge b-warn';
      b.textContent = 'APPROACH · SSM WARNING';
    } else {
      b.className = 'badge b-safe';
      b.textContent = 'SAFE · COBOT OPERATING';
    }

    const list = document.getElementById('logList');
    list.innerHTML = d.recent_events.map(e => `
      <div class="ev ev-${e.severity}">
        <div><b>#${e.seq} [${e.event_type}]</b> ${e.message}</div>
        <div class="hash">${e.ts_utc} · sha256:${e.sha256.slice(0,16)}…</div>
      </div>
    `).join('');
  } catch (err) {}
}
setInterval(poll, 400);
poll();
</script>
</body>
</html>
"""


def create_app(state: MaestroState) -> FastAPI:
    app = FastAPI(title="Maestro EU 2027 Safety Console")

    @app.get("/", response_class=HTMLResponse)
    def index():
        return DASHBOARD_HTML

    @app.get("/api/state")
    def get_state():
        return JSONResponse(state.snapshot())

    @app.post("/api/command")
    def post_command(cmd: str, visibility_verified: bool = False):
        res = state.request_command(cmd, visibility_verified=visibility_verified)
        if not res["ok"]:
            state.log_event("POLICY_BLOCKED", "ALERT", res["reason"], {"attempted_cmd": cmd})
        else:
            state.log_event("SUPERVISOR_CMD", "INFO", f"Supervisor issued compliant command: {cmd}", {"visibility_verified": visibility_verified})
        return JSONResponse(res)

    @app.get("/api/verify")
    def get_verify():
        return JSONResponse(state.verify_chain())

    @app.get("/api/export")
    def get_export():
        return JSONResponse({"compliance_standard": "EU 2023/1230 Annex III §1.1.9 & §1.2.1", "records": state.events})

    return app


def start_dashboard_thread(state: MaestroState, host: str = "127.0.0.1", port: int = 8000):
    app = create_app(state)
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    return server
