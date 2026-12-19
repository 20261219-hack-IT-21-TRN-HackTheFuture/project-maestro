"""
Maestro Double-Safety Vision Guardian (Multi-Camera Smartphone + PC)
--------------------------------------------------------------------
Layer 1 (Contactless Pre-Stop): MediaPipe HandLandmarker watches one or multiple
cameras (laptop webcam + smartphones via Iriun/DroidCam/IP Webcam) and halts
the KUKA LBR iisy 6 R1300 test-tube pick task BEFORE the robot touches the hand.
Layer 2 (Hardware Safety): KUKA LBR iisy 6's native 6-axis torque safety PLC
remains untouched (zero EU 2023/1230 Art. 18 substantial modification!).

Quick start:
  python maestro_safety_guard.py --cameras 0
  python maestro_safety_guard.py --cameras 0 1
  python maestro_safety_guard.py --cameras 0 http://192.168.1.42:8080/video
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

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "hand_landmarker.task"
CALIB_PATH = BASE_DIR / "calibration.json"
AUDIT_PATH = BASE_DIR / "maestro_audit_log.json"

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]


def beep_async(freq: int = 1200, duration_ms: int = 160):
    if winsound is None:
        return
    threading.Thread(target=lambda: winsound.Beep(freq, duration_ms), daemon=True).start()


class ThreadedCamera:
    """Non-blocking camera reader so Wi-Fi smartphone streams never add lag."""

    def __init__(self, source: Union[int, str], label: str):
        self.source = source
        self.label = label
        self.cap = cv2.VideoCapture(source, cv2.CAP_DSHOW) if isinstance(source, int) else cv2.VideoCapture(source)
        if isinstance(source, int):
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.lock = threading.Lock()
        self.frame: Optional[np.ndarray] = None
        self.ok = self.cap.isOpened()
        self.running = self.ok
        if self.ok:
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def _loop(self):
        while self.running:
            ret, frm = self.cap.read()
            if ret and frm is not None:
                with self.lock:
                    self.frame = frm
            else:
                time.sleep(0.02)

    def read(self) -> Optional[np.ndarray]:
        with self.lock:
            return None if self.frame is None else self.frame.copy()

    def close(self):
        self.running = False
        if self.cap:
            self.cap.release()


def parse_camera_arg(raw: str) -> Union[int, str]:
    try:
        return int(raw)
    except ValueError:
        return raw


MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"


def build_detector() -> vision.HandLandmarker:
    if not MODEL_PATH.exists():
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        print(f"[MAESTRO] Downloading MediaPipe HandLandmarker model to {MODEL_PATH}...")
        urllib.request.urlretrieve(MODEL_URL, str(MODEL_PATH))
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(MODEL_PATH)),
        num_hands=2,
        min_hand_detection_confidence=0.72,
        min_hand_presence_confidence=0.72,
        min_tracking_confidence=0.65,
    )
    return vision.HandLandmarker.create_from_options(options)


def eval_frame(
    frame: np.ndarray,
    detector: vision.HandLandmarker,
    red_margin: float,
    full_frame_danger: bool,
    cam_label: str,
) -> Tuple[np.ndarray, str, int]:
    """
    Runs MediaPipe HandLandmarker on one frame and classifies workspace risk:
      - INTRUSION: any hand landmark inside RED zone (or anywhere if full_frame_danger)
      - APPROACH:  any hand landmark inside YELLOW outer zone
      - SAFE:      no hands in danger zones
    """
    h, w = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect(mp_img)

    # Define normalized safety boxes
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

    for idx, hand_lms in enumerate(result.hand_landmarks):
        # Check confidence score from handedness classification
        score = 1.0
        if result.handedness and idx < len(result.handedness) and result.handedness[idx]:
            score = result.handedness[idx][0].score
        if score < 0.72:
            continue

        xs = [lm.x for lm in hand_lms]
        ys = [lm.y for lm in hand_lms]
        box_area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        # Ignore tiny distant background hands/faces (e.g. people walking behind the table)
        if box_area < 0.012:
            continue

        valid_hands += 1
        pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
        red_hits = sum(1 for lm in hand_lms if rx1 <= lm.x <= rx2 and ry1 <= lm.y <= ry2)
        yellow_hits = sum(1 for lm in hand_lms if yx1 <= lm.x <= yx2 and yy1 <= lm.y <= yy2)

        # Require at least 5 landmarks inside zone so stray border jitter never triggers
        hand_state = "SAFE"
        if red_hits >= 5:
            hand_state = "INTRUSION"
            zone_state = "INTRUSION"
        elif yellow_hits >= 5:
            hand_state = "APPROACH"
            if zone_state != "INTRUSION":
                zone_state = "APPROACH"

        col = (0, 0, 255) if hand_state == "INTRUSION" else (0, 220, 255) if hand_state == "APPROACH" else (0, 255, 120)
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], col, 2)
        for px, py in pts:
            cv2.circle(frame, (px, py), 4, (255, 255, 255), -1)
        cv2.putText(
            frame,
            f"HAND {int(score * 100)}%",
            (int(min(xs) * w), max(18, int(min(ys) * h) - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            col,
            2,
        )

    hands_found = valid_hands

    # Draw outer yellow zone (SSM Warning) & inner red zone (Contactless Stop)
    if not full_frame_danger:
        cv2.rectangle(
            frame,
            (int(yx1 * w), int(yy1 * h)),
            (int(yx2 * w), int(yy2 * h)),
            (0, 215, 255),
            2,
        )
        cv2.putText(
            frame,
            "SSM APPROACH ZONE (SLOW)",
            (int(yx1 * w) + 6, int(yy1 * h) + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 215, 255),
            1,
        )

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
        "TEST-TUBE SAFETY ZONE (CONTACTLESS STOP)" if not full_frame_danger else "FULL-FRAME SAFETY ZONE (ANY HAND = STOP)",
        (int(rx1 * w) + 6, int(ry1 * h) + 22),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (0, 0, 255) if zone_state == "INTRUSION" else (40, 220, 80),
        2,
    )

    cv2.putText(
        frame,
        f"{cam_label} | Hands: {hands_found} | {zone_state}",
        (10, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (255, 255, 255),
        2,
    )
    return frame, zone_state, hands_found


def main():
    parser = argparse.ArgumentParser(description="Maestro Double-Safety Hand Guardian")
    parser.add_argument(
        "--cameras",
        nargs="+",
        default=["0"],
        help="Camera indices or IP stream URLs (e.g. --cameras 0 1 OR --cameras 0 http://192.168.1.50:8080/video)",
    )
    parser.add_argument(
        "--bridge",
        choices=["iiqworks", "tcp", "opcua", "dry"],
        default="iiqworks",
        help="Robot stop bridge mode",
    )
    parser.add_argument("--tcp-host", default="127.0.0.1")
    parser.add_argument("--tcp-port", type=int, default=50007)
    parser.add_argument("--opcua-endpoint", default="opc.tcp://172.32.1.10:4840")
    parser.add_argument("--opcua-node", default="ns=2;s=Hand_Safety_Stop")
    parser.add_argument("--clear-delay", type=float, default=1.5, help="Seconds clear before auto-resume on brief pass")
    parser.add_argument("--escalate-sec", type=float, default=5.5, help="Seconds of continuous intrusion before locking for supervisor confirm")
    parser.add_argument("--full-frame", action="store_true", help="Trigger stop on ANY hand anywhere in camera frame")
    parser.add_argument("--port", type=int, default=8000, help="Maestro Web Console port")
    args = parser.parse_args()

    # Start Maestro Audit & Web Console
    state = MaestroState(AUDIT_PATH)
    start_dashboard_thread(state, port=args.port)
    print(f"\n[MAESTRO] Live Web Supervisor Console: http://127.0.0.1:{args.port}")

    # Select robot stop bridge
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

    # Open all requested cameras (laptop + smartphones)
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
        print("[MAESTRO] ERROR: No cameras opened! Check webcam / DroidCam / IP Webcam URL.")
        return

    detector = build_detector()

    red_margin = 0.22
    full_frame_danger = args.full_frame
    clear_since: Optional[float] = None
    last_approach_log = 0.0
    intrusion_streak = 0  # Require 3 consecutive frames (~90ms) to kill single-frame flickers

    print("\n=== HOTKEYS (click the OpenCV window) ===")
    print("  C       : Calibrate iiQWorks.Sim Play/Pause button (hover mouse on Play/Pause & press C!)")
    print("  F       : Toggle Full-Frame Safety Mode (any hand anywhere = STOP)")
    print("  [ / ]   : Grow / Shrink Red Safety Zone")
    print("  R       : Supervisor Safe Resume (unlocks after escalation)")
    print("  P       : Manual Safe Hold / Pause")
    print("  T       : Log Physical Hardware Torque Stop (Layer 2 double-safety demo)")
    print("  Q       : Quit\n")

    if isinstance(bridge, IIQWorksClickBridge):
        if bridge.toggle_xy:
            print(f"[MAESTRO] Loaded saved iiQWorks Play/Pause position: {bridge.toggle_xy}")
        else:
            print("[MAESTRO] TIP: Hover your mouse over iiQWorks.Sim Play/Pause button and press 'C' to link it!")

    try:
        while True:
            frames_out = []
            combined_state = "SAFE"

            for cam in cams:
                frm = cam.read()
                if frm is None:
                    blank = np.zeros((360, 480, 3), dtype=np.uint8)
                    cv2.putText(blank, f"Waiting for {cam.label}...", (30, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
                    frames_out.append(blank)
                    continue

                vis, c_state, _ = eval_frame(frm, detector, red_margin, full_frame_danger, cam.label)
                vis = cv2.resize(vis, (640, 420))
                frames_out.append(vis)

                if c_state == "INTRUSION":
                    combined_state = "INTRUSION"
                elif c_state == "APPROACH" and combined_state != "INTRUSION":
                    combined_state = "APPROACH"

            now = time.time()
            state.stats["total_vision_checks"] += 1
            state.zone_state = combined_state

            # Handle remote commands from Maestro Web Console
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

            # Core Double-Safety State Machine (3-frame temporal confirmation kills false alarms!)
            if combined_state == "INTRUSION":
                intrusion_streak += 1
            else:
                intrusion_streak = 0

            if intrusion_streak >= 3:
                clear_since = None
                if not bridge.is_paused:
                    res = bridge.pause()
                    if bridge.is_paused:
                        state.robot_paused = True
                        state.intrusion_started_at = now
                        state.escalated_for_current = False
                        state.intrusion_timestamps = [t for t in state.intrusion_timestamps if now - t < 30.0]
                        state.intrusion_timestamps.append(now)
                        beep_async(1400, 180)
                        state.log_event(
                            "VISION_SAFETY_STOP",
                            "CRITICAL",
                            f"LAYER-1 CONTACTLESS STOP: Hand entered test-tube workspace! Cobot halted BEFORE contact ({res}).",
                            {"cameras": len(cams), "intrusions_last_30s": len(state.intrusion_timestamps)},
                        )

                # Escalate into ONE grouped Maestro Supervisor alert if persistent (>=5.5s) or repeated (>=5x in 30s)
                dur = now - (state.intrusion_started_at or now)
                if bridge.is_paused and not state.escalated_for_current and (dur >= args.escalate_sec or len(state.intrusion_timestamps) >= 5):
                    state.escalated_for_current = True
                    state.resume_locked = True
                    state.stats["grouped_supervisor_alerts"] += 1
                    beep_async(900, 350)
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
                    state.log_event(
                        "SSM_APPROACH_WARNING",
                        "WARNING",
                        "Hand entered outer SSM warning zone — suppressed locally (supervisor not woken).",
                    )
                if bridge.is_paused and not state.resume_locked:
                    clear_since = None  # Wait until hand fully exits yellow zone too

            else:  # SAFE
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

            # Compose multi-camera canvas + top HUD bar
            mosaic = np.hstack(frames_out) if len(frames_out) > 1 else frames_out[0]
            banner_h = 64
            banner = np.zeros((banner_h, mosaic.shape[1], 3), dtype=np.uint8)
            if state.robot_paused:
                banner[:] = (25, 20, 145)
                status_txt = (
                    "LOCKED: CONFIRM SAFE RESUME (PRESS 'R' OR WEB UI)"
                    if state.resume_locked
                    else "HAND DETECTED -> COBOT PAUSED BEFORE CONTACT!"
                )
            elif combined_state == "APPROACH":
                banner[:] = (20, 110, 145)
                status_txt = "APPROACH WARNING (SSM) - HAND NEAR WORKSPACE"
            else:
                banner[:] = (20, 100, 35)
                status_txt = "SAFE - KUKA LBR iisy 6 PICKING TEST TUBES"

            cv2.putText(banner, f"MAESTRO | {status_txt}", (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
            cal_txt = (
                f"Bridge: {bridge.name} ({bridge.toggle_xy if isinstance(bridge, IIQWorksClickBridge) else 'live'})"
                f" | [C]alibrate [X]TestClick [S]yncRun [F]ullFrame [R]esume [Q]uit"
            )
            cv2.putText(banner, cal_txt, (14, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 230, 245), 1)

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
                    print(f"[MAESTRO] Calibrated iiQWorks Play/Pause button at {xy} (state synced to RUNNING)!")
                    beep_async(1800, 100)
                    state.log_event("BRIDGE_CALIBRATED", "INFO", f"Linked contactless safety stop to iiQWorks.Sim control at {xy}")
            elif key in (ord("x"), ord("X")):
                if isinstance(bridge, IIQWorksClickBridge):
                    res = bridge.test_click()
                    # Keep Maestro state in sync when testing with X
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
                beep_async(1500, 80)
            elif key in (ord("f"), ord("F")):
                full_frame_danger = not full_frame_danger
                print(f"[MAESTRO] Full-frame danger mode: {full_frame_danger}")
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
                    print("[MAESTRO] BLOCKED: Remove hand from safety zone before resuming!")
                    beep_async(500, 250)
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
                print("[MAESTRO] Logged Layer-2 Hardware Torque Safety Stop!")
    finally:
        for cam in cams:
            cam.close()
        try:
            detector.close()
        except Exception:
            pass
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
