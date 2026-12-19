# MAESTRO — many robots, one human

**Hack the Future · Robotics & Physical AI** (KVA × OGR Torino) · Track 6 *"Many robots, one human"*
Team: **Ferdinando Conte · Matteo Trossi · Jose Ospina**

One supervisor watches a whole night shift of robots. MAESTRO deals with the brief, harmless events itself. It wakes the human only when a decision is really needed, and it records every stop, recovery and decision in a tamper-evident audit ledger. That ledger gets ready for the **EU Machinery Regulation 2023/1230**, which applies from **20 January 2027**.

![Warehouse twin](fleet-twin/web/pitch/assets/twin_v2_overview.jpg)

## The one rule, everywhere

| What happens | What MAESTRO does |
|---|---|
| **Brief event**: a person crosses, a hand passes | The robot stops locally and resumes on its own once the zone is clear. **Nobody is woken.** |
| **Persistent or repeated event**: a cable blocks the drone, a hand stays | **One** grouped alert with a suggested action. Resume requires a supervisor visibility check (EU 2023/1230 §3.2.4). |
| **Every event** | Appended to a SHA-256 hash-chained ledger. Tampering is detected. |

The same rule runs in the **warehouse digital twin** and on the **real KUKA cobot**.

## What is in this repository

| Folder | What it is |
|---|---|
| [`fleet-twin/`](fleet-twin/) | **Warehouse digital twin** (MuJoCo physics + three.js browser console). AMR, drone, tote shuttle and KUKA arm, with three scenarios, a voice/text chat with Maestro, the morning brief, and the **HTML pitch** at `/pitch/`. |
| [`cobot-vision-safety/`](cobot-vision-safety/) | **Real-cobot safety layer** for the KUKA LBR iisy 6 R1300: contactless hand detection (MediaPipe), smart escalation, an audit console, and bridges to iiQWorks.Sim and the real controller. |
| [`robot-export/`](robot-export/) | KRL programs for the real arm. `MAESTRO_READY_FOR_USB/` is the version to load; `original/` holds the factory export. |
| [`docs/`](docs/) | [Regulatory brief (EU 2023/1230)](docs/eu2027_regulatory_brief.md), [verified pitch metrics](docs/PITCH_METRICS.md), simple guides ([EN](docs/SIMPLE_GUIDE_EN.md) / [IT](docs/GUIDA_SEMPLICE_IT.md)), and the [pitch speaker script](docs/pitch/SPEAKER_SCRIPT.md). |
| [`outputs/`](outputs/) | Backup video of the real arm doing a contactless stop and resume. |
| [`guidelines/`](guidelines/) | The hackathon's simulation guidelines we followed. |

## Run the demo

```bash
# 1 · Warehouse twin + pitch (Python 3.11+)
cd fleet-twin
pip install -r requirements.txt
python server.py            # http://localhost:8080  (twin)  ·  http://localhost:8080/pitch/  (slides)
python test_maestro.py      # 9 headless scenario tests

# 2 · Real cobot safety console (Windows, see cobot-vision-safety/README.md)
cd cobot-vision-safety
pip install -r requirements.txt
RUN_MAESTRO_SAFETY.bat      # http://127.0.0.1:8000
```

In the twin, press **1 Person in the aisle**, **2 Cable blocks the drone** or **3 Hand near the cobot**, or talk to Maestro ("check aisle four", "status", "approve", "morning brief").

## Results

**Real cobot, measured live.** Source: [`docs/PITCH_METRICS.md`](docs/PITCH_METRICS.md).
- **−78.3 %** supervisor interruptions: 23 raw events → 5 escalations.
- **70.6 %** of stops recovered locally: 12 of 17.
- Vision latency **31.7 ms** median on a laptop CPU, with **~63–110 ms** end-to-end reaction.
- **45 / 45** audit records verified.
- **0** changes to KUKA's certified safety PLC, so no Art. 18 "substantial modification".

**Digital twin.** Source: [`fleet-twin/README.md`](fleet-twin/README.md).
- Physics at 600 Hz and control at 30 Hz, with 0 missed deadlines.
- 9 / 9 scenario tests pass.
- The person keeps ≥ 1.8 m clearance from the AMR.

## Honest notes

- The twin's arm is the open **KUKA iiwa 14** model (MuJoCo Menagerie), standing in for the real **LBR iisy 6**. The real-arm numbers come only from `cobot-vision-safety/`.
- In the twin, the people, the hand and the cable are scripted scenario actors. Sensing (LiDAR, depth rays, proximity) and robot reactions are computed in MuJoCo.
- The vision layer is an operational pre-stop on top of KUKA's certified safety. It does not replace it.

## Third-party and AI

- MuJoCo Menagerie models: `kuka_iiwa_14` (BSD-3) and `skydio_x2` (Apache-2.0).
- three.js (MIT) and Google MediaPipe (Apache-2.0).
- AI assistance is disclosed in [`fleet-twin/AI_DISCLOSURE.md`](fleet-twin/AI_DISCLOSURE.md).
