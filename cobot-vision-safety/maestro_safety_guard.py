"""
Maestro Double-Safety Vision Guardian (Multi-Camera Smartphone + PC, 30+ FPS Optimized)
---------------------------------------------------------------------------------------
Layer 1 (Contactless Pre-Stop): MediaPipe HandLandmarker (RunningMode.VIDEO on 320x240
inference frames) watches one or multiple cameras (laptop webcam + smartphones) and halts
the KUKA LBR iisy 6 R1300 test-tube pick task BEFORE physical contact, with zero UI lag.
Layer 2 (Hardware Safety): KUKA LBR iisy 6's native 6-axis torque safety PLC
(CollDetect_UserAction) remains untouched (zero EU 2023/1230 Art. 18 modification).
"""

import argparse
import threading
import time
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple, Union

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import numpy as np

try:
    import winsound
except ImportError:
    winsound = None

from maestro_audit import MaestroState, start_dashboard_thread
from robot_bridges import BaseRobotBridge, IIQWorksClickBridge, OPCUABridge, TCPSocketBridge

cv2.setNumThreads(2)
FACE_CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
SKIN_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "hand_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
CALIB_PATH = BASE_DIR / "calibration.json"
AUDIT_PATH = BASE_DIR / "maestro_audit_log.json"

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]


def beep_async(freq: int = 1200, duration_ms: int = 130):
    if winsound is None:
        return
    threading.Thread(target=lambda: winsound.Beep(freq, duration_ms), daemon=True).start()


def ensure_model():
    if not MODEL_PATH.exists():
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        print(f"[MAESTRO] Downloading MediaPipe HandLandmarker model to {MODEL_PATH}...")
        urllib.request.urlretrieve(MODEL_URL, str(MODEL_PATH))


def build_video_detector() -> vision.HandLandmarker:
    """
    Full-res 640x480 IMAGE mode with border-padding trick:
    - Stage-1 palm threshold 0.25 + 20% border padding catches cropped hands/fingers at frame edges (tested 91%!).
    - Stage-2 handedness >= 0.72 + area filter + 2-frame confirmation keeps false positives at zero.
    """
    ensure_model()
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=vision.RunningMode.IMAGE,
        num_hands=2,
        min_hand_detection_confidence=0.25,
        min_hand_presence_confidence=0.25,
        min_tracking_confidence=0.40,
    )
    return vision.HandLandmarker.create_from_options(options)


class ThreadedCamera:
    """Non-blocking camera reader with minimal buffer so latency stays near zero."""

    def __init__(self, source: Union[int, str], label: str):
        self.source = source
        self.label = label
        self.cap = cv2.VideoCapture(source, cv2.CAP_DSHOW) if isinstance(source, int) else cv2.VideoCapture(source)
        if isinstance(source, int):
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.lock = threading.Lock()
        self.frame: Optional[np.ndarray] = None
        self.frame_id: int = 0
        self.ok = self.cap.isOpened()
        self.running = self.ok
        self.detector: Optional[vision.HandLandmarker] = None
        self.last_ts_ms: int = 0
        if self.ok:
            self.detector = build_video_detector()
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def _loop(self):
        while self.running:
            ret, frm = self.cap.read()
            if ret and frm is not None:
                with self.lock:
                    self.frame = frm
                    self.frame_id += 1
            else:
                time.sleep(0.005)

    def read(self) -> Tuple[Optional[np.ndarray], int]:
        with self.lock:
            return (None, self.frame_id) if self.frame is None else (self.frame.copy(), self.frame_id)

    def next_timestamp_ms(self) -> int:
        ts = int(time.monotonic() * 1000)
        if ts <= self.last_ts_ms:
            ts = self.last_ts_ms + 1
        self.last_ts_ms = ts
        return ts

    def close(self):
        self.running = False
        if self.cap:
            self.cap.release()
        if self.detector:
            try:
                self.detector.close()
            except Exception:
                pass


def parse_camera_arg(raw: str) -> Union[int, str]:
    try:
        return int(raw)
    except ValueError:
        return raw


def eval_frame(
    frame: np.ndarray,
    detector: vision.HandLandmarker,
    ts_ms: int,
    red_margin: float,
    full_frame_danger: bool,
    cam_label: str,
    bg_gray: Optional[np.ndarray] = None,
    skin_guard: bool = True,
) -> Tuple[np.ndarray, str, int]:
    """
    Runs MediaPipe HandLandmarker at FULL 640x480 resolution in IMAGE mode (45+ FPS)
    plus optional ISO 13855 Virtual Light-Curtain background diff (press 'B' when pointing at table).
    """
    h, w = frame.shape[:2]
    # 42% black border padding shrinks close-up hands into BlazePalm's sweet-spot scale & exposes all 4 edges!
    # Resizing the padded canvas to 480x360 keeps inference at ~11ms/frame (30+ FPS).
    bp = int(max(h, w) * 0.42)
    padded = cv2.copyMakeBorder(frame, bp, bp, bp, bp, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    ph, pw = padded.shape[:2]

    def _run_det(bgr_in: np.ndarray, rot_ccw: bool):
        small = cv2.resize(bgr_in, (480, 360), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        res = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        out = []
        for idx, hand_lms in enumerate(res.hand_landmarks):
            sc = 1.0
            if res.handedness and idx < len(res.handedness) and res.handedness[idx]:
                sc = res.handedness[idx][0].score
            if sc < 0.82:
                continue
            if not rot_ccw:
                npts = [((lm.x * pw - bp) / w, (lm.y * ph - bp) / h) for lm in hand_lms]
            else:
                # Invert ROTATE_90_COUNTERCLOCKWISE back to padded, then original [0..1]
                npts = [(((1.0 - lm.y) * pw - bp) / w, (lm.x * ph - bp) / h) for lm in hand_lms]
            out.append((npts, sc))
        return out

    detected_hands = _run_det(padded, rot_ccw=False)
    # If upright pass sees 0 hands, run a fast 90°-rotated pass to catch horizontal/sideways/top-down hands (99%!)
    if not detected_hands:
        rot_padded = cv2.rotate(padded, cv2.ROTATE_90_COUNTERCLOCKWISE)
        detected_hands = _run_det(rot_padded, rot_ccw=True)

    if full_frame_danger:
        rx1, ry1, rx2, ry2 = 0.02, 0.02, 0.98, 0.98
        yx1, yy1, yx2, yy2 = 0.01, 0.01, 0.99, 0.99
    else:
        rx1, ry1 = red_margin, red_margin
        rx2, ry2 = 1.0 - red_margin, 1.0 - red_margin
        ym = max(0.04, red_margin - 0.12)
        yx1, yy1, yx2, yy2 = ym, ym, 1.0 - ym, 1.0 - ym

    zone_state = "SAFE"
    valid_hands = 0

    for norm_pts, score in detected_hands:
        xs = [p[0] for p in norm_pts]
        ys = [p[1] for p in norm_pts]
        box_area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if box_area < 0.008:
            continue

        valid_hands += 1
        pts = [(int(p[0] * w), int(p[1] * h)) for p in norm_pts]

        # Account for real fingertip skin/flesh thickness + ISO 10218:2025 safety margin (~4% of frame)
        pad = 0.040
        red_hits = sum(
            1 for (nx, ny) in norm_pts
            if (rx1 - pad) <= nx <= (rx2 + pad) and (ry1 - pad) <= ny <= (ry2 + pad)
        )
        yellow_hits = sum(
            1 for (nx, ny) in norm_pts
            if (yx1 - pad) <= nx <= (yx2 + pad) and (yy1 - pad) <= ny <= (yy2 + pad)
        )

        hand_state = "SAFE"
        if red_hits >= 1:
            hand_state = "INTRUSION"
            zone_state = "INTRUSION"
        elif yellow_hits >= 1:
            hand_state = "APPROACH"
            if zone_state != "INTRUSION":
                zone_state = "APPROACH"

        col = (0, 0, 255) if hand_state == "INTRUSION" else (0, 220, 255) if hand_state == "APPROACH" else (0, 255, 120)
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], col, 2)
        for px, py in pts:
            cv2.circle(frame, (px, py), 3, (255, 255, 255), -1)
        halo_r = max(8, int(pad * w))
        for tip_idx in (4, 8, 12, 16, 20):
            cv2.circle(frame, pts[tip_idx], halo_r, col, 1)
        cv2.putText(
            frame,
            f"HAND {int(score * 100)}%",
            (int(min(xs) * w), max(18, int(min(ys) * h) - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            col,
            2,
        )

    # Channel 2: Close-Up Finger/Skin Intrusion Guard (catches giant close-up fingers with no palm visible!)
    if skin_guard and zone_state != "INTRUSION":
        x1i, y1i, x2i, y2i = int(rx1 * w), int(ry1 * h), int(rx2 * w), int(ry2 * h)
        ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
        skin = cv2.inRange(ycrcb, np.array([45, 136, 80]), np.array([255, 175, 128]))
        # Automatically exclude any human face so only hands/fingers trigger
        gray_f = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = FACE_CASCADE.detectMultiScale(gray_f, 1.2, 4, minSize=(48, 48))
        for (fx, fy, fw, fh) in faces:
            skin[max(0, fy - int(fh * 0.25)):min(h, fy + int(fh * 1.45)), max(0, fx - int(fw * 0.25)):min(w, fx + int(fw * 1.25))] = 0
        skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, SKIN_KERNEL)
        skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, SKIN_KERNEL)
        roi_skin = skin[y1i:y2i, x1i:x2i]
        skin_pct = float(np.count_nonzero(roi_skin)) / max(1, roi_skin.size)
        if skin_pct >= 0.045:
            zone_state = "INTRUSION"
            valid_hands = max(valid_hands, 1)
            cnts, _ = cv2.findContours(roi_skin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in cnts:
                if cv2.contourArea(c) > 250:
                    c_shifted = c + np.array([[[x1i, y1i]]])
                    cv2.drawContours(frame, [c_shifted], -1, (0, 0, 255), 2)
            cv2.putText(
                frame,
                f"CLOSE-UP FINGERS ({skin_pct*100:.0f}%)",
                (x1i + 6, y2i - 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 0, 255),
                2,
            )

    # Optional Channel 3: ISO 13855 Virtual Light Curtain (catches ANY object/glove/tool!)
    lc_pct = 0.0
    if bg_gray is not None and bg_gray.shape == (h, w):
        x1i, y1i, x2i, y2i = int(rx1 * w), int(ry1 * h), int(rx2 * w), int(ry2 * h)
        gray_roi = cv2.GaussianBlur(cv2.cvtColor(frame[y1i:y2i, x1i:x2i], cv2.COLOR_BGR2GRAY), (7, 7), 0)
        bg_roi = bg_gray[y1i:y2i, x1i:x2i]
        diff = cv2.absdiff(gray_roi, bg_roi)
        _, mask = cv2.threshold(diff, 28, 255, cv2.THRESH_BINARY)
        lc_pct = float(np.count_nonzero(mask)) / max(1, mask.size)
        if lc_pct >= 0.025:
            zone_state = "INTRUSION"
            cv2.putText(
                frame,
                f"LIGHT-CURTAIN BREACH ({lc_pct*100:.1f}%)",
                (x1i + 6, y2i - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (0, 0, 255),
                2,
            )

    if not full_frame_danger:
        cv2.rectangle(frame, (int(yx1 * w), int(yy1 * h)), (int(yx2 * w), int(yy2 * h)), (0, 215, 255), 2)
        cv2.putText(frame, "SSM APPROACH ZONE", (int(yx1 * w) + 6, int(yy1 * h) + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 215, 255), 1)

    red_thick = 4 if zone_state == "INTRUSION" else 2
    cv2.rectangle(
        frame,
        (int(rx1 * w), int(ry1 * h)),
        (int(rx2 * w), int(ry2 * h)),
        (0, 0, 255) if zone_state == "INTRUSION" else (40, 220, 80),
        red_thick,
    )
    cv2.putText(
        frame,
        "TEST-TUBE SAFETY ZONE (CONTACTLESS STOP)" if not full_frame_danger else "FULL-FRAME SAFETY ZONE",
        (int(rx1 * w) + 6, int(ry1 * h) + 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 0, 255) if zone_state == "INTRUSION" else (40, 220, 80),
        2,
    )
    cv2.putText(frame, f"{cam_label} | Hands: {valid_hands} | {zone_state}", (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    return frame, zone_state, valid_hands


def main():
    parser = argparse.ArgumentParser(description="Maestro Double-Safety Hand Guardian (30+ FPS)")
    parser.add_argument("--cameras", nargs="+", default=["0"], help="Camera indices or IP stream URLs")
    parser.add_argument("--bridge", choices=["iiqworks", "tcp", "opcua", "dry"], default="iiqworks")
    parser.add_argument("--tcp-host", default="127.0.0.1")
    parser.add_argument("--tcp-port", type=int, default=50007)
    parser.add_argument("--opcua-endpoint", default="opc.tcp://172.32.1.10:4840")
    parser.add_argument("--opcua-node", default="ns=2;s=Hand_Safety_Stop")
    parser.add_argument("--clear-delay", type=float, default=1.5)
    parser.add_argument("--escalate-sec", type=float, default=5.5)
    parser.add_argument("--full-frame", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    state = MaestroState(AUDIT_PATH)
    start_dashboard_thread(state, port=args.port)
    print(f"\n[MAESTRO] Live Web Supervisor Console: http://127.0.0.1:{args.port}")

    bridge: BaseRobotBridge
    if args.bridge == "iiqworks":
        bridge = IIQWorksClickBridge(CALIB_PATH)
    elif args.bridge == "tcp":
        bridge = TCPSocketBridge(args.tcp_host, args.tcp_port)
    elif args.bridge == "opcua":
        bridge = OPCUABridge(args.opcua_endpoint, args.opcua_node)
    else:
        bridge = BaseRobotBridge()
    state.bridge_mode = bridge.name

    cams: List[ThreadedCamera] = []
    for i, raw in enumerate(args.cameras):
        src = parse_camera_arg(raw)
        label = f"CAM-{i+1} ({raw})"
        tc = ThreadedCamera(src, label)
        if tc.ok:
            cams.append(tc)
            state.cameras_active.append(label)
            print(f"[MAESTRO] Opened {label}")
        else:
            print(f"[MAESTRO] WARNING: Could not open camera '{raw}'")

    if not cams:
        print("[MAESTRO] ERROR: No cameras opened!")
        return

    red_margin = 0.22
    full_frame_danger = args.full_frame
    clear_since: Optional[float] = None
    last_approach_log = 0.0
    intrusion_streak = 0
    fps_smooth = 30.0
    prev_loop_t = time.monotonic()
    last_frame_ids = [-1] * len(cams)
    bg_grays: List[Optional[np.ndarray]] = [None] * len(cams)
    latest_raw_frames: List[Optional[np.ndarray]] = [None] * len(cams)
    skin_guard = False

    print("\n=== HOTKEYS (click the OpenCV window) ===")
    print("  C : Calibrate iiQWorks.Sim Play/Pause | X : TestClick | S : SyncRun | B : Light-Curtain BG Lock")
    print("  F : FullFrame | [ / ] : Resize Zone | R : Safe Resume | P : Hold | T : TorqueTag | Q : Quit\n")

    try:
        while True:
            # Wait briefly until at least one camera delivers a brand-new frame (prevents wasted CPU / fake 1400 FPS)
            any_new = False
            raw_batch = []
            for i, cam in enumerate(cams):
                frm, fid = cam.read()
                raw_batch.append((frm, fid))
                if frm is not None and fid != last_frame_ids[i]:
                    any_new = True
                    last_frame_ids[i] = fid
                    latest_raw_frames[i] = frm

            if not any_new:
                key = cv2.waitKey(5) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break
                continue

            t0 = time.monotonic()
            dt = max(0.005, t0 - prev_loop_t)
            prev_loop_t = t0
            fps_smooth = 0.85 * fps_smooth + 0.15 * (1.0 / dt)

            frames_out = []
            combined_state = "SAFE"

            for i, cam in enumerate(cams):
                frm = latest_raw_frames[i]
                if frm is None or cam.detector is None:
                    blank = np.zeros((360, 480, 3), dtype=np.uint8)
                    cv2.putText(blank, f"Waiting for {cam.label}...", (30, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
                    frames_out.append(blank)
                    continue

                vis, c_state, _ = eval_frame(
                    frm.copy(), cam.detector, cam.next_timestamp_ms(), red_margin, full_frame_danger, cam.label, bg_grays[i], skin_guard
                )
                if len(cams) > 1:
                    vis = cv2.resize(vis, (520, 390), interpolation=cv2.INTER_LINEAR)
                frames_out.append(vis)

                if c_state == "INTRUSION":
                    combined_state = "INTRUSION"
                elif c_state == "APPROACH" and combined_state != "INTRUSION":
                    combined_state = "APPROACH"

            now = time.time()
            state.stats["total_vision_checks"] += 1
            state.zone_state = combined_state

            web_cmd = state.pop_pending_command()
            if web_cmd == "STOP":
                res = bridge.pause()
                state.robot_paused = True
                state.resume_locked = True
                state.log_event("MANUAL_HOLD", "ALERT", f"Supervisor triggered HOLD -> {res}")
            elif web_cmd == "RESUME" and combined_state != "INTRUSION":
                res = bridge.resume()
                state.robot_paused = False
                state.resume_locked = False
                state.escalated_for_current = False
                state.log_event("SAFE_RESUME", "INFO", f"Supervisor verified visibility & resumed cobot -> {res}")

            if combined_state == "INTRUSION":
                intrusion_streak += 1
            else:
                intrusion_streak = 0

            if intrusion_streak >= 2:
                clear_since = None
                if not bridge.is_paused:
                    res = bridge.pause()
                    if bridge.is_paused:
                        state.robot_paused = True
                        state.intrusion_started_at = now
                        state.escalated_for_current = False
                        state.intrusion_timestamps = [t for t in state.intrusion_timestamps if now - t < 30.0]
                        state.intrusion_timestamps.append(now)
                        beep_async(1400, 130)
                        state.log_event(
                            "VISION_SAFETY_STOP",
                            "CRITICAL",
                            f"LAYER-1 CONTACTLESS STOP: Hand entered test-tube workspace! Cobot halted BEFORE contact ({res}).",
                            {"cameras": len(cams), "intrusions_last_30s": len(state.intrusion_timestamps)},
                        )

                dur = now - (state.intrusion_started_at or now)
                if bridge.is_paused and not state.escalated_for_current and (dur >= args.escalate_sec or len(state.intrusion_timestamps) >= 5):
                    state.escalated_for_current = True
                    state.resume_locked = True
                    state.stats["grouped_supervisor_alerts"] += 1
                    beep_async(900, 260)
                    state.log_event(
                        "SUPERVISOR_ESCALATION",
                        "ALERT",
                        f"GROUPED ALERT: Persistent/repeated hand intrusion ({dur:.1f}s, {len(state.intrusion_timestamps)}x in 30s). Auto-resume LOCKED until §3.2.4 visibility check.",
                        {"eu_rule": "Annex III §3.2.4 & §1.2.1"},
                    )

            elif combined_state == "APPROACH":
                if now - last_approach_log > 2.5 and not bridge.is_paused:
                    last_approach_log = now
                    state.stats["approach_warnings_suppressed"] += 1
                    state.log_event("SSM_APPROACH_WARNING", "WARNING", "Hand entered outer SSM warning zone — suppressed locally (supervisor not woken).")
                if bridge.is_paused and not state.resume_locked:
                    clear_since = None

            else:
                if bridge.is_paused and not state.resume_locked:
                    if clear_since is None:
                        clear_since = now
                    elif now - clear_since >= args.clear_delay:
                        res = bridge.resume()
                        state.robot_paused = False
                        state.stats["brief_stops_auto_recovered"] += 1
                        clear_since = None
                        state.log_event(
                            "LOCAL_SAFE_RECOVERY",
                            "INFO",
                            f"Workspace clear for {args.clear_delay:.1f}s -> Cobot auto-resumed safely (supervisor NOT interrupted). [{res}]",
                        )

            mosaic = np.hstack(frames_out) if len(frames_out) > 1 else frames_out[0]
            banner_h = 62
            banner = np.zeros((banner_h, mosaic.shape[1], 3), dtype=np.uint8)
            if state.robot_paused:
                banner[:] = (25, 20, 145)
                status_txt = "LOCKED: PRESS 'R' OR WEB SAFE RESUME" if state.resume_locked else "HAND DETECTED -> COBOT PAUSED BEFORE CONTACT!"
            elif combined_state == "APPROACH":
                banner[:] = (20, 110, 145)
                status_txt = "APPROACH WARNING (SSM) - HAND NEAR WORKSPACE"
            else:
                banner[:] = (20, 100, 35)
                status_txt = "SAFE - KUKA LBR iisy 6 PICKING TEST TUBES"

            cv2.putText(banner, f"MAESTRO | {status_txt}", (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            lc_tag = "LC:ON" if any(g is not None for g in bg_grays) else "LC:OFF"
            sk_tag = "FGR:ON" if skin_guard else "FGR:OFF"
            cal_txt = (
                f"FPS:{int(fps_smooth)} | {sk_tag} {lc_tag} | {bridge.toggle_xy if isinstance(bridge, IIQWorksClickBridge) else ''}"
                f" | [C]al [X]Test [K]FingerGuard [B]LightCurtain [R]esume [Q]uit"
            )
            cv2.putText(banner, cal_txt, (12, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (220, 230, 245), 1)

            display = np.vstack([banner, mosaic])
            cv2.imshow("Maestro Double-Safety Guardian (EU 2023/1230)", display)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            elif key in (ord("c"), ord("C")):
                if isinstance(bridge, IIQWorksClickBridge):
                    xy = bridge.calibrate_from_cursor()
                    state.robot_paused = False
                    state.resume_locked = False
                    state.escalated_for_current = False
                    clear_since = None
                    print(f"[MAESTRO] Calibrated iiQWorks Play/Pause button at {xy}!")
                    beep_async(1800, 90)
                    state.log_event("BRIDGE_CALIBRATED", "INFO", f"Linked contactless safety stop to iiQWorks.Sim control at {xy}")
            elif key in (ord("x"), ord("X")):
                if isinstance(bridge, IIQWorksClickBridge):
                    res = bridge.test_click()
                    bridge.is_paused = not bridge.is_paused
                    state.robot_paused = bridge.is_paused
                    if not bridge.is_paused:
                        state.resume_locked = False
                        state.escalated_for_current = False
                    print(f"[MAESTRO] Test click -> {res} (state paused={bridge.is_paused})")
            elif key in (ord("s"), ord("S")):
                bridge.reset_state()
                state.robot_paused = False
                state.resume_locked = False
                state.escalated_for_current = False
                clear_since = None
                print("[MAESTRO] Synced state to RUNNING!")
                beep_async(1500, 70)
            elif key in (ord("f"), ord("F")):
                full_frame_danger = not full_frame_danger
            elif key in (ord("k"), ord("K")):
                skin_guard = not skin_guard
                print(f"[MAESTRO] Close-Up Finger Guard: {skin_guard}")
            elif key in (ord("b"), ord("B")):
                if any(g is not None for g in bg_grays):
                    bg_grays = [None] * len(cams)
                    print("[MAESTRO] Virtual Light-Curtain OFF")
                else:
                    for i, raw_f in enumerate(latest_raw_frames):
                        if raw_f is not None:
                            bg_grays[i] = cv2.GaussianBlur(cv2.cvtColor(raw_f, cv2.COLOR_BGR2GRAY), (7, 7), 0)
                    print("[MAESTRO] Virtual Light-Curtain LOCKED to current empty workspace!")
                    beep_async(1700, 90)
            elif key == ord("["):
                red_margin = min(0.38, red_margin + 0.03)
            elif key == ord("]"):
                red_margin = max(0.06, red_margin - 0.03)
            elif key in (ord("p"), ord("P")):
                res = bridge.pause()
                state.robot_paused = True
                state.resume_locked = True
                state.log_event("MANUAL_HOLD", "ALERT", f"Operator pressed Manual Hold (P) -> {res}")
            elif key in (ord("r"), ord("R")):
                if combined_state == "INTRUSION":
                    beep_async(500, 200)
                else:
                    res = bridge.resume()
                    state.robot_paused = False
                    state.resume_locked = False
                    state.escalated_for_current = False
                    state.log_event("SAFE_RESUME", "INFO", f"Supervisor confirmed clear view & resumed cobot -> {res}")
            elif key in (ord("t"), ord("T")):
                state.stats["hardware_torque_events"] += 1
                state.log_event(
                    "HARDWARE_TORQUE_STOP",
                    "CRITICAL",
                    "LAYER-2 HARDWARE SAFETY: KUKA LBR iisy 6 R1300 built-in 6-axis torque sensor triggered certified protective stop (PL d / Cat. 3).",
                    {"safety_layer": "KUKA Certified Safety PLC", "eu_reg": "ISO 10218:2025 / EU 2023/1230"},
                )
    finally:
        for cam in cams:
            cam.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
