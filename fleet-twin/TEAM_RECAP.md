# MAESTRO · Team recap (19 Dec 2026, 17:00)

A self-contained summary of what we are building, what already works and how the two halves fit together.
It is written so that you can run it, rebuild it, or work on it in parallel without asking.

---

## 1. The idea in one sentence

At night a hundred robots work a warehouse and **one supervisor** watches them. MAESTRO decides **when that human is
really needed** and wakes them only then. Everything else the fleet solves on its own, and it all goes into the
morning brief. (Track 6: *Many robots, one human*.)

**One thread for the whole pitch:**
- **Every robot protects itself.** Deterministic local safety.
- **MAESTRO decides when the human is needed.** Transient → handled; persistent or repeated → **one** alert.
- **Everything is written to a tamper-evident ledger** (SHA-256 chain), for EU Machinery Regulation 2023/1230.

| Robot | Situation | What the robot does | Wake the human? |
|---|---|---|---|
| AMR (ground robot) | A person steps into the aisle | LiDAR → slow, stop, resume | No, handled |
| Drone | A cable hangs at 2.6 m | Depth sensor → hold position | Yes, if it persists > 3 s: **one** alert, "Send AMR?" |
| Cobot (KUKA arm) | A hand comes close | Contactless stop, resume after 1.5 s clear | Only if the hand stays ≥ 5.5 s, or ≥ 5 times in 30 s: **one** alert |

The cobot row is exactly the logic of `cobot-vision-safety/` (the real arm). The twin uses the same thresholds.

---

## 2. The two parts, and how they connect

| | Fleet twin (`maestro_sim/`) | Cobot vision safety (`cobot-vision-safety/`, already in the repo) |
|---|---|---|
| What | 3D digital twin of a warehouse with AMRs, a drone and a KUKA cobot, plus a supervisor dashboard | Webcam hand detection (MediaPipe) that pauses the real KUKA LBR iisy or iiQWorks.Sim |
| Runs on | Python: MuJoCo + FastAPI. Browser: three.js | Python: OpenCV + MediaPipe + FastAPI |
| URL | http://localhost:8080 | http://127.0.0.1:8000 |
| In the pitch | Simulation, on the projector | Live, on the real arm |

**Decision: in the live demo the two run separately.** The arm is connected by cable to the friend's PC, and the twin
runs on the presenter's laptop. They are linked by the story, not by a wire. If one fails, the other still runs.

What links them:
- the same escalation rules (table above);
- the same tamper-evident ledger idea;
- the same KUKA arm in the twin's sorting station.

Ports do not clash: twin 8080, cobot console 8000.

---

## 3. The fleet twin: what exists and works

### Architecture

```
MuJoCo 3.3.7 (Python)  ── physics 600 Hz, controllers 30 Hz, sensors by ray casting (mj_multiRay)
        │   all robot decisions use simulated sensor data only
        ▼
FastAPI server (server.py, port 8080)
  GET  /api/model    every visible MuJoCo geom + mesh buffers (sent once)
  GET  /api/state    robot states, poses, LiDAR points, alerts, events, audit status (polled at 30 Hz)
  POST /api/command  {"text": "Maestro, check aisle four"}
  POST /api/decision {"alert_id": 1, "approve": true}
  POST /api/worker   person steps into aisle 04
  POST /api/hand     {"hold": 1.0 | 7.0}  operator hand near the cobot (brief / stays)
  POST /api/fail_lidar, /api/reset, /api/pause
  GET  /api/night    200 seeded nights × 100 robots → morning brief + interruptions per shift
        ▼
Browser (web/index.html + three.js 0.170, vendored in web/vendor, works offline)
  draws the warehouse from MuJoCo's own compiled model, with shadows and PBR materials
```

### Files

| File | Content |
|---|---|
| `scene.py` | Warehouse MJCF built with MjSpec. Attaches the real **KUKA LBR iiwa 14** and **Skydio X2** models from MuJoCo Menagerie (`assets/`, BSD-3 and Apache licenses). |
| `sim.py` | `Maestro` class: sensors, state machines, escalation, operator API, SHA-256 audit chain, model export for the browser |
| `server.py` | FastAPI + 30 Hz real-time loop |
| `web/index.html` | The one-page console: 3D view in the centre, panels on the sides |
| `night.py` | 100-robot night-shift simulation (seeded event model, not 3D) and the morning brief |
| `test_maestro.py` | 9 headless scenario tests, all passing |

### Run it

```
pip install mujoco==3.3.7 numpy fastapi uvicorn pydantic
python server.py            # then open http://localhost:8080
python test_maestro.py      # 9 tests
```

### The warehouse (metres, Z up, X along the aisles)

- **Building.** Slab 47 × 32 m. The walls are cutaway: only the left wall (x = −5) and the back wall (y = 16) are
  modelled, like an isometric cutaway drawing. Two dock doors are in the back wall, with a truck outside.
- **Storage.** 4 rack rows at y = −7.6, −2.4, 2.4, 7.6, from x = 0 to 30. Racks are 5 m tall with 4 levels of
  pallets and cartons. They form aisles 03, 04 and 05. Bay 3 (x ≈ 8.1–10.8) is left open as a cross-aisle where
  people walk through.
- **Sorting station.** At x ≈ 34–38: a conveyor with totes and the KUKA arm on a pedestal at (35.4, 0, 0.75). There
  is a packing table, an operator, and floor-marked safety zones: yellow warning r = 1.7 m, red stop r = 1.0 m.
- **Other details.** Staging pallets and a parked forklift near the docks, an AMR charging dock, and yellow walkway
  lines along the aisles.

### Robots and rules (all thresholds in `sim.py`)

- **AMR 01 (aisle 04).**
  - Cruises at 1.15 m/s and slows to 0.45 m/s.
  - 181-ray LiDAR over 180° and 9 m.
  - Slow zone: 5.0 m ahead, ±0.9 m. Stop zone: 3.0 m ahead, ±0.65 m.
  - Resumes after 0.6 s of clear route.
  - On "Send AMR 01" it drives to the inspection point at x = 18 m and takes 30 stationary scans.
  - A LiDAR fault makes it do a controlled stop, then wait for a clear route.
- **Drone 02.**
  - Inventory flight along the rack face at 2.6 m, at 1.25 m/s.
  - A 5 × 5 depth-ray grid; slows below 3.0 m and holds below 2.0 m.
  - If the obstruction persists for 3 s it raises one alert. If it disappears it resumes, with no alert.
- **AMR 03.** A tote shuttle in aisle 05, with a 2.5 s loading stop at each end. It runs on a reserved lane.
- **Cobot 04 (KUKA iiwa 14, real Menagerie model).**
  - Scripted pick-and-place cycle from the belt to the box. The poses come from inverse kinematics.
  - The hand distance to the arm links is the twin's stand-in for the webcam.
  - Under 1.3 m: half speed and a log entry. Under 0.7 m: contactless stop.
  - Clear for 1.5 s: safe local resume, and the supervisor is not woken.
  - Stopped ≥ 5.5 s, or ≥ 5 intrusions in 30 s: locked with one grouped alert.
  - Resume is **refused while the hand is still in the zone**, as in EU 2023/1230 §3.2.4.
- **People.** A worker crosses aisle 04 through the cross-aisle. Ground truth (the person's real position) is used
  only for the safety check (minimum distance to the AMR, 1.8 m in the test) and for logs, never for decisions.

### Dashboard layout (light theme, one page)

```
┌ MAESTRO · warehouse twin            LIVE · sim time · MuJoCo 600 Hz / 30 Hz · 0 missed · Pause ┐
│ FLEET (4 robots, state chip  │  3D WAREHOUSE (orbit, zoom, full screen;     │ NEEDS YOU (n)       │
│ + label, speed, sensors)     │  cameras: Overview, Aisle 04, Drone,         │ alert cards + 2 btn │
│                              │  Cobot cell, Plan; tags over robots,         │ HANDLED W/O WAKING  │
│ DEMO STEPS 1–5 (buttons that │  LiDAR points, AMR slow/stop zones,          │ AUDIT LEDGER ✓      │
│ trigger each scenario and    │  pulsing cobot zone, alert ring on drone)    │ MORNING BRIEF       │
│ move the camera) + command   ├──────────────────────────────────────────────┤ + interruptions bar │
│                              │  EVENT LOG (newest first, audit verified)    │                     │
└──────────────────────────────┴──────────────────────────────────────────────┴─────────────────────┘
```

### Numbers (from running the code; seed 42, 200 nights × 100 robots)

| Policy | Interruptions per shift |
|---|---|
| Wake the human on every sighting | 47.6 |
| Wake only on hazards, without grouping | 8.7 |
| **MAESTRO** | **0.86** |

That is −98.2 %. Of 154 real hazards, 154 were alerted and 0 were missed.

**Honesty.** The event rates in `night.py` are our assumptions, not field data. The pilot exists to measure them.

---

## 4. Pitch (4:30): a proposed storyline

The storyline we discussed works: **intro (safety-critical) → simulation → cobot details → real arm.** One tweak
helps: put the twin's cobot step **just before** the live arm. Then the bridge line writes itself: *"you just saw it
in the twin, now on the real KUKA."*

| Time | What | Who / screen |
|---|---|---|
| 0:00–0:35 | **Problem.** In 2027 the EU Machinery Regulation requires deterministic safety for AI-driven machines. Robots scale, but human attention does not: one supervisor for a hundred robots. | Presenter, title slide or the opening of the pitch video |
| 0:35–1:50 | **Twin, live.** "Maestro, check aisle four" → a person steps in, the AMR stops and resumes, nobody woken → the drone meets a cable and holds, one alert → click **Send AMR 01**. | Presenter, `localhost:8080` |
| 1:50–2:20 | **Cobot cell in the twin.** A brief hand: stop and auto-resume. A hand that stays: locked, one grouped alert, and resume is refused while the hand is still there. | Presenter, Cobot cell camera |
| 2:20–3:20 | **Real arm, live.** "Same rule on the real KUKA." A teammate puts a hand near the arm and it stops before contact. A short pass resumes on its own. A hand that stays triggers the supervisor escalation. The KUKA hardware torque safety stays untouched (Layer 2). | Friend, real arm + `127.0.0.1:8000` |
| 3:20–3:55 | **Morning.** Run the night shift: "97 done · 2 handled · 1 needs you", interruptions 47.6 → 0.86, 0 hazards missed, audit chain verified. | Presenter, twin |
| 3:55–4:30 | **Business and ask.** Pilot with a warehouse integrator, measured per shift. Then the ask. | Presenter |

**Fallbacks.** If the arm or cable fails, play the recorded video of the arm. If the twin fails, play the recorded
screen capture. Record both before the pitch.

---

## 5. Who does what next (in parallel, no overlap)

| Friend (cobot) | Presenter + twin |
|---|---|
| Rehearse the live arm: brief pass, persistent hand, supervisor resume | Rehearse the twin path, steps 1–4, then the morning brief |
| Check that the iisy thresholds match the twin's (0.7 m stop, 1.5 s clear, 5.5 s / 5× in 30 s), or tell us the real values and we change `COBOT` in `sim.py` | Record a 60 s screen capture of the twin as a backup |
| Record a 30 s phone video of the arm stopping, as a backup | Push `maestro_sim/` to the team repo as `fleet-twin/` |
| One sentence for the pitch on Layer 2: the KUKA torque safety is unmodified, so there is no Art. 18 recertification | README + `AI_DISCLOSURE.md` |

**Delivery 17:40:** the repo must be **public**, with a README and `AI_DISCLOSURE.md`. It is private right now.

---

## 6. Things not to claim

- The twin's arm is a KUKA **iiwa 14**, the closest model available in MuJoCo Menagerie. The real one is the
  **LBR iisy**.
- **What is scripted:**
  - the twin's hand-to-arm distance stands in for the webcam;
  - the drone holds a fixed altitude;
  - the people follow scripted paths;
  - the cobot runs a scripted pick-and-place cycle.
- **What is physics:** physics stepping, sensing by ray casting, braking limits, and all the decisions.
- **The night shift** is a statistical event simulation, not 100 robots in 3D.
