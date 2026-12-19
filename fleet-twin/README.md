# MAESTRO · Many robots, one human

Hack the Future · Robotics & Physical AI · Track 6.

At night a hundred robots work a warehouse and **one supervisor** watches them. MAESTRO decides when that human is
really needed and wakes them only then. Everything else the fleet solves on its own and reports in the morning
brief.

This folder is the **fleet digital twin**:
- a MuJoCo warehouse with two AMRs, an inventory drone and a KUKA cobot cell;
- the one-page supervisor console in the browser;
- a 100-robot night-shift simulation that measures the KPI we propose for a pilot: **interruptions per shift, with
  every missed hazard checked**.

The real-arm safety layer lives in `../cobot-vision-safety/`. It uses the same escalation rules.

## Run it

```bash
pip install -r requirements.txt     # Python 3.11+, MuJoCo 3.3.7
python server.py                    # open http://localhost:8080
python test_maestro.py              # 9 headless scenario tests
python night.py                     # night-shift statistics as JSON
```

The page works offline: three.js is vendored in `web/vendor`. The previous layout stays at `/v1`.

**On the page:** three numbered buttons run the pitch scenarios. Each one moves the camera there.
1. *Person in the aisle*
2. *Cable blocks the drone*
3. *Hand near the cobot*

The command bar takes typed or spoken commands. Voice needs Chrome or Edge. A typed command gets a text reply; a spoken one also gets a spoken reply. Examples: "check aisle four", "status", "approve", "decline", "morning brief", "lidar fault", "reset". Italian keywords work too.

## What the demo shows

| Step | Situation | Robot reaction (local safety) | MAESTRO |
|---|---|---|---|
| 1 | A person steps into aisle 04 | AMR 01 LiDAR (181 rays): slow, stop, resume | Handled, nobody woken |
| 2 | A cable hangs across the aisle at 2.6 m | Drone 02 depth rays: hold position | Persists > 3 s → **one** alert, *Send AMR 01* |
| 3 | A hand comes briefly near the KUKA arm | Contactless stop, resume after 1.5 s clear | Handled, nobody woken |
| 4 | The hand stays | Locked | **One** grouped alert. Resume is refused while the hand is in the zone. |
| 5 | AMR 01 LiDAR fault | Controlled stop, recovery when data returns | Handled |
| 6 | Night shift, 100 robots | | Morning brief, e.g. *"97 done · 2 handled · 1 needs you"* |

Every event is appended to a **SHA-256 hash chain**, the same idea as `cobot-vision-safety/maestro_audit.py`. The
console shows the chain as verified, and the tests check that tampering is detected.

## How it is built

- **MuJoCo is the engine.**
  - Physics at 600 Hz, controllers at 30 Hz.
  - Sensing by ray casting (`mj_multiRay`).
  - Every robot decision uses simulated sensor data only.
  - Ground truth (person positions) is used only for the safety check and the logs.
- **The browser draws MuJoCo's own compiled model** with three.js: shadows, PBR materials, orbit and zoom, and
  camera presets.
- **Robot models are the real ones from MuJoCo Menagerie:** KUKA LBR iiwa 14 and Skydio X2.

| Real (computed by MuJoCo) | Scripted, and declared as such |
|---|---|
| Physics, actuators with acceleration and braking limits, LiDAR and depth by ray casting, all decisions | Cobot pick-and-place cycle (inverse-kinematics poses), drone altitude, people's paths, the hand distance that stands in for the webcam |

## Results

- **Tests:** `python test_maestro.py` passes all 9 scenarios.
- **Clearance:** the minimum AMR-to-person distance is 1.8 m.
- **Real time:** 0 missed controller deadlines.

Night shift, 200 nights × 100 robots, seed 42:

| Policy | Interruptions per shift |
|---|---|
| Wake the human on every sighting | 47.6 |
| Wake only on hazards, without grouping | 8.7 |
| **MAESTRO** | **0.86** |

That is −98.2 %. Of 154 real hazards, 154 were alerted and 0 were missed.

**Caveat.** The event rates in `night.py` are our assumptions, not field data. Measuring them is what the pilot is
for.

## Files

| File | Content |
|---|---|
| `scene.py` | Warehouse MJCF via MjSpec, with the Menagerie robot models attached |
| `sim.py` | Sensors, state machines, escalation, operator API, audit chain, model export |
| `server.py` | FastAPI server and real-time loop |
| `web/index.html` | Supervisor console with the 3D view |
| `night.py` | Night-shift simulation and morning brief |
| `test_maestro.py` | Scenario tests |
| `TEAM_RECAP.md` | Full team recap, including the pitch storyline |

Third-party assets: MuJoCo Menagerie `kuka_iiwa_14` (BSD-3) and `skydio_x2` (Apache-2.0) in `assets/`, and
three.js (MIT) in `web/vendor/`. See `AI_DISCLOSURE.md` for the AI tools used.
