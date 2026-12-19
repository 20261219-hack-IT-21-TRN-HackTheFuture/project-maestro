# MAESTRO — Plain-English Guide: How Everything Works & Jury Q&A Playbook

> This guide explains **in plain, everyday English** how Maestro's **Double-Safety** system protects humans around the **KUKA LBR iisy 6 R1300** cobot, how the KUKA technician can inject our exported files onto the physical robot via USB, and exactly how to answer tough jury questions with confidence.

---

## 1. What We Built (Explained in 30 Seconds)

Picture a cobot arm continuously picking and placing lab test tubes while a human works nearby. When the human reaches into the workspace, **Maestro** protects them using **two independent safety layers** aligned with **EU Machinery Regulation (EU) 2023/1230** (enforceable across Europe on **20 January 2027—32 days from today**):

1. **Layer 1 — The "Eyes" (Contactless Pre-Stop):**
   - One or more standard cameras (the laptop webcam and/or smartphones pointed at the test-tube rack) monitor the workspace continuously.
   - **Google MediaPipe HandLandmarker** tracks human hands locally on CPU at **~30 FPS** (no cloud latency!) with **3 anti-false-positive filters**: ≥72% confidence, minimum hand-size filtering (ignores people walking in the background), and 3-frame confirmation (~90 ms) before triggering.
   - **Two zones (ISO 10218:2025 Speed & Separation Monitoring):**
     - **Yellow Zone (Approach):** Hand nears the workspace → logged quietly without waking the supervisor.
     - **Red Zone (Contactless Stop):** Hand enters the test-tube area → Maestro **freezes the cobot instantly BEFORE any physical contact**.
2. **Layer 2 — The Robot's "Reflexes" (Certified Hardware Torque Safety):**
   - Even if a camera loses power or is blocked, the **KUKA LBR iisy 6 R1300** has **certified 6-axis joint torque sensors** (`CollMon` / `CollDetect_UserAction`, PL d / Cat. 3) built directly into its hardware.
   - Maestro **never modifies KUKA's internal safety PLC**: touching the arm physically always triggers the certified hardware stop.

---

## 2. How This Connects to "Many Robots, One Human" (Track 6)

One night supervisor overseeing 100 robots cannot survive thousands of noisy alerts every time a worker walks past a cell. Maestro separates local self-recovery from real escalations:
- **Brief pass (< 5.5 seconds):** Hand enters → cobot freezes immediately → hand leaves → after **1.5 seconds** of clear workspace, the cobot **auto-resumes safely** (*Local Safe Recovery*). **Zero alert spam to the human supervisor.**
- **Persistent (≥ 5.5 seconds) or repeated (≥ 5x in 30s) intrusion:** Maestro **locks auto-resume** and sends **ONE grouped escalation** to the Maestro Web Console (`http://127.0.0.1:8000`).
- **EU §3.2.4 Guarded Resume:** On the dashboard, the supervisor must check the **Visibility Verification** box (*"I confirm direct/indirect camera view is clear"*) and click **`SAFE RESUME`**. Forbidden remote overrides (e.g., forcing speed to 200%) are **blocked in red** by policy.
- **Tamper-Evident Black Box (EU §1.1.9 & §1.2.1):** Every stop, recovery, escalation, and command is cryptographically linked using **SHA-256 hash chaining**. Clicking **`Verify SHA-256 Chain`** immediately proves whether any historical safety record has been altered.

---

## 3. Live Simulation Today vs. USB Injection onto the Physical KUKA Robot

### Live Demo Today (`iiQWorks.Sim Basic 1.4`)
- We run on **KUKA's official KRC5 Virtual Controller (`KSS 9.4.0`)** executing the exact venue `LBR iisy 6 R1300` + Zimmer gripper test-tube program (`Main` / `DEMO_FIALETTE`).
- Because `iiQWorks.Sim Basic 1.4` excludes the paid OPC UA add-on and our laptops have no Ethernet ports today, our non-blocking Python bridge (`IIQWorksClickBridge`) triggers Pause/Resume asynchronously (zero video lag) within <100 ms of hand detection.

### Ready-to-Inject USB Files for the Real Physical Robot
We extracted the authentic KRL programs directly from the venue's `KSS_9.4.0_LBRiisy6_zimmer.vcmx` project and created a ready-to-load USB bundle inside the repository:

📁 **`robot-export/MAESTRO_READY_FOR_USB/`** contains the exact file pair for a FAT32 USB stick:
1. **`MAESTRO_DEMO_FIALETTE.src`** — The real venue test-tube pick program (preserving every calibrated vial coordinate and real Zimmer gripper command `Sio_SetStateAndCheck`), upgraded inside `;FOLD USER INI` with Maestro's contactless pre-stop interrupt:
   ```krl
   GLOBAL INTERRUPT DECL 10 WHEN $IN[1] == TRUE DO MAESTRO_HAND_HOLD()
   INTERRUPT ON 10
   ```
   The instant Maestro's vision PC sets `$IN[1] = TRUE` (via OPC UA or a digital input), KUKA executes **`BRAKE F`** (immediate controlled path braking) and holds position (`WAIT FOR $IN[1] == FALSE`) until the hand clears and Maestro authorizes resumption.
2. **`MAESTRO_DEMO_FIALETTE.dat`** — The paired coordinate/data file required by KUKA KSS 9.4.0 (KUKA always requires matching `.src` + `.dat` filenames).

*(Original unmodified files including `global_points.dat` are also preserved in `robot-export/original/`.)*

**How the KUKA Technician Loads It (60 seconds):**
1. Copy `MAESTRO_DEMO_FIALETTE.src` and `MAESTRO_DEMO_FIALETTE.dat` onto a FAT32 USB flash drive.
2. Plug into the SmartPAD Pro or KR C5 micro controller, log in as *Expert*, and copy both files into `KRC:\R1\Program\`.
3. Map Maestro's external stop bit to `$IN[1]` (or any free `$IN[x]`), select `MAESTRO_DEMO_FIALETTE`, and verify in **T1** mode.

---

## 4. Bulletproof Jury Q&A Cheat Sheet (Ready for the 2:30 Q&A!)

### Q1: *"Why is this running in simulation instead of on the physical arm in the room?"*
> **Answer:** *"Our laptops don't have Ethernet ports/adapters to plug into the KR C5 micro KLI port today. However, we are running on **KUKA's official KRC5 Virtual Controller (`KSS 9.4.0`)** with the venue's exact test-tube program, and we already exported the USB-ready KRL module (`MAESTRO_DEMO_FIALETTE.src/.dat`) with a real `BRAKE F` interrupt on `$IN[1]` so the KUKA technician can drop it directly onto the physical arm."*

### Q2: *"A webcam with AI is NOT safety-rated under EU law! How is this legally deployable?"*
> **Answer (Winning point!):** *"Exactly—and that's why we designed a strict Double-Safety boundary. Camera + MediaPipe is a **non-safety-rated Layer-1 operational pre-stop** that halts the task before contact and logs compliance evidence. **Layer 2** remains 100% KUKA's **certified 6-axis torque safety controller (`CollMon`, PL d / Cat. 3)**, completely untouched. Because we never alter the safety PLC, we avoid **EU Machinery Regulation 2023/1230 Article 18** substantial-modification liability—zero CE recertification needed."*

### Q3: *"Why doesn't it false-trigger whenever people walk behind the robot?"*
> **Answer:** *"Three deterministic filters: (1) 72% minimum hand confidence, (2) a minimum hand bounding-box area filter that ignores distant background people, and (3) 3-frame consecutive confirmation (~60–90 ms). Once a real hand is confirmed, **even a single fingertip** crossing the safety zone border stops the arm immediately!"*

### Q4: *"How does the robot physically stop when your camera detects a hand?"*
> **Answer:** *"In KUKA Robot Language (KRL), we registered a global hardware-monitored `INTERRUPT` on `$IN[1]`. While the arm loops through the test-tube rack, the controller watches `$IN[1]` continuously. The millisecond Maestro sets `$IN[1] = TRUE`, `BRAKE F` stops the robot immediately along its exact path without drifting, and holds until `$IN[1]` clears."*

### Q5: *"Where is the economic ROI? Why will European buyers pay for this?"*
> **Answer:** *"Three direct financial levers: (1) **Lower OPEX**: one supervisor oversees up to 100 robots because brief human passes recover locally without waking anyone; (2) **Prevented loss & downtime**: stopping before contact prevents broken lab vials, drone/cobot crashes, and line halts; (3) **Faster EU 2027 compliance**: in 32 days (20 Jan 2027), EU Regulation 2023/1230 becomes mandatory—integrators plug Maestro above mixed-brand fleets instead of spending months building custom §3.2.4 consoles and §1.1.9/§1.2.1 audit trails."*

### Q6: *"What prevents someone from editing the safety logs after an incident?"*
> **Answer:** *"Every record in Maestro's ledger is linked to the previous entry via **SHA-256 hash chaining** (aligned with Annex III §1.1.9, protection against corruption). Changing even a single character breaks the chain, and our `Verify SHA-256 Chain` button flags the exact tampered entry immediately."*

### Q7: *"Which AI models and tools did you use?"* *(Mandatory disclosure per Rules §7!)*
> **Answer:** *"At runtime we run **Google MediaPipe HandLandmarker** (`float16`, 100% local on CPU via XNNPACK—zero cloud dependency) enhanced with 42% edge-padding, 90° fallback, and an ISO 13855 virtual light-curtain (`[B]`). During development, EU regulatory research, and coding, our team used **Gemini**, **Claude**, and **Codex**."*

---

## 5. Ready-to-Speak 4:00-Minute Final Pitch Script

- **0:00–0:40 — Problem & EU 2027 Forcing Function (32 Days!):**
  *"Tonight, 100 robots run with one human supervisor. In **32 days** (20 Jan 2027), **EU Machinery Regulation 2023/1230** hits with zero grace period—mandating human supervision (§3.2.4) and tamper-proof intervention logs (§1.1.9/§1.2.1). Today, operators drown in false alarms, and touching a robot's safety PLC triggers Article 18 CE recertification."*
- **0:40–1:30 — Maestro Architecture (Double Safety, Zero Art. 18):**
  *"Maestro coordinates mixed fleets and adds a **Double-Safety** layer above any CE-marked robot: Layer 1 is local multi-camera vision (laptop + Android smartphone) with contactless pre-stop + an ISO 13855 virtual light-curtain; Layer 2 leaves KUKA's certified 6-axis torque safety (`CollMon`) 100% untouched—zero Art. 18 recertification."*
- **1:30–2:50 — LIVE DEMO (Hand → Instant Pre-Stop + Maestro Console!):**
  1. Show the KUKA `LBR iisy 6` (`DEMO_FIALETTE`) running.
  2. **Brief pass (2s):** Place hand in front of the smartphone → cobot freezes *before* contact → pull hand back → auto-resumes after 1.5s (*Local Safe Recovery*—supervisor never woken!).
  3. **Persistent block (6s):** Hold hand → auto-resume locks, **one grouped alert** appears on Maestro (`http://127.0.0.1:8000`) → check *EU §3.2.4 Visibility Check* → **`SAFE RESUME`** → click **`Test Forbidden Override`** (blocked!) + **`Verify SHA-256 Chain`**!
- **2:50–3:35 — Measured Real Metrics (`PITCH_METRICS.md`):**
  *"Measured on our live KUKA KRC5 controller run: **−78.3% supervisor interruptions** (23 raw events → 5 grouped escalations), **70.6% local auto-recoveries**, **31.7 ms median CPU latency** (**3×–5× faster** than human E-Stop reaction, stopping in ~2 cm at 0.25 m/s), **45/45 SHA-256 verified records**, plus USB-ready KRL (`MAESTRO_DEMO_FIALETTE.src/.dat`) exported directly from the venue robot."*
- **3:35–4:00 — Business Model & Mandatory AI Disclosure:**
  *"Per-robot B2B SaaS distributed through European warehouse integrators racing the Jan 20, 2027 cliff. AI disclosure: Google MediaPipe HandLandmarker at runtime; Gemini, Claude, and Codex for development and research."*

