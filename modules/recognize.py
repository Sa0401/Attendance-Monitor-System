"""
recognize.py – Real-time face recognition module.
Provides a generator that yields MJPEG frames with recognition overlays.
Handles attendance marking, voice announcements, and email notifications.
"""

import cv2
import numpy as np
import threading
import time
from datetime import date

from modules.train    import load_model_and_labels, CASCADE_PATH
from modules.database import mark_attendance, get_student_by_sid, get_settings

# ── Optional TTS ─────────────────────────────────────────────────────────────
try:
    import pyttsx3
    _TTS_AVAILABLE = True
except ImportError:
    _TTS_AVAILABLE = False

# ── Globals ───────────────────────────────────────────────────────────────────
_recognizer   = None
_label_map    = {}
_last_spoken  = {}        # student_id → last_time spoke
_marked_today = set()     # student_ids marked today (in-memory cache)
_camera_lock  = threading.Lock()
_active_cam   = None      # shared VideoCapture


def _reload_model():
    """(Re)load LBPH model from disk."""
    global _recognizer, _label_map
    _recognizer, _label_map = load_model_and_labels()


def _speak(text: str):
    """Fire-and-forget TTS."""
    if not _TTS_AVAILABLE:
        return
    def _task():
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 155)
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass
    threading.Thread(target=_task, daemon=True).start()


def _should_speak(student_id: str, cooldown: int = 8) -> bool:
    now  = time.time()
    last = _last_spoken.get(student_id, 0)
    if now - last >= cooldown:
        _last_spoken[student_id] = now
        return True
    return False


def generate_frames(confidence_threshold: int = 55):
    """
    Generator yielding MJPEG byte chunks.
    Loads model on first call, processes each webcam frame.
    """
    global _recognizer, _label_map, _marked_today

    # Reset daily cache at midnight
    today_str = date.today().isoformat()

    _reload_model()
    detector = cv2.CascadeClassifier(CASCADE_PATH)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        # Yield an error frame
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(blank, "Camera not available", (120, 240),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 220), 2)
        _, buf = cv2.imencode(".jpg", blank)
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" +
               buf.tobytes() + b"\r\n")
        return

    settings = get_settings()
    email_notify = settings.get("email_notify", "0") == "1"

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Check if date rolled over
            if date.today().isoformat() != today_str:
                today_str = date.today().isoformat()
                _marked_today.clear()

            gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(
                gray, scaleFactor=1.2, minNeighbors=5, minSize=(80, 80)
            )

            for (x, y, w, h) in faces:
                label_text = "Unknown"
                color      = (0, 0, 220)  # red-ish

                if _recognizer is not None and _label_map:
                    face_roi = gray[y:y + h, x:x + w]
                    face_roi = cv2.resize(face_roi, (160, 160))
                    num_id, dist = _recognizer.predict(face_roi)
                    confidence   = max(0, 100 - int(dist))

                    if confidence >= confidence_threshold:
                        student_id = _label_map.get(num_id, "")
                        student    = get_student_by_sid(student_id) if student_id else None

                        if student:
                            name       = student["name"]
                            dept       = student["department"]
                            label_text = f"{name}  [{confidence}%]"
                            color      = (0, 220, 80)  # green

                            # Mark attendance
                            newly_marked = mark_attendance(student_id)
                            if newly_marked:
                                _marked_today.add(student_id)
                                status_text = "Attendance Marked"
                                if _should_speak(student_id):
                                    _speak(f"Attendance marked for {name}")
                                # Email notification (async)
                                if email_notify:
                                    _trigger_email(student, newly_marked)
                            else:
                                status_text = "Already Marked"

                            cv2.putText(frame, status_text,
                                        (x, y + h + 22),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                            cv2.putText(frame, dept,
                                        (x, y + h + 44),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
                        else:
                            label_text = f"ID:{student_id} [DB miss]"
                    else:
                        label_text = f"Unknown [{confidence}%]"
                        if _should_speak("unknown", cooldown=5):
                            _speak("Unknown person detected")

                # Draw bounding box + label
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                cv2.rectangle(frame, (x, y - 28), (x + w, y), color, cv2.FILLED)
                cv2.putText(frame, label_text, (x + 4, y - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

            # Timestamp overlay
            ts = time.strftime("%Y-%m-%d  %H:%M:%S")
            cv2.putText(frame, ts, (10, frame.shape[0] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 180, 180), 1)

            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" +
                   buf.tobytes() + b"\r\n")

    finally:
        cap.release()


def _trigger_email(student: dict, newly_marked: bool):
    """Async email dispatch."""
    if not newly_marked:
        return
    from modules.email_service import send_attendance_email
    from datetime import datetime
    threading.Thread(
        target=send_attendance_email,
        kwargs={
            "to_email":  student.get("email", ""),
            "name":      student.get("name", ""),
            "date_str":  date.today().strftime("%d-%b-%Y"),
            "time_str":  datetime.now().strftime("%I:%M %p"),
        },
        daemon=True
    ).start()
