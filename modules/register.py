"""
register.py – Face dataset capture module.
Opens the webcam and captures N face images for a given student.
"""

import cv2
import os

DATASET_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dataset")
CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"


def capture_faces(student_id: str, capture_count: int = 100) -> dict:
    """
    Open webcam, detect faces and save `capture_count` images to
    dataset/{student_id}/.
    Returns {"success": bool, "count": int, "message": str}
    """
    student_dir = os.path.join(DATASET_DIR, str(student_id))
    os.makedirs(student_dir, exist_ok=True)

    detector = cv2.CascadeClassifier(CASCADE_PATH)
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        return {"success": False, "count": 0,
                "message": "❌ Camera could not be opened. Check device permissions."}

    count = 0
    try:
        while count < capture_count:
            ret, frame = cap.read()
            if not ret:
                break

            gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(
                gray, scaleFactor=1.2, minNeighbors=5, minSize=(80, 80)
            )

            for (x, y, w, h) in faces:
                count += 1
                face_roi = frame[y:y + h, x:x + w]
                face_roi = cv2.resize(face_roi, (160, 160))
                img_path = os.path.join(student_dir, f"{count}.jpg")
                cv2.imwrite(img_path, face_roi)

                # Overlay on live window
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 100), 2)
                cv2.putText(
                    frame,
                    f"Captured: {count}/{capture_count}  ID: {student_id}",
                    (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 100), 2
                )
                break  # one face per frame

            cv2.putText(
                frame, "Press Q to quit early",
                (10, frame.shape[0] - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1
            )
            cv2.imshow(f"Capturing – Student {student_id}", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    if count == 0:
        return {"success": False, "count": 0,
                "message": "❌ No faces detected. Ensure good lighting and face the camera."}

    return {
        "success": True,
        "count": count,
        "message": f"✅ {count} face images captured for student {student_id}."
    }


def delete_student_images(student_id: str) -> bool:
    """Remove the dataset folder for a given student."""
    import shutil
    student_dir = os.path.join(DATASET_DIR, str(student_id))
    if os.path.isdir(student_dir):
        shutil.rmtree(student_dir)
        return True
    return False


def list_registered_ids() -> list:
    """Return list of student IDs that have dataset folders."""
    if not os.path.isdir(DATASET_DIR):
        return []
    return [d for d in os.listdir(DATASET_DIR)
            if os.path.isdir(os.path.join(DATASET_DIR, d))]
