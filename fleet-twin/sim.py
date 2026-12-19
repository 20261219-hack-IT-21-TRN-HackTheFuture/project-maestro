"""MAESTRO core: MuJoCo physics at 600 Hz, controllers at 30 Hz, decisions from simulated sensors only.
Ground truth (person positions) is used for logging and the safety check, never for decisions."""
import hashlib, json, math, time
import numpy as np
import mujoco
import scene

PHYS_HZ, CTRL_HZ = 600, 30
NSTEP, DT = PHYS_HZ // CTRL_HZ, 1 / CTRL_HZ
COLORS = {"IDLE": "#94A3B8", "GO": "#22C55E", "SLOW": "#F59E0B", "STOP": "#EF4444", "HOLD": "#F97316",
          "WAITING_APPROVAL": "#F97316", "REASSIGNED": "#06B6D4", "INSPECTING": "#06B6D4", "LOADING": "#94A3B8",
          "COMPLETED": "#10B981", "SENSOR_FAILURE": "#EF4444"}
LIDAR_RANGE = 9.0
_A = np.radians(np.linspace(-90, 90, 181))
LIDAR_DIRS = np.stack([np.cos(_A), np.sin(_A), np.zeros_like(_A)], 1)
_H, _V = np.radians(np.linspace(-4, 4, 5)), np.radians(np.linspace(-3, 3, 5))
DEPTH_DIRS = np.array([[math.cos(v) * math.cos(h), math.cos(v) * math.sin(h), math.sin(v)] for v in _V for h in _H])
SLOW_ZONE, STOP_ZONE = (5.0, 0.9), (3.0, 0.65)  # (metres ahead, half-width) in the AMR frame; rack faces at 1.95 m
ROVER = dict(cruise=1.15, slow=0.45, acc=0.9, brake=1.5)
DRONE = dict(cruise=1.25, slow=0.7, acc=1.0, brake=1.5, slow_at=3.0, hold_at=2.0, persist=3.0)
COBOT = dict(warn=1.3, stop=0.7, clear=1.5, escalate=5.5, repeats=5, window=30.0)  # same rules as cobot-vision-safety
WORKER_SPEED, WORKER_Y0, WORKER_Y1 = 0.8, -5.6, 3.4
STATION_MISSION = "inspect_station_18m"
POSES = {"home": [0, 0.3, 0, -1.6, 0, 1.0, 0],
         "pick_up": [0.711, 0.817, 0, -0.621, 0, 0.81, 0], "pick": [0.711, 0.991, 0, -0.872, 0, 0.882, 0],
         "place_up": [-2.373, 1.234, 0, 0.069, 0, -0.019, 0], "place": [-2.373, 1.237, 0, -0.336, 0, 0.617, 0]}
CYCLE = ["home", "pick_up", "pick", "pick_up", "place_up", "place", "place_up"]
SEG_T = 1.3
HAND_REST, HAND_REACH = np.array([37.13, 1.54, 0.86]), np.array([35.93, 0.72, 0.86])  # reach: palm on the belt, beside the pick tote
OPERATOR_REST, OPERATOR_REACH = np.array([37.25, 1.3, 0.0]), np.array([36.56, 0.62, 0.0])
REACH_T = 0.9


def _rgba(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [1.0]


class Maestro:
    def __init__(self, worker_delay=0.5, telemetry_path=None):
        self.model = m = scene.build_model()
        self.data = mujoco.MjData(m)
        nid = lambda t, n: mujoco.mj_name2id(m, t, n)
        J, A, B = mujoco.mjtObj.mjOBJ_JOINT, mujoco.mjtObj.mjOBJ_ACTUATOR, mujoco.mjtObj.mjOBJ_BODY
        self.q = {k: m.jnt_qposadr[nid(J, f"{k}_x")] for k in ("rover", "drone", "shuttle")}
        self.act = {k: nid(A, f"{k}_v") for k in ("rover", "drone", "shuttle")}
        self.arm_q = [m.jnt_qposadr[nid(J, f"cobot_joint{i}")] for i in range(1, 8)]
        self.arm_act = [nid(A, f"cobot_actuator{i}") for i in range(1, 8)]
        self.arm_links = [nid(B, f"cobot_link{i}") for i in range(3, 8)]
        self.body = {k: nid(B, k) for k in ("rover", "drone", "shuttle", "worker", "hand", "operator")}
        self.body["cobot"] = nid(B, "cobot_base")
        self.led = {k: nid(mujoco.mjtObj.mjOBJ_GEOM, f"{k}_led") for k in ("rover", "drone", "shuttle")}
        self.site = {"rover": nid(mujoco.mjtObj.mjOBJ_SITE, "rover_lidar"), "drone": nid(mujoco.mjtObj.mjOBJ_SITE, "drone_depth")}
        self.mocap = {k: m.body_mocapid[self.body[k]] for k in ("worker", "hand", "operator")}
        self.moving = [b for b in range(1, m.nbody) if m.body_weldid[b] != 0 or m.body_mocapid[b] >= 0]  # mocap bodies count as welded
        self.worker_delay = worker_delay
        self.telemetry_path = telemetry_path
        self.reset()

    # ------------------------------------------------------------------ lifecycle
    def reset(self):
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[self.arm_q] = POSES["home"]
        self.data.ctrl[self.arm_act] = POSES["home"]
        mujoco.mj_forward(self.model, self.data)
        self.robots = {
            "rover": dict(id="amr_01", type="amr", state="IDLE", mission=None, goal=scene.AISLE_LEN, v=0.0, clear=0.0,
                          scans=0, stopped_logged=False),
            "drone": dict(id="drone_02", type="drone", state="IDLE", mission=None, goal=scene.AISLE_LEN, v=0.0,
                          hold_t=0.0, obstacle=None),
            "shuttle": dict(id="amr_03", type="amr", state="GO", mission="tote_shuttle_aisle_05", v=0.0, dir=-1.0, wait=0.0),
            "cobot": dict(id="cobot_04", type="cobot", state="GO", mission="sorting_pick_place", seg=0, u=0.0,
                          stop_t=0.0, clear=0.0, picks=0, hits=[], prox=None),
        }
        self.events, self.alerts, self.audit = [], [], []
        self.mission_t0 = self.worker_t0 = None
        self.hand_plan = None
        self.lidar_fail_until = -1.0
        self.lidar_pts = np.zeros((0, 2))
        self.worker_seen = False
        self.min_clearance = math.inf
        self.ticks = self.missed = 0
        self.phys_ms = self.ctrl_ms = 0.0
        self.result = None
        self.handled = 0
        if self.telemetry_path:
            open(self.telemetry_path, "w").close()
        self._log("system", "Warehouse twin ready · physics 600 Hz · control 30 Hz")

    @property
    def t(self):
        return self.data.time

    def _log(self, who, msg, handled=False):
        e = {"t": round(self.t, 2), "robot": who, "msg": msg}
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        h = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()
        self.audit.append({**e, "prev": prev, "hash": h})  # tamper-evident chain, as in cobot-vision-safety
        self.events.append(e)
        self.handled += handled

    def verify_audit(self):
        prev = "0" * 64
        for a in self.audit:
            e = {k: a[k] for k in ("t", "robot", "msg")}
            if a["prev"] != prev or hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest() != a["hash"]:
                return False
            prev = a["hash"]
        return True

    # ------------------------------------------------------------------ operator / scenario API
    def command(self, text):
        s = text.lower()
        if "aisle" in s and any(w in s for w in ("four", " 4", "04")):
            if self.mission_t0 is not None:
                self._log("operator", "Aisle 04 inspection already running")
                return False
            self.mission_t0 = self.t
            self.worker_t0 = self.t + self.worker_delay
            for k in ("rover", "drone"):
                self.robots[k].update(state="GO", mission="inspect_aisle_04", goal=scene.AISLE_LEN)
            self._log("operator", f"“{text.strip()}” → mission inspect_aisle_04: amr_01 + drone_02")
            return True
        self._log("operator", f"“{text.strip()}” not understood · try “Maestro, check aisle four”")
        return False

    def trigger_worker(self):
        self.worker_t0 = self.t
        self._log("scenario", "Worker steps out of the cross-aisle into aisle 04")

    def hand(self, hold=1.0):
        self.hand_plan = (self.t, hold)
        self._log("scenario", f"Operator reaches towards the cobot ({'brief' if hold < 3 else 'and stays'})")

    def fail_lidar(self, seconds=2.0):
        self.lidar_fail_until = self.t + seconds
        self._log("scenario", f"AMR 01 LiDAR interrupted for {seconds:.0f} s")

    def decide(self, approve, alert_id=None):
        alert = next((a for a in self.alerts if a["status"] == "open" and (alert_id is None or a["id"] == alert_id)), None)
        if alert is None:
            return False
        if alert["kind"] == "cobot":
            c = self.robots["cobot"]
            if approve and self._hand_in_stop(self._hand_dist()):
                self._log("operator", "Resume refused · hand still inside the stop zone")
                return False
            alert["status"] = "approved" if approve else "declined"
            if approve:
                c.update(state="GO", stop_t=0.0, hits=[])
                self._log("operator", "Visibility check done · cobot_04 resumed by the supervisor")
            else:
                self._log("operator", "cobot_04 kept on hold for maintenance")
            return True
        rover = self.robots["rover"]
        alert["status"] = "approved" if approve else "declined"
        self.robots["drone"].update(state="HOLD", mission="aerial_route_blocked")
        if approve:
            rover.update(state="REASSIGNED", mission=STATION_MISSION, goal=scene.STATION_X, scans=0)
            self._log("operator", "Approved · amr_01 reassigned to ground inspection at x = 18 m")
        else:
            self._log("operator", "Declined · amr_01 keeps its mission · aerial inspection stays incomplete")
        return True

    # ------------------------------------------------------------------ sensors
    def _rays(self, key, dirs, cutoff):
        n = len(dirs)
        gid, dist = np.zeros(n, np.int32), np.zeros(n)
        pnt = self.data.site_xpos[self.site[key]].copy()
        mujoco.mj_multiRay(self.model, self.data, pnt, dirs.flatten(), None, 1, self.body[key], gid, dist, n, cutoff)
        return gid, dist

    def _hand_dist(self):
        h = self.data.mocap_pos[self.mocap["hand"]]
        return float(min(np.linalg.norm(self.data.xpos[b] - h) for b in self.arm_links))

    def _hand_in_stop(self, dist):
        """Near the arm, or anywhere over the floor stop zone (the arm may be turned away but will swing back)."""
        h = self.data.mocap_pos[self.mocap["hand"]]
        return dist < COBOT["stop"] or math.hypot(h[0] - scene.ARM_BASE[0], h[1] - scene.ARM_BASE[1]) < scene.STOP_R

    # ------------------------------------------------------------------ controllers
    @staticmethod
    def _ramp(v, target, acc, brake):
        return min(target, v + acc * DT) if target > v else max(target, v - brake * DT)

    def _rover(self):
        r = self.robots["rover"]
        x = self.data.xpos[self.body["rover"]][0]
        if self.t < self.lidar_fail_until:
            if r["state"] in ("GO", "SLOW", "STOP", "REASSIGNED"):
                r["state"] = "SENSOR_FAILURE"
                self._log(r["id"], "LiDAR data unavailable → controlled stop")
            pts = np.zeros((0, 2))
        else:
            gid, dist = self._rays("rover", LIDAR_DIRS, LIDAR_RANGE)
            hit = dist >= 0
            pts = LIDAR_DIRS[hit, :2] * dist[hit, None]
            if not self.worker_seen and np.any(self.model.geom_bodyid[gid[hit]] == self.body["worker"]):
                self.worker_seen = True
                self._log(r["id"], "Person in the LiDAR field (simulated label, logs only)")
            if r["state"] == "SENSOR_FAILURE":
                r["state"], r["clear"] = "STOP", 0.0
                self._log(r["id"], "LiDAR restored · waiting for a clear route", handled=True)
        self.lidar_pts = pts
        ahead = pts[:, 0] > 0
        reach = max(r["goal"] - x, 0.0) + 1.0  # ignore returns beyond the mission goal
        zone = lambda z: bool(np.any(ahead & (pts[:, 0] < min(z[0], reach)) & (np.abs(pts[:, 1]) < z[1])))
        in_slow, in_stop = zone(SLOW_ZONE), zone(STOP_ZONE)
        st = r["state"]
        if st == "REASSIGNED":
            st = r["state"] = "GO"
        target = 0.0
        if st in ("GO", "SLOW", "STOP"):
            if in_stop and st != "STOP":
                st, r["stopped_logged"] = "STOP", False
                self._log(r["id"], "Obstruction in the stop zone → stop")
            elif st == "STOP" and not in_stop:
                r["clear"] += DT
                if r["clear"] >= 0.6:
                    st, r["clear"] = "SLOW", 0.0
                    self._log(r["id"], "Route clear → resuming at reduced speed · nobody woken", handled=True)
            elif st == "STOP":
                r["clear"] = 0.0
            elif in_slow and st == "GO":
                st = "SLOW"
                self._log(r["id"], "Obstacle ahead → reduced speed 0.45 m/s")
            elif st == "SLOW" and not in_slow:
                r["clear"] += DT
                if r["clear"] >= 0.4:
                    st, r["clear"] = "GO", 0.0
                    self._log(r["id"], "Aisle clear → cruising speed 1.15 m/s")
            r["state"] = st
            dist = r["goal"] - x
            target = {"GO": ROVER["cruise"], "SLOW": ROVER["slow"], "STOP": 0.0}[st]
            target = min(target, math.sqrt(2 * ROVER["brake"] * max(abs(dist) - 0.02, 0.0)))
            if dist < 0:
                target = -min(target, ROVER["slow"])
            if abs(dist) < 0.05 and abs(r["v"]) < 0.05:
                if r["mission"] == STATION_MISSION:
                    r["state"], r["scans"] = "INSPECTING", 0
                    self._log(r["id"], "At inspection station · collecting 30 stationary LiDAR scans")
                else:
                    r["state"] = "COMPLETED"
                    self._log(r["id"], "Aisle 04 ground inspection completed")
                target = 0.0
        elif st == "INSPECTING":
            r["scans"] += 1
            if r["scans"] >= 30:
                near = int(np.sum((np.abs(pts[:, 1]) < 0.9) & (np.hypot(pts[:, 0], pts[:, 1]) < 2.0))) if len(pts) else 0  # in the AMR lane only
                self.result = {"floor_obstacles_within_2m": near, "overhead_cable": "still present · needs a human"}
                r["state"] = "COMPLETED"
                self._log(r["id"], f"Ground inspection done: {near} floor obstacles in the lane · cable still needs a human")
        if r["state"] == "STOP" and not r["stopped_logged"] and abs(self.data.qvel[self.q["rover"]]) < 0.01:
            r["stopped_logged"] = True
            self._log(r["id"], "Zero velocity reached")
        r["v"] = self._ramp(r["v"], target, ROVER["acc"], ROVER["brake"]) if target >= 0 else max(target, r["v"] - ROVER["brake"] * DT)
        self.data.ctrl[self.act["rover"]] = r["v"]

    def _drone(self):
        r = self.robots["drone"]
        _, dist = self._rays("drone", DEPTH_DIRS, 9.0)
        d = float(dist[dist >= 0].min()) if np.any(dist >= 0) else None
        r["obstacle"] = None if d is None else round(d, 2)
        st, target = r["state"], 0.0
        if st in ("GO", "SLOW"):
            if d is not None and d < DRONE["hold_at"]:
                st, r["hold_t"] = "HOLD", 0.0
                self._log(r["id"], f"Overhead obstruction at {d:.2f} m → holding position")
            elif d is not None and d < DRONE["slow_at"]:
                if st == "GO":
                    self._log(r["id"], f"Obstruction detected at {d:.1f} m → slowing")
                st = "SLOW"
            target = {"GO": DRONE["cruise"], "SLOW": DRONE["slow"], "HOLD": 0.0}[st]
            if self.data.xpos[self.body["drone"]][0] >= r["goal"] - 0.1:
                st, target = "COMPLETED", 0.0
                self._log(r["id"], "Aerial inventory scan completed")
        elif st == "HOLD" and r["mission"] == "inspect_aisle_04":
            if d is None or d > DRONE["slow_at"]:
                st = "GO"
                self._log(r["id"], "Obstruction gone → resuming (no alert)", handled=True)
            else:
                r["hold_t"] += DT
                if r["hold_t"] >= DRONE["persist"]:
                    st = "WAITING_APPROVAL"
                    self.alerts.append({"id": len(self.alerts) + 1, "kind": "drone", "robot": r["id"], "status": "open",
                                        "title": "Drone 02 · route blocked", "location": "Aisle 04 · x = 18 m · 2.6 m high",
                                        "obstacle": "Hanging cable, persistent > 3 s", "status_text": "Holding position",
                                        "suggestion": "Send AMR 01 to inspect from the ground.",
                                        "approve": "Send AMR 01", "decline": "Decline", "t": round(self.t, 2)})
                    self._log("maestro", "Persistent obstruction → one alert to the supervisor")
        r["state"] = st
        r["v"] = self._ramp(r["v"], target, DRONE["acc"], DRONE["brake"])
        self.data.ctrl[self.act["drone"]] = r["v"]

    def _shuttle(self):
        r = self.robots["shuttle"]
        x = self.data.xpos[self.body["shuttle"]][0]
        if r["state"] == "LOADING":
            r["wait"] -= DT
            if r["wait"] <= 0:
                r["state"] = "GO"
        elif (x < 2.0 and r["dir"] < 0) or (x > 32.0 and r["dir"] > 0):
            r["dir"] *= -1
            r["state"], r["wait"] = "LOADING", 2.5
        target = 0.0 if r["state"] == "LOADING" else 1.0 * r["dir"]
        r["v"] = min(target, r["v"] + 0.8 * DT) if target > r["v"] else max(target, r["v"] - 1.2 * DT)
        self.data.ctrl[self.act["shuttle"]] = r["v"]

    def _cobot(self):
        c = self.robots["cobot"]
        dist = self._hand_dist()
        c["prox"] = round(dist, 2)
        st = c["state"]
        if st == "WAITING_APPROVAL":
            pass  # locked: only the supervisor's visibility check + resume unlocks it
        elif self._hand_in_stop(dist):
            if st != "STOP":
                c["hits"] = [h for h in c["hits"] if self.t - h < COBOT["window"]] + [self.t]
                c["stop_t"], c["clear"] = 0.0, 0.0
                self._log(c["id"], f"Hand {dist:.2f} m from the arm → contactless stop")
            st = "STOP"
            c["stop_t"] += DT
        elif st == "STOP":
            c["clear"] += DT
            if c["clear"] >= COBOT["clear"]:
                st = "GO"
                self._log(c["id"], "Zone clear 1.5 s → safe local resume · supervisor not woken", handled=True)
        elif dist < COBOT["warn"]:
            if st != "SLOW":
                self._log(c["id"], "Hand approaching → reduced speed (logged, no alert)")
            st = "SLOW"
        elif st == "SLOW":
            st = "GO"
        if st == "STOP" and (c["stop_t"] >= COBOT["escalate"] or len(c["hits"]) >= COBOT["repeats"]):
            st = "WAITING_APPROVAL"
            why = (f"hand in the stop zone {c['stop_t']:.1f} s" if c["stop_t"] >= COBOT["escalate"]
                   else f"{len(c['hits'])} intrusions in 30 s")
            self.alerts.append({"id": len(self.alerts) + 1, "kind": "cobot", "robot": c["id"], "status": "open",
                                "title": "Cobot 04 · safety hold", "location": "Sorting station · KUKA arm",
                                "obstacle": why[0].upper() + why[1:], "status_text": "Auto-resume locked",
                                "suggestion": "Check the cell is clear, then resume (EU 2023/1230 §3.2.4).",
                                "approve": "Verified · resume", "decline": "Keep on hold", "t": round(self.t, 2)})
            self._log("maestro", f"Cobot: {why} → one grouped alert")
        c["state"] = st
        c["u"] += DT / SEG_T * {"GO": 1.0, "SLOW": 0.5}.get(st, 0.0)
        if c["u"] >= 1.0:
            c["u"], c["seg"] = 0.0, (c["seg"] + 1) % len(CYCLE)
            c["picks"] += CYCLE[c["seg"]] == "home"
        a, b = np.array(POSES[CYCLE[c["seg"]]]), np.array(POSES[CYCLE[(c["seg"] + 1) % len(CYCLE)]])
        s = c["u"] * c["u"] * (3 - 2 * c["u"])
        self.data.ctrl[self.arm_act] = a + (b - a) * s

    def _people(self):
        y = WORKER_Y0
        if self.worker_t0 is not None and self.t >= self.worker_t0:
            y = min(WORKER_Y1, WORKER_Y0 + WORKER_SPEED * (self.t - self.worker_t0))
        self.data.mocap_pos[self.mocap["worker"]] = [scene.WORKER_X, y, 0.0]
        rx = self.data.xpos[self.body["rover"]][0]
        dx, dy = max(abs(scene.WORKER_X - rx) - 0.46, 0), max(abs(y) - 0.31, 0)
        self.min_clearance = min(self.min_clearance, math.hypot(dx, dy) - 0.2)
        f = 0.0
        if self.hand_plan:
            t0, hold = self.hand_plan
            k = self.t - t0
            f = min(k / REACH_T, 1.0) if k < REACH_T + hold else max(1.0 - (k - REACH_T - hold) / REACH_T, 0.0)
            if k > 2 * REACH_T + hold:
                self.hand_plan = None
        f = f * f * (3 - 2 * f)
        self.data.mocap_pos[self.mocap["hand"]] = HAND_REST + (HAND_REACH - HAND_REST) * f + [0, 0, 0.5 * f * (1 - f)]  # arcs over the conveyor rail
        self.data.mocap_pos[self.mocap["operator"]] = OPERATOR_REST + (OPERATOR_REACH - OPERATOR_REST) * f

    # ------------------------------------------------------------------ main step
    def tick(self):
        c0 = time.perf_counter()
        self._people()
        self._rover()
        self._drone()
        self._shuttle()
        self._cobot()
        for k in ("rover", "drone", "shuttle"):
            self.model.geom_rgba[self.led[k]] = _rgba(COLORS.get(self.robots[k]["state"], "#94A3B8"))
        c1 = time.perf_counter()
        mujoco.mj_step(self.model, self.data, nstep=NSTEP)
        c2 = time.perf_counter()
        self.ctrl_ms, self.phys_ms = (c1 - c0) * 1e3, (c2 - c1) * 1e3
        if (c2 - c0) > DT:
            self.missed += 1
        self.ticks += 1
        if self.telemetry_path and self.ticks % 3 == 0:
            with open(self.telemetry_path, "a") as f:
                f.write(json.dumps(self.snapshot(light=True)) + "\n")

    def snapshot(self, light=False):
        d = self.data
        robots = []
        for k, r in self.robots.items():
            p = d.xpos[self.body[k]]
            speed = float(d.qvel[self.q[k]]) if k in self.q else 0.0
            robots.append({"key": k, "id": r["id"], "type": r["type"], "position": [round(float(v), 3) for v in p],
                           "speed": round(speed, 3), "state": r["state"], "color": COLORS.get(r["state"], "#94A3B8"),
                           "mission": r["mission"],
                           "sensor_status": "FAILED" if (k == "rover" and self.t < self.lidar_fail_until) else "OK",
                           "obstacle_distance": r.get("obstacle") if k == "drone" else r.get("prox")})
        snap = {"simulation_time": round(self.t, 3), "physics_hz": PHYS_HZ, "controller_hz": CTRL_HZ,
                "physics_step": int(round(self.t * PHYS_HZ)), "robots": robots,
                "operator_action_required": any(a["status"] == "open" for a in self.alerts)}
        if light:
            return snap
        rx = float(d.site_xpos[self.site["rover"]][0])
        snap.update(
            worker=[round(float(v), 3) for v in d.mocap_pos[self.mocap["worker"]][:2]],
            lidar=[[round(rx + float(p[0]), 2), round(float(p[1]), 2)] for p in self.lidar_pts[::2]],
            alerts=self.alerts, events=self.events[-40:], result=self.result, handled=self.handled,
            picks=self.robots["cobot"]["picks"], poses=self.poses(),
            audit={"entries": len(self.audit), "head": self.audit[-1]["hash"][:12] if self.audit else ""},
            min_worker_clearance=None if math.isinf(self.min_clearance) else round(self.min_clearance, 2),
            perf={"physics_ms": round(self.phys_ms, 2), "controller_ms": round(self.ctrl_ms, 2), "ticks": self.ticks,
                  "missed_deadlines": self.missed})
        return snap

    # ------------------------------------------------------------------ for the browser renderer
    def poses(self):
        d = self.data
        return [[b] + [round(float(v), 4) for v in d.xpos[b]] + [round(float(v), 4) for v in d.xquat[b]] for b in self.moving]

    def manifest(self):
        """Every visible MuJoCo geom with its body, local pose, size and colour, plus mesh buffers."""
        m, d = self.model, self.data
        geoms = []
        for g in range(m.ngeom):
            if m.geom_group[g] > 2:
                continue
            mat = int(m.geom_matid[g])
            rgba = m.mat_rgba[mat] if mat >= 0 else m.geom_rgba[g]
            if rgba[3] == 0:
                continue
            geoms.append({"body": int(m.geom_bodyid[g]), "type": int(m.geom_type[g]), "size": m.geom_size[g].round(4).tolist(),
                          "pos": m.geom_pos[g].round(4).tolist(), "quat": m.geom_quat[g].round(5).tolist(),
                          "rgba": [round(float(v), 3) for v in rgba],
                          "mesh": int(m.geom_dataid[g]) if m.geom_type[g] == 7 else -1,
                          "mat": mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_MATERIAL, mat) if mat >= 0 else "",
                          "name": mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g) or ""})
        meshes = []
        for i in range(m.nmesh):
            va, vn, fa, fn = m.mesh_vertadr[i], m.mesh_vertnum[i], m.mesh_faceadr[i], m.mesh_facenum[i]
            meshes.append({"v": m.mesh_vert[va:va + vn].round(4).flatten().tolist(),
                           "f": m.mesh_face[fa:fa + fn].flatten().tolist()})
        static = [[b] + d.xpos[b].round(4).tolist() + d.xquat[b].round(5).tolist() for b in range(m.nbody)]
        names = {b: mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b) for b in range(m.nbody)}
        return {"geoms": geoms, "meshes": meshes, "static": static, "moving": self.moving, "names": names,
                "robot_bodies": {k: self.body[k] for k in ("rover", "drone", "shuttle", "cobot", "worker", "hand", "operator")}}
