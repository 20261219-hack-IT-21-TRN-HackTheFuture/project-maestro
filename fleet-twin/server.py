"""MAESTRO live demo: one web page at http://localhost:8080
MuJoCo runs the physics and sensors here; the browser draws the warehouse with three.js from MuJoCo's own model.
python server.py [--port 8080]"""
import argparse, json, os, threading, time, urllib.request
from pathlib import Path
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import night
import sim as S

HERE = Path(__file__).parent
(HERE / "outputs").mkdir(exist_ok=True)
SIM = S.Maestro(telemetry_path=str(HERE / "outputs" / "telemetry.jsonl"))
LOCK = threading.Lock()
CTRL = {"paused": False}
MANIFEST = json.dumps(SIM.manifest())
app = FastAPI()
app.add_middleware(GZipMiddleware, minimum_size=2000)
app.mount("/vendor", StaticFiles(directory=HERE / "web" / "vendor"), name="vendor")
app.mount("/js", StaticFiles(directory=HERE / "web" / "js"), name="js")
app.mount("/pitch", StaticFiles(directory=HERE / "web" / "pitch", html=True), name="pitch")  # HTML deck, embeds the twin at /


class Cmd(BaseModel):
    text: str = ""
    approve: bool = True
    alert_id: int | None = None
    hold: float = 1.0


@app.get("/")
def index():
    return FileResponse(HERE / "web" / "v2.html")


@app.get("/v1")
def index_v1():  # previous layout, kept as a fallback
    return FileResponse(HERE / "web" / "index.html")


@app.get("/api/model")
def model():
    return Response(MANIFEST, media_type="application/json")


@app.get("/api/state")
def state():
    with LOCK:
        s = SIM.snapshot()
        s["audit"]["verified"] = SIM.verify_audit()
    s["paused"] = CTRL["paused"]
    return s


@app.post("/api/command")
def command(c: Cmd):
    with LOCK:
        return {"ok": SIM.command(c.text)}


@app.get("/v2")
def index_v2():
    return FileResponse(HERE / "web" / "v2.html")


def _status():
    open_ = [a for a in SIM.alerts if a["status"] == "open"]
    moving = sum(r["state"] in ("GO", "SLOW", "REASSIGNED") for r in SIM.robots.values())
    if open_:
        a = open_[0]
        return f"One decision waits for you: {a['title']}. {a['suggestion']}"
    return f"Nothing needs you. {moving} robots moving, {SIM.handled} events handled on their own, audit chain verified."


@app.post("/api/ask")
def ask(c: Cmd):
    """Text or voice command → action + short reply. English and Italian keywords."""
    t = f" {c.text.lower().strip()} "
    has = lambda *w: any(x in t for x in w)
    open_ = [a for a in SIM.alerts if a["status"] == "open"]
    with LOCK:
        if has("reset", "restart", "ricomincia"):
            SIM.reset()
            return {"reply": "Scenario reset. All robots are parked.", "cam": "overview"}
        if has("decline", "reject", "rifiuta", "annulla", " no "):
            if not open_:
                return {"reply": "Nothing is waiting for a decision."}
            SIM.decide(False, open_[0]["id"])
            return {"reply": "Declined. AMR 01 keeps its mission." if open_[0]["kind"] != "cobot" else "Cobot 04 stays on hold for maintenance."}
        if has("approve", "send", "resume", "confirm", " yes ", "approva", "manda", "conferma", "riprendi", " sì ", " si "):
            if not open_:
                return {"reply": "Nothing is waiting for a decision."}
            a = open_[0]
            if not SIM.decide(True, a["id"]):
                return {"reply": "I can't resume Cobot 04: a hand is still inside the stop zone.", "cam": "cobot"}
            return {"reply": "Resuming Cobot 04. The zone is clear.", "cam": "cobot"} if a["kind"] == "cobot" else \
                   {"reply": "Sending AMR 01 to check the cable from the ground. The drone stays on hold.", "cam": "aisle"}
        rover_x = next(r["position"][0] for r in SIM.snapshot()["robots"] if r["key"] == "rover")
        if has("cable", "cavo", "filo"):  # scenario 2: needs the aisle mission; restart it if it already ran
            if SIM.mission_t0 is not None and any(a["kind"] != "cobot" for a in SIM.alerts):
                SIM.reset()
            SIM.mission_t0 is None and SIM.command("Maestro, check aisle 04")
            return {"reply": "Drone 02 flies aisle 04 and finds a cable hanging at 2.6 m. It holds in place and asks you once.", "follow": "drone"}
        if has("person", "worker", "someone", "persona", "operaio", "qualcuno"):  # scenario 1
            if SIM.mission_t0 is not None and rover_x > 8.0:  # AMR already past the crossing: replay from the start
                SIM.reset()
            if SIM.mission_t0 is None:
                SIM.command("Maestro, check aisle 04")  # schedules the person crossing in front of AMR 01
            else:
                SIM.trigger_worker()
            return {"reply": "A person steps into aisle 04. AMR 01 slows, stops, and resumes once they pass. Nobody is woken.", "cam": "cross"}
        if has("hand", "mano"):  # scenario 3
            brief = has("brief", "quick", "breve", "veloce")
            SIM.hand(1.0 if brief else 7.0)
            return {"reply": "Brief hand near Cobot 04: it stops without contact and resumes on its own." if brief else
                     "An operator's hand stays near Cobot 04. It stops without contact, locks, and asks you once. Resume is refused while the hand is there.", "cam": "cobot"}
        if has("aisle", "corsia", "inspect", "ispezion", "check", "controlla"):
            if not SIM.command("Maestro, check aisle 04"):
                return {"reply": "Aisle 04 inspection is already running."}
            return {"reply": "On it. AMR 01 and Drone 02 are inspecting aisle 04. I'll wake you only if a decision is needed.", "cam": "aisle"}
        if has("lidar", "sensor", "sensore", "guasto", "fault"):
            SIM.fail_lidar(2.0)
            return {"reply": "AMR 01 lost its LiDAR. Controlled stop until the data comes back.", "cam": "aisle"}
        if has("brief", "report", "morning", "rapporto", "riepilogo", "night", "notte"):
            return {"reply": "", "brief": True}
        if has("cobot", "arm", "braccio"):
            return {"reply": "Showing the cobot sorting cell.", "cam": "cobot"}
        if has("drone"):
            return {"reply": "Showing Drone 02.", "cam": "drone"}
        if has("overview", "panoramica", "warehouse", "magazzino"):
            return {"reply": "Showing the whole warehouse.", "cam": "overview"}
        if has("status", "what", "how", "stato", "situazione", "come va", "cosa"):
            return {"reply": _status()}
    return {"reply": "Try: check aisle four, status, approve, decline, or morning brief."}


def _xi_key():  # ElevenLabs key: env var or a local file that never goes to git
    f = HERE / ".elevenlabs_key"
    return os.environ.get("ELEVENLABS_API_KEY") or (f.read_text().strip() if f.exists() else "")


@app.post("/api/tts")
def tts(c: Cmd):
    key = _xi_key()
    if not key:
        return Response(status_code=204)  # page falls back to the browser voice
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
                                 data=json.dumps({"text": c.text[:600], "model_id": "eleven_flash_v2_5"}).encode(),
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return Response(r.read(), media_type="audio/mpeg")
    except Exception as e:
        return Response(f"ElevenLabs error: {e}", status_code=502)


@app.post("/api/decision")
def decision(c: Cmd):
    with LOCK:
        return {"ok": SIM.decide(c.approve, c.alert_id)}


@app.post("/api/worker")
def worker():
    with LOCK:
        SIM.trigger_worker()
    return {"ok": True}


@app.post("/api/hand")
def hand(c: Cmd):
    with LOCK:
        SIM.hand(c.hold)
    return {"ok": True}


@app.post("/api/fail_lidar")
def fail_lidar():
    with LOCK:
        SIM.fail_lidar(2.0)
    return {"ok": True}


@app.post("/api/reset")
def reset():
    with LOCK:
        SIM.reset()
    return {"ok": True}


@app.post("/api/pause")
def pause():
    CTRL["paused"] = not CTRL["paused"]
    return {"paused": CTRL["paused"]}


@app.get("/api/night")
def night_shift(nights: int = 200, seed: int = 42):
    with LOCK:
        live = [f"{a['title']} · {a['obstacle']}" for a in SIM.alerts if a["status"] != "approved"]
    return night.run(nights=nights, seed=seed, live_items=live)


def loop():
    start, k = time.monotonic(), 0
    while True:
        if not CTRL["paused"]:
            with LOCK:
                SIM.tick()
        k += 1
        delay = start + k / S.CTRL_HZ - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        else:
            start, k = time.monotonic(), 0  # fell behind: resync, don't sprint


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)  # 8000 is taken by cobot-vision-safety's console
    a = ap.parse_args()
    threading.Thread(target=loop, daemon=True).start()
    print(f"MAESTRO: http://localhost:{a.port}")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
