"""FastAPI backend for AI Security System with MJPEG stream."""

import io
import threading
import time
from pathlib import Path

import cv2
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse

from alert_system import AlertSystem
from utils import FaceEncoder, FaceDetector, create_known_faces_directory
from config import WINDOW_TITLE, UNKNOWN_PERSON_COLOR, KNOWN_PERSON_COLOR, DISPLAY_CONFIDENCE

app = FastAPI(title="AI Security System API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared processing state
state = {
    "frame": None,
    "jpeg": None,
    "stats": {
        "frames_processed": 0,
        "total_detections": 0,
        "unknown_detections": 0,
        "known_persons": 0,
    },
    "current_alert": None,
    "last_alert_time": None,
}

face_encoder = FaceEncoder()
face_detector = FaceDetector()
alert_system = AlertSystem()


def _process_frame(frame):
    """Run detection + recognition on one frame and draw overlays."""
    face_locations = face_detector.detect_faces(frame)
    if not face_locations:
        return frame, []

    face_encodings = face_detector.get_face_encodings(frame, face_locations)
    detections = []

    for face_location, face_encoding in zip(face_locations, face_encodings):
        name, distance, is_known = face_encoder.recognize_face(face_encoding)

        color = KNOWN_PERSON_COLOR if is_known else UNKNOWN_PERSON_COLOR
        frame = face_detector.draw_box_and_label(
            frame,
            face_location,
            name,
            distance,
            is_known,
            color,
            show_distance=DISPLAY_CONFIDENCE,
        )

        detections.append({
            "name": name,
            "distance": float(distance),
            "is_known": bool(is_known),
            "location": face_location,
        })

        state["stats"]["total_detections"] += 1
        if not is_known:
            state["stats"]["unknown_detections"] += 1

        if is_known:
            alert_system.log_known_person(name, distance)
        else:
            if alert_system.can_trigger_alert(name):
                state["current_alert"] = alert_system.trigger_alert(name, distance)
                state["last_alert_time"] = time.time()

    return frame, detections


def _camera_worker():
    """Background thread capturing camera frames, running AI, and storing JPEGs."""
    create_known_faces_directory()

    known_ok = face_encoder.load_known_faces()
    if known_ok:
        state["stats"]["known_persons"] = len(set(face_encoder.known_face_names))

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    if not cap.isOpened():
        print("Error: Unable to open camera")
        return

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                continue

            state["stats"]["frames_processed"] += 1
            frame, _ = _process_frame(frame)

            safe_frame = frame.copy()
            _, jpeg = cv2.imencode('.jpg', safe_frame)
            state["jpeg"] = jpeg.tobytes()
            state["frame"] = safe_frame

            # Reset alert if enough time passed
            if state["current_alert"] and state["last_alert_time"]:
                if time.time() - state["last_alert_time"] > 5:
                    state["current_alert"] = None

            time.sleep(0.02)

    finally:
        cap.release()


def mjpeg_generator():
    """Generator for MJPEG stream endpoint"""
    while True:
        if state["jpeg"] is None:
            time.sleep(0.1)
            continue

        frame_bytes = state["jpeg"]
        yield (b"--frame\r\n" b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n")
        time.sleep(0.03)


@app.on_event("startup")
def start_background_camera():
    thread = threading.Thread(target=_camera_worker, daemon=True)
    thread.start()


@app.get("/")
def root():
    return {
        "message": "AI Security System FastAPI backend is running.",
        "endpoints": [
            "/camera/frame",
            "/camera/stream",
            "/stats",
            "/alerts",
            "/known",
        ],
    }


@app.get("/camera/frame")
def camera_frame():
    if state["jpeg"] is None:
        return Response(status_code=503, content=b"No frame yet")
    return Response(content=state["jpeg"], media_type="image/jpeg")


@app.get("/camera/stream")
def camera_stream():
    return StreamingResponse(mjpeg_generator(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/stats")
def stats():
    return JSONResponse(state["stats"])


@app.get("/alerts")
def alerts():
    return JSONResponse(alert_system.get_log_summary())


@app.get("/known")
def known_people():
    return JSONResponse({"known_people": list(set(face_encoder.known_face_names))})
