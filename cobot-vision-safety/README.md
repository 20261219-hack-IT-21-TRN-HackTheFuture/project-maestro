# Maestro · Cobot Double-Safety Vision Guardian (`KUKA LBR iisy 6 R1300`)

Real-time contactless hand-safety pre-stop engine + EU Machinery Regulation `(EU) 2023/1230` supervisory & tamper-evident audit console, tested live on **KUKA `iiQWorks.Sim Basic 1.4`** (`KSS 9.4.0` Virtual KRC5 Controller, `LBR iisy 6 R1300` + Zimmer gripper test-tube pick task).

## Double-Safety Architecture (EU 2023/1230 Aligned — Zero Art. 18 PLC Modification)

1. **Layer 1 — Contactless Vision Pre-Stop (Non-Safety-Rated Operational Layer):**
   - Multi-camera real-time hand detection (**Google MediaPipe `HandLandmarker`**) supporting laptop webcams + dynamic smartphone cameras (USB via Iriun/DroidCam or Wi-Fi via IP Webcam).
   - **3-layer anti-false-positive filtering:** ≥72% confidence threshold, minimum hand-area filter (ignores distant passersby), and 3-frame temporal confirmation (~60–90 ms); once a real hand is confirmed, **even 1 fingertip** crossing into the inner safety box triggers an instant stop.
   - **ISO 10218:2025 SSM zones:** Outer yellow *Approach Warning* (logged locally without spamming the supervisor) + inner red *Contactless Stop* (freezes the cobot pick-and-place task *before* physical contact).
   - **Maestro Smart Escalation (Track 6 — *Many robots, one human*):**
     - Brief hand pass (<5.5s) → pauses immediately, then auto-resumes safely after 1.5s clear zone (*Local Safe Recovery — supervisor not woken*).
     - Persistent (≥5.5s) or repeated (≥5x in 30s) intrusion → locks auto-resume and emits **one grouped Supervisor Escalation** requiring explicit **EU §3.2.4 Visibility Check + Safe Resume** on the web console (`http://127.0.0.1:8000`).
2. **Layer 2 — Certified Hardware Safety (Untouched KUKA Safety PLC):**
   - KUKA `LBR iisy 6 R1300`'s built-in 6-axis joint torque safety controller (`CollDetect_UserAction`, PL d / Cat. 3) remains completely unmodified—avoiding **EU Machinery Regulation 2023/1230 Article 18** (*Substantial modification*) recertification liability.
3. **Tamper-Evident Audit Ledger (Annex III §1.1.9 & §1.2.1):**
   - Every stop, recovery, escalation, and blocked remote override is cryptographically linked (`prev_hash` + `SHA-256`) and verifiable in one click on the Maestro dashboard.

---

## Quick Start (Windows + `iiQWorks.Sim`)

```powershell
cd cobot-vision-safety
pip install -r requirements.txt
python maestro_safety_guard.py --cameras 0 --bridge iiqworks
```
*(Or simply double-click `RUN_MAESTRO_SAFETY.bat`! On first launch, `hand_landmarker.task` is downloaded automatically if not present.)*

### Multi-Camera Dynamic Surveillance (Laptop + Smartphones)
- **USB / Wi-Fi Smartphone via Iriun or DroidCam:**
  ```powershell
  python maestro_safety_guard.py --cameras 0 1 --bridge iiqworks --full-frame
  ```
- **Android Smartphone via IP Webcam (MJPEG URL):**
  ```powershell
  python maestro_safety_guard.py --cameras 0 http://192.168.1.42:8080/video --bridge iiqworks --full-frame
  ```

### Calibration & Controls (`iiQWorks.Sim Basic 1.4`)
1. Place `iiQWorks.Sim` on the left half of the screen with the Play/Pause button (`▶ / ❚❚`) visible.
2. Start the cobot loop (`DEMO_FIALETTE` / `Main`).
3. Click once on the Maestro webcam window, hover your cursor over `iiQWorks.Sim`'s Play/Pause button (without clicking), and press **`C`** (beep confirms saved coordinates).
4. Hotkeys:
   - **`C`** — Calibrate `iiQWorks.Sim` Play/Pause position (DPI-aware)
   - **`X`** — Test click Pause/Play (stays synced with Maestro state)
   - **`S`** — Sync state to `RUNNING` if resumed manually
   - **`F`** — Toggle Full-Frame Danger Mode
   - **`[` / `]`** — Shrink / grow Red Safety Zone
   - **`R`** — Supervisor Safe Resume (after zone is clear)
   - **`P`** — Manual Emergency Hold
   - **`T`** — Log Layer-2 Hardware Torque Stop event
   - **`Q`** — Quit

### Production Hardware Deployment Path (`kuka_test_tube_pick.src`)
When connected via Ethernet (KLI) to a physical **KUKA `LBR iisy 6 R1300`** (`KSS 9.4.0`), `robot_bridges.py` provides ready-made `OPCUABridge` and `TCPSocketBridge` adapters paired with the KRL `INTERRUPT` (`BRAKE F` on `$IN[1]`) in `kuka_test_tube_pick.src`.

---

## Files
- `maestro_safety_guard.py` — Multi-camera MediaPipe HandLandmarker guardian & Maestro escalation state machine.
- `maestro_audit.py` — FastAPI live supervisory console (`http://127.0.0.1:8000`) & SHA-256 hash-chained audit ledger.
- `robot_bridges.py` — Pluggable stop/resume bridges (`IIQWorksClickBridge`, `TCPSocketBridge`, `OPCUABridge`).
- `kuka_test_tube_pick.src` — Production KRL test-tube pick loop with `$IN[1]` contactless pre-stop interrupt (`BRAKE F`).
- `RUN_MAESTRO_SAFETY.bat` — One-click Windows launcher.

## AI Tools Disclosure (Hackathon Rules §7)
- **Vision Model:** Google MediaPipe `HandLandmarker` (`float16`, CPU XNNPACK).
- **Development Assistance:** Gemini (Antigravity), Claude, and Codex were used for architecture design, regulatory research, and code scaffolding.
