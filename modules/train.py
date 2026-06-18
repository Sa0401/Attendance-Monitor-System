"""
train.py – LBPH face recognizer training module.
Reads dataset images, trains the model, and saves face_model.yml + labels.txt.
"""

import cv2
import os
import numpy as np

BASE_DIR    = os.path.dirname(os.path.dirname(__file__))
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
TRAINER_DIR = os.path.join(BASE_DIR, "trainer")
MODEL_PATH  = os.path.join(TRAINER_DIR, "face_model.yml")
LABELS_PATH = os.path.join(TRAINER_DIR, "labels.txt")

CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"


def train_model() -> dict:
    """
    Train LBPH recognizer on all images in dataset/.
    Returns {"success": bool, "message": str, "students": int, "images": int}
    """
    os.makedirs(TRAINER_DIR, exist_ok=True)

    if not os.path.isdir(DATASET_DIR):
        return {"success": False, "message": "❌ Dataset folder not found. Register students first."}

    student_dirs = [
        d for d in os.listdir(DATASET_DIR)
        if os.path.isdir(os.path.join(DATASET_DIR, d))
    ]
    if not student_dirs:
        return {"success": False, "message": "❌ No student data found. Capture images first."}

    detector    = cv2.CascadeClassifier(CASCADE_PATH)
    face_samples = []
    face_ids     = []
    label_map    = {}   # numeric_id → student_id string
    current_id   = 0

    for student_id in student_dirs:
        label_map[current_id] = student_id
        student_dir = os.path.join(DATASET_DIR, student_id)

        for img_name in os.listdir(student_dir):
            img_path = os.path.join(student_dir, img_name)
            try:
                pil_img  = cv2.imread(img_path)
                if pil_img is None:
                    continue
                gray     = cv2.cvtColor(pil_img, cv2.COLOR_BGR2GRAY)
                faces    = detector.detectMultiScale(gray, 1.2, 5, minSize=(60, 60))
                if len(faces) == 0:
                    # Use the whole resized image as a face sample
                    gray_resized = cv2.resize(gray, (160, 160))
                    face_samples.append(gray_resized)
                    face_ids.append(current_id)
                else:
                    for (x, y, w, h) in faces:
                        face_roi = gray[y:y + h, x:x + w]
                        face_roi = cv2.resize(face_roi, (160, 160))
                        face_samples.append(face_roi)
                        face_ids.append(current_id)
            except Exception:
                continue
        current_id += 1

    if not face_samples:
        return {"success": False, "message": "❌ Could not extract any face data from images."}

    # Train LBPH recognizer
    recognizer = cv2.face.LBPHFaceRecognizer_create(
        radius=1, neighbors=8, grid_x=8, grid_y=8
    )
    recognizer.train(face_samples, np.array(face_ids))
    recognizer.save(MODEL_PATH)

    # Save label map
    with open(LABELS_PATH, "w") as f:
        for num_id, sid in label_map.items():
            f.write(f"{num_id}:{sid}\n")

    return {
        "success":  True,
        "students": len(student_dirs),
        "images":   len(face_samples),
        "message":  (
            f"✅ Training complete! {len(face_samples)} images from "
            f"{len(student_dirs)} student(s) processed."
        )
    }


def load_model_and_labels():
    """
    Load LBPH model and label map.
    Returns (recognizer, label_map) or (None, None) if not trained yet.
    """
    if not os.path.exists(MODEL_PATH) or not os.path.exists(LABELS_PATH):
        return None, None

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(MODEL_PATH)

    label_map = {}
    with open(LABELS_PATH, "r") as f:
        for line in f:
            line = line.strip()
            if ":" in line:
                num_id, sid = line.split(":", 1)
                label_map[int(num_id)] = sid

    return recognizer, label_map


def is_model_trained() -> bool:
    return os.path.exists(MODEL_PATH) and os.path.exists(LABELS_PATH)
