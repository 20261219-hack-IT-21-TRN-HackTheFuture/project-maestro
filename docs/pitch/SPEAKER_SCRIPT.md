# MAESTRO · Final pitch script (4:30)

Hack the Future · Robotics & Physical AI · Track 6 "Many robots, one human".
Speakers: Ferdinando Conte, Matteo Trossi, Jose Ospina. (Who presents which part is still to be decided: "Presenter" and
"Teammate" below are roles, not names.)

**Deck to present:** http://localhost:8080/pitch/ (self-contained HTML inside the twin app; ← → or Space to move,
F for full screen). Slide 4 runs the live twin inside the deck; press B there to show the screenshot backup instead.
Slide 6 holds the teammate's screen recording: real webcam, KUKA LBR iisy in `iiQWorks.Sim`.
Editable copy with speaker notes: https://claude.ai/artifact/G4UeYfBTMcCK6DXYCo4NAv

**The thread:** one human, many robots, and **MAESTRO decides what deserves a human**, with one rule:

| | The rule | Twin (presenter) | Webcam + iiQWorks.Sim (teammate) |
|---|---|---|---|
| 01 | Brief event → **handled locally** | Person in the aisle | Brief hand pass, resumes after 1.5 s clear |
| 02 | Persistent or repeated → **one alert** | Cable blocks the drone | Hand stays ≥ 5.5 s, or ≥ 5× in 30 s |
| 03 | Resume → **only after a human check** | Hand near the cobot | Visibility check, then safe resume |

Every step goes into a SHA‑256 hash‑chained ledger. Say the three phrases the same way every time: "handled locally",
"one alert", "human check". The slides use the same words.

Pace: about 130 words per minute. Lines in *[brackets]* are actions, not words to say.

| Time | Section | Who | Screen | Words |
|---|---|---|---|---|
| 0:00–0:30 | 1 · Problem | Presenter | Slides 1–2 | ~60 |
| 0:30–0:45 | 2 · One rule | Presenter | Slide 3 | ~30 |
| 0:45–1:55 | 3 · The twin: three cases | Presenter | `localhost:8080/v2` | ~115 |
| 1:55–2:15 | 4 · By morning | Presenter | Twin, then slide 5 | ~40 |
| 2:15–3:00 | 5 · Same rule, KUKA's simulator | Presenter (bridge), then teammate | iiQWorks.Sim + teammate's console | ~80 |
| 3:00–3:55 | 6 · Safety: how it works, measured | Teammate | Slides 7–8 | ~110 |
| 3:55–4:30 | 7 · Business and ask | Presenter | Slide 9 | ~70 |

Before the pitch: open http://localhost:8080/pitch/ full screen (F), reset the twin's scenario, and have the teammate's
arm and console ready. Do not keep the twin open in another tab as well: the deck already runs it.

---

## 1 · Problem · 0:00–0:30

**Who:** Presenter. **Screen:** slide 1 (cover) while introduced, then slide 2 "Robots scale. Human attention does not."

> It's three in the morning. A hundred robots work a warehouse, and one supervisor watches them all.
> Robots scale. Human attention does not.
> And in 32 days, on 20 January 2027, the EU Machinery Regulation 2023/1230 applies, with no grace period:
> AI‑driven machines will need deterministic safety.
> So the real question is: what deserves a human?

## 2 · One rule · 0:30–0:45

**Who:** Presenter. **Screen:** slide 3 "MAESTRO decides what deserves a human."

> MAESTRO answers with one rule. Brief event: handled locally, nobody woken. Persistent or repeated: one alert.
> And nothing resumes until a human has checked. Every step goes into a tamper‑evident ledger.

*[Press → to slide 4: the live twin fills the screen.]*

## 3 · The twin: three cases · 0:45–1:55

**Who:** Presenter. **Screen:** slide 4, the live twin inside the deck (press B for the screenshot backup).

> Here is our warehouse twin: real MuJoCo physics, sensors by ray casting, and every decision comes from simulated
> sensor data.

*[Click scenario **1 · Person in the aisle**.]*

> A person walks into the aisle. The rover's LiDAR sees them: it slows, stops… and resumes.
> Rule one: handled locally. Nobody woken.

*[Click scenario **2 · Cable blocks the drone**. When the alert appears in **Needs you**, approve **Send AMR 01**.]*

> A cable hangs across the aisle. The drone holds. It doesn't go away, so after three seconds MAESTRO asks me once:
> send AMR 01 to look? Yes. Rule two: one alert.

*[Click scenario **3 · Hand near the cobot**.]*

> A hand comes near the KUKA arm, and it stops without contact. If the hand stays, the cell locks, and resume is
> refused until the zone is clear and I have checked it. Rule three: a human check.

Say "the KUKA arm" here, never "the LBR iisy": the twin's arm is the **iiwa 14** model from MuJoCo Menagerie, and its
pick‑and‑place cycle is scripted.

**Fallback:** if the twin freezes, press B on slide 4 to show the screenshot and say the same words.

## 4 · By morning · 1:55–2:15

**Who:** Presenter. **Screen:** the twin's **Morning brief** button, then slide 5 "Interruptions per shift".

*[Click **Morning brief** in the twin, then press → to slide 5.]*

> By morning, the supervisor reads one brief. Across two hundred simulated nights with a hundred robots: 47.6
> interruptions per shift if you wake on every sighting. With MAESTRO, 0.86. And all 154 real hazards were alerted.
> Zero missed.

**Fallback:** if the brief does not appear, go straight to slide 5 and say the same lines.

## 5 · Same rule, KUKA's simulator · 2:15–3:00

**Who:** Presenter for the bridge, then the teammate. **Screen:** iiQWorks.Sim and the teammate's console; slide 6
"Same rule. On KUKA's simulator." on the projector.

**Presenter (bridge):**

> Same rule. Now a real webcam and real computer vision, connected to KUKA's own simulator, iiQWorks.

**Teammate:**

> This is the KUKA LBR iisy in iiQWorks, with a real webcam watching for hands.

*[Hand moves in briefly, then away.]*

> My hand enters the red zone, and MAESTRO pauses the robot. I take it away, and after one and a half seconds clear it resumes on its
> own. Nobody is called.

*[Hand stays near the arm.]*

> Now I leave it there. After five and a half seconds, one grouped alert goes to the supervisor, and the arm stays
> stopped until they check the cell and resume.

**Fallback:** if the live setup fails, play the video on slide 6 (the teammate's screen recording) and say
the same words.

## 6 · Safety: how it works, measured · 3:00–3:55

**Who:** Teammate. **Screen:** slide 7 "Two safety layers. We only add the first.", then slide 8 "Measured in a live
session."

*[Slide 7.]*

> How does it stop the robot? Two layers. Layer one is ours: MediaPipe hand detection on the laptop CPU, 31.7
> milliseconds per frame. MAESTRO's rule decides: brief or persistent. To stop, MAESTRO presses Pause
> in KUKA's simulator. For the physical arm we have written a KRL interrupt; testing it is the next step.
> Layer two is KUKA's own torque safety. We don't touch it: zero changes to the safety PLC, so no substantial
> modification under Article 18.

*[Slide 8.]*

> And we measured it in a live session, with a real webcam and KUKA's virtual controller: 23 raw safety events
> became 5 alerts for the supervisor. 78 percent fewer. 12 of 17 stops recovered on their own. All 45 audit records
> verify.

**Teammate to confirm before the pitch:**
- The slide 8 numbers come from the **virtual KRC5 controller session** (`maestro_audit_log.json`), not from the
  physical arm. Keep "KUKA's virtual controller" in the sentence.

**Fallback:** if time is short, skip the last sentence of slide 7 and go straight to slide 8.

## 7 · Business and ask · 3:55–4:30

**Who:** Presenter. **Screen:** slide 9 "A pilot, measured per shift."

> One human, many robots, one rule: in the twin and on KUKA's simulator.
> Next is a pilot with a warehouse integrator, sold per robot per month. We add a layer above each robot's own
> safety, and we measure one number per shift: interruptions, with every missed hazard checked.
> Our night‑shift rates are assumptions; the pilot measures the real ones.
> Our ask: one integrator, one night shift. MAESTRO. Thank you.

---

## Where each number comes from

| Number | Source |
|---|---|
| 1 supervisor, 100 robots, 47.6 / 8.7 / 0.86, −98.2 %, 154 of 154, 200 nights, seed 42, 3 s, 2.6 m, 600 Hz, 1.5 s, 5.5 s, 5× in 30 s, §3.2.4 | `maestro_sim/TEAM_RECAP.md`, `maestro_sim/README.md` |
| 32 days, 20 January 2027, no grace period, 23 → 5, −78.3 %, 12 / 17, 70.6 %, 31.7 ms, p95 39.6 ms, 45 / 45, 0 PLC changes | `project-maestro/docs/PITCH_METRICS.md` |
| ≥ 72 % confidence, BRAKE F on $IN[1], torque safety untouched | `project-maestro/cobot-vision-safety/README.md`, `kuka_test_tube_pick.src` |
| Sold per robot per month, through integrators | `project-maestro/docs/eu2027_regulatory_brief.md` |

## Never say

- That we stop a physical arm. The stop pauses KUKA's simulator (`iiQWorks.Sim`); the webcam and the hand are real.
- That the twin's arm is the LBR iisy. It is the KUKA **iiwa 14** model. Only the teammate's arm, in `iiQWorks.Sim`, is the iisy.
- That anything scripted is learned: the cobot's pick‑and‑place cycle, the drone's altitude, the people's paths and the
  twin's hand distance (it stands in for the webcam) are scripted.
- That the night shift is 100 robots in 3D. It is a statistical event simulation, and its event rates are assumptions.
- That the 23 → 5 session ran on the physical arm. It ran on KUKA's virtual KRC5 controller in `iiQWorks.Sim`.
- That Layer 1 is safety‑rated. It is an operational pre‑stop; KUKA's certified torque safety is the safety layer.
- Numbers left out on purpose: the "150,000 euros" line from the 30 s video, the "€15k–€40k" losses and "5–10 → 50–100
  robots per supervisor" from the regulatory brief (estimates, not measured), and the "2.3×–4× faster than a human
  E‑stop" comparison (it rests on assumed human reaction times).
