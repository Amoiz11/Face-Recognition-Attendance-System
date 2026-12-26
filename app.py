"""Face Recognition Attendance System - Flask Backend Application."""

import base64
from datetime import datetime, timedelta
from functools import wraps
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import traceback
from typing import Any, Callable, Dict, List, Optional, Tuple
import warnings
import zipfile

from deepface import DeepFace
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request
import numpy as np
from PIL import Image

from whatsapp_service import WhatsAppService

load_dotenv()
warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(".")
FACES_DIR = BASE_DIR / "static" / "faces"
DATA_DIR = BASE_DIR / "data"
BACKUPS_DIR = BASE_DIR / "backups"

STUDENTS_FILE = "students.json"
ATTENDANCE_FILE = "attendance.json"
ATTENDANCE_BACKUP_FILE = "attendance.json.backup"
PASSWORD_FILE = "admin_password.json"
LOG_FILE = "attendance_system.log"

DEFAULT_ADMIN_PASSWORD = "12345"
ROLL_NUMBER_PATTERN = re.compile(r"^\d{4}[A-Z]-[A-Z]{3}-\d{3}$")
PHONE_NUMBER_PATTERN = re.compile(r"^0?3[0-9]{2}[0-9]{7}$")

DEEPFACE_MODEL = "Facenet"
DEEPFACE_DETECTOR = "opencv"
FACE_MATCH_THRESHOLD = 0.40
DUPLICATE_CONFIDENCE_THRESHOLD = 75
RECOGNITION_CONFIDENCE_THRESHOLD = 60

# ---------------------------------------------------------------------------
# Logging & App Initialization
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or secrets.token_hex(32)

for directory in (FACES_DIR, DATA_DIR, BACKUPS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

whatsapp_service = WhatsAppService()


# ---------------------------------------------------------------------------
# File & Data Storage Helpers
# ---------------------------------------------------------------------------


def load_json_file(file_path: str, default: Any = None) -> Any:
    """Load JSON data from a file, returning default if the file is missing."""
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return [] if default is None else default


def save_json_file(file_path: str, data: Any, atomic: bool = False) -> None:
    """Write JSON data to a file, optionally using an atomic temp-file swap."""
    if atomic:
        temp_path = f"{file_path}.tmp"
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        os.replace(temp_path, file_path)
    else:
        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)


def load_students() -> List[Dict[str, Any]]:
    """Return the list of all registered students."""
    return load_json_file(STUDENTS_FILE, default=[])


def save_students(students: List[Dict[str, Any]], atomic: bool = False) -> None:
    """Persist the list of registered students."""
    save_json_file(STUDENTS_FILE, students, atomic=atomic)


def load_attendance() -> List[Dict[str, Any]]:
    """Return the list of all attendance records."""
    return load_json_file(ATTENDANCE_FILE, default=[])


def save_attendance(attendance: List[Dict[str, Any]], atomic: bool = False) -> None:
    """Persist the list of attendance records."""
    save_json_file(ATTENDANCE_FILE, attendance, atomic=atomic)


def get_student_photo_path(roll: str) -> str:
    """Return the file path for a student's saved face photo."""
    return str(FACES_DIR / f"{roll}.jpg")


def get_student_embedding_path(roll: str) -> str:
    """Return the file path for a student's saved face embedding."""
    return str(FACES_DIR / f"{roll}_embedding.npy")


def remove_file_if_exists(file_path: str, description: Optional[str] = None) -> None:
    """Delete a file if it exists and optionally log the deletion."""
    if os.path.exists(file_path):
        os.remove(file_path)
        if description:
            logger.info("Deleted %s", description)


# ---------------------------------------------------------------------------
# Admin Password Helpers
# ---------------------------------------------------------------------------


def get_admin_password() -> str:
    """Retrieve the current admin password, creating a default file if absent."""
    try:
        if os.path.exists(PASSWORD_FILE):
            with open(PASSWORD_FILE, "r", encoding="utf-8") as file:
                data = json.load(file)
                return data.get("password", DEFAULT_ADMIN_PASSWORD)
        with open(PASSWORD_FILE, "w", encoding="utf-8") as file:
            json.dump({"password": DEFAULT_ADMIN_PASSWORD}, file)
        return DEFAULT_ADMIN_PASSWORD
    except Exception as exc:
        logger.error("Error reading password: %s", exc)
        return DEFAULT_ADMIN_PASSWORD


def set_admin_password(new_password: str) -> bool:
    """Persist a new admin password."""
    try:
        with open(PASSWORD_FILE, "w", encoding="utf-8") as file:
            json.dump({"password": new_password}, file)
        return True
    except Exception as exc:
        logger.error("Error saving password: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Decorators & Validation Helpers
# ---------------------------------------------------------------------------


def handle_errors(func: Callable) -> Callable:
    """Decorator that logs unhandled exceptions and returns a standard 500 JSON error."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            logger.error("Error in %s: %s", func.__name__, exc)
            logger.error(traceback.format_exc())
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "System error. Please contact administrator.",
                    }
                ),
                500,
            )

    return wrapper


def validate_roll_format(roll: str) -> bool:
    """Validate university roll number format (e.g., 2025F-BSE-083)."""
    return ROLL_NUMBER_PATTERN.match(roll) is not None


def validate_phone_number(phone: str) -> bool:
    """Validate Pakistani mobile phone number format."""
    return PHONE_NUMBER_PATTERN.match(phone) is not None


# ---------------------------------------------------------------------------
# Image & Face Recognition Helpers
# ---------------------------------------------------------------------------


def decode_base64_image(image_data_url: str) -> bytes:
    """Decode a base64 data URL into raw image bytes."""
    encoded = image_data_url.split(",", 1)[1]
    return base64.b64decode(encoded)


def fix_mirror_effect(image_data: str) -> str:
    """Flip a base64-encoded camera image horizontally to correct mirror effect."""
    try:
        image_bytes = decode_base64_image(image_data)
        image = Image.open(BytesIO(image_bytes))
        fixed_image = image.transpose(Image.FLIP_LEFT_RIGHT)

        buffer = BytesIO()
        fixed_image.save(buffer, format="JPEG", quality=90)
        fixed_encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/jpeg;base64,{fixed_encoded}"
    except Exception as exc:
        logger.error("Mirror fix error: %s", exc)
        return image_data


def get_face_embedding(image_path: str) -> Optional[List[float]]:
    """Compute a DeepFace embedding vector for the face in an image."""
    try:
        embedding = DeepFace.represent(
            img_path=image_path,
            model_name=DEEPFACE_MODEL,
            enforce_detection=True,
            detector_backend=DEEPFACE_DETECTOR,
        )
        return embedding[0]["embedding"] if embedding else None
    except Exception as exc:
        logger.error("Embedding error: %s", exc)
        return None


def save_face_embedding(roll: str, image_path: str) -> bool:
    """Compute and save a student's face embedding as a NumPy file."""
    try:
        embedding = get_face_embedding(image_path)
        if embedding:
            np.save(get_student_embedding_path(roll), np.array(embedding))
            return True
        return False
    except Exception as exc:
        logger.error("Save embedding error: %s", exc)
        return False


def load_face_embedding(roll: str) -> Optional[np.ndarray]:
    """Load a student's saved face embedding from disk if available."""
    try:
        embedding_path = get_student_embedding_path(roll)
        if os.path.exists(embedding_path):
            return np.load(embedding_path)
        return None
    except Exception as exc:
        logger.error("Load embedding error: %s", exc)
        return None


def get_or_create_student_embedding(roll: str) -> Optional[np.ndarray]:
    """Load a student's embedding, or generate and cache it from their photo."""
    embedding = load_face_embedding(roll)
    if embedding is not None:
        return embedding

    photo_path = get_student_photo_path(roll)
    if os.path.exists(photo_path):
        computed = get_face_embedding(photo_path)
        if computed is not None:
            array = np.array(computed)
            np.save(get_student_embedding_path(roll), array)
            return array
    return None


def compare_faces(
    embedding1: np.ndarray,
    embedding2: np.ndarray,
    threshold: float = FACE_MATCH_THRESHOLD,
) -> Tuple[bool, float]:
    """Compare two face embeddings using cosine distance.

    Returns:
        A tuple of (is_match, confidence_percentage).
    """
    try:
        similarity = np.dot(embedding1, embedding2) / (
            np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        )
        distance = 1 - similarity
        confidence = (1 - distance) * 100
        return distance < threshold, confidence
    except Exception as exc:
        logger.error("Compare error: %s", exc)
        return False, 0.0


def check_duplicate_face(
    image_data: str,
    current_roll: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Return the matching student if this face is already registered under another roll."""
    temp_path = "temp_capture.jpg"
    try:
        students = load_students()
        if not students:
            return None

        if current_roll:
            students = [s for s in students if s["roll"] != current_roll]
            if not students:
                return None

        with open(temp_path, "wb") as file:
            file.write(decode_base64_image(image_data))

        captured_embedding = get_face_embedding(temp_path)
        remove_file_if_exists(temp_path)

        if captured_embedding is None:
            return None

        for student in students:
            roll = student["roll"]
            registered_embedding = get_or_create_student_embedding(roll)
            if registered_embedding is not None:
                is_match, confidence = compare_faces(
                    captured_embedding, registered_embedding
                )
                if is_match and confidence > DUPLICATE_CONFIDENCE_THRESHOLD:
                    logger.info(
                        "Duplicate face found: %s (%s) with %.1f%% confidence",
                        student["name"],
                        roll,
                        confidence,
                    )
                    return student
        return None
    except Exception as exc:
        logger.error("Duplicate face check error: %s", exc)
        return None
    finally:
        remove_file_if_exists(temp_path)


def verify_with_deepface_direct(
    temp_path: str,
    students: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Fallback face recognition using DeepFace.verify against saved photos."""
    try:
        best_match: Optional[Dict[str, Any]] = None
        best_distance = float("inf")

        for student in students:
            registered_path = get_student_photo_path(student["roll"])
            if not os.path.exists(registered_path):
                continue

            try:
                result = DeepFace.verify(
                    img1_path=temp_path,
                    img2_path=registered_path,
                    model_name=DEEPFACE_MODEL,
                    detector_backend=DEEPFACE_DETECTOR,
                    enforce_detection=False,
                )
                if result["verified"] and result["distance"] < best_distance:
                    best_distance = result["distance"]
                    best_match = student
            except Exception:
                continue

        if best_match:
            confidence = (1 - best_distance) * 100
            return {
                "recognized": True,
                "roll": best_match["roll"],
                "name": best_match["name"],
                "confidence": confidence,
            }

        return {
            "recognized": False,
            "message": "Face not recognized. Please register first.",
        }
    except Exception as exc:
        logger.error("Direct verify error: %s", exc)
        return {"recognized": False, "message": "Face not recognized"}


def recognize_face_deepface(captured_photo_base64: str) -> Dict[str, Any]:
    """Recognize a student face from a base64 image using cached DeepFace embeddings."""
    temp_path = "temp_recognition.jpg"
    try:
        students = load_students()
        if not students:
            logger.warning("No students registered")
            return {"recognized": False, "message": "No students registered"}

        with open(temp_path, "wb") as file:
            file.write(decode_base64_image(captured_photo_base64))

        try:
            captured_embedding = get_face_embedding(temp_path)
            if captured_embedding is None:
                return {
                    "recognized": False,
                    "message": "No face detected. Please ensure your face is clearly visible.",
                }

            best_match: Optional[Dict[str, Any]] = None
            best_confidence = 0.0

            for student in students:
                registered_embedding = get_or_create_student_embedding(student["roll"])
                if registered_embedding is not None:
                    is_match, confidence = compare_faces(
                        captured_embedding, registered_embedding
                    )
                    if is_match and confidence > best_confidence:
                        best_confidence = confidence
                        best_match = student

            if best_match and best_confidence >= RECOGNITION_CONFIDENCE_THRESHOLD:
                return {
                    "recognized": True,
                    "roll": best_match["roll"],
                    "name": best_match["name"],
                    "confidence": best_confidence,
                }

            return verify_with_deepface_direct(temp_path, students)
        finally:
            remove_file_if_exists(temp_path)
    except Exception as exc:
        logger.error("Face recognition error: %s", exc)
        logger.error(traceback.format_exc())
        return {"recognized": False, "message": "Recognition system error"}


# ---------------------------------------------------------------------------
# Attendance & Report Helpers
# ---------------------------------------------------------------------------


def check_attendance_12_hours(roll: str) -> Dict[str, Any]:
    """Check whether attendance was already marked for a student within the last 12 hours."""
    attendance = load_attendance()
    now = datetime.now()
    twelve_hours_ago = now - timedelta(hours=12)

    for record in attendance:
        if record["roll"] != roll:
            continue
        try:
            record_datetime = datetime.fromisoformat(record.get("timestamp", ""))
            if record_datetime > twelve_hours_ago:
                remaining = record_datetime + timedelta(hours=12) - now
                return {
                    "marked": True,
                    "time": record.get("time", "Unknown"),
                    "remaining_hours": int(remaining.total_seconds() / 3600),
                    "remaining_minutes": int((remaining.total_seconds() % 3600) / 60),
                }
        except ValueError:
            if record.get("date", "") == now.strftime("%d %b %Y"):
                return {
                    "marked": True,
                    "time": record.get("time", "Unknown"),
                    "remaining_hours": 0,
                }

    return {"marked": False}


def mark_attendance_safe(roll: str, name: str) -> Dict[str, Any]:
    """Safely append an attendance record using backup copy and atomic file replacement."""
    try:
        attendance = load_attendance()
        now = datetime.now()
        date_str = now.strftime("%d %b %Y")
        time_str = now.strftime("%I:%M:%S %p")

        attendance.append(
            {
                "roll": roll,
                "name": name,
                "date": date_str,
                "time": time_str,
                "timestamp": now.isoformat(),
            }
        )

        try:
            shutil.copy(ATTENDANCE_FILE, ATTENDANCE_BACKUP_FILE)
        except OSError:
            pass  # Backup creation is best-effort

        save_attendance(attendance, atomic=True)
        return {"success": True, "date": date_str, "time": time_str}
    except Exception as exc:
        logger.error("Attendance marking error: %s", exc)
        return {"success": False, "message": "Failed to mark attendance"}


def _calculate_percentage(present_count: int, total_students: int) -> float:
    """Compute rounded attendance percentage safely."""
    return round((present_count / total_students * 100), 1) if total_students > 0 else 0


def build_daily_report_data(date: str) -> Dict[str, Any]:
    """Build daily attendance report payload for a given YYYY-MM-DD date string."""
    attendance = load_attendance()
    total_students = len(load_students())
    present_count = sum(1 for record in attendance if record["date"] == date)
    return {
        "status": "success",
        "date": date,
        "total_students": total_students,
        "present_count": present_count,
        "percentage": _calculate_percentage(present_count, total_students),
    }


def build_weekly_report_data() -> Dict[str, Any]:
    """Build attendance report payload covering the last 7 days."""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    attendance = load_attendance()
    total_students = len(load_students())

    daily_percentages = []
    for offset in range(7):
        date_str = (start_date + timedelta(days=offset)).strftime("%Y-%m-%d")
        present_count = sum(1 for record in attendance if record["date"] == date_str)
        daily_percentages.append(_calculate_percentage(present_count, total_students))

    weekly_average = (
        round(sum(daily_percentages) / len(daily_percentages), 1)
        if daily_percentages
        else 0
    )
    return {
        "status": "success",
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "daily_percentages": daily_percentages,
        "average": weekly_average,
    }


def build_monthly_report_data() -> Dict[str, Any]:
    """Build attendance report payload covering the current calendar month."""
    now = datetime.now()
    first_day = now.replace(day=1)
    if first_day.month < 12:
        last_day = first_day.replace(month=first_day.month + 1) - timedelta(days=1)
    else:
        last_day = first_day.replace(year=first_day.year + 1, month=1) - timedelta(
            days=1
        )

    attendance = load_attendance()
    total_students = len(load_students())

    daily_percentages = []
    current_date = first_day
    while current_date <= last_day:
        date_str = current_date.strftime("%Y-%m-%d")
        present_count = sum(1 for record in attendance if record["date"] == date_str)
        daily_percentages.append(_calculate_percentage(present_count, total_students))
        current_date += timedelta(days=1)

    monthly_average = (
        round(sum(daily_percentages) / len(daily_percentages), 1)
        if daily_percentages
        else 0
    )
    return {
        "status": "success",
        "month": now.strftime("%B %Y"),
        "total_days": len(daily_percentages),
        "daily_percentages": daily_percentages,
        "average": monthly_average,
    }


def _csv_response(content: str, filename: str) -> Response:
    """Create a downloadable CSV Flask response."""
    return app.response_class(
        content,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------


@app.route("/")
def home() -> str:
    """Render the home page."""
    return render_template("index.html")


@app.route("/register")
def register() -> str:
    """Render the student registration page."""
    return render_template("register.html")


@app.route("/mark_attendance")
def mark_attendance() -> str:
    """Render the attendance marking page."""
    return render_template("mark_attendance.html")


@app.route("/students")
def students() -> str:
    """Render the registered students directory page."""
    return render_template("view_registered.html", students=load_students())


@app.route("/admin")
def admin() -> str:
    """Render the admin control panel page."""
    return render_template("admin_panel.html")


# ---------------------------------------------------------------------------
# Authentication API Routes
# ---------------------------------------------------------------------------


@app.route("/api/change_password", methods=["POST"])
@handle_errors
def api_change_password():
    """Change the admin password after verifying the current one."""
    try:
        data = request.get_json()
        current_password = data.get("current_password", "")
        new_password = data.get("new_password", "")

        if not current_password or not new_password:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Current and new password required",
                    }
                ),
                400,
            )

        if current_password != get_admin_password():
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Current password is incorrect",
                    }
                ),
                401,
            )

        if set_admin_password(new_password):
            logger.info("Admin password changed successfully")
            return jsonify(
                {
                    "status": "success",
                    "message": "Password changed successfully!",
                }
            )
        return (
            jsonify(
                {
                    "status": "error",
                    "message": "Failed to save new password",
                }
            ),
            500,
        )
    except Exception as exc:
        logger.error("Change password error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to change password"}),
            500,
        )


@app.route("/api/verify_password", methods=["POST"])
@handle_errors
def api_verify_password():
    """Verify the supplied admin password."""
    try:
        data = request.get_json()
        password = data.get("password", "")

        if password == get_admin_password():
            return jsonify({"status": "success", "message": "Password verified"})
        return (
            jsonify({"status": "error", "message": "Incorrect password"}),
            401,
        )
    except Exception as exc:
        logger.error("Verify password error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Verification failed"}),
            500,
        )


# ---------------------------------------------------------------------------
# Student Management API Routes
# ---------------------------------------------------------------------------


@app.route("/api/get_student/<roll>")
@handle_errors
def api_get_student(roll: str):
    """Return a student's details by roll number."""
    try:
        normalized_roll = roll.upper()
        if not os.path.exists(STUDENTS_FILE):
            return (
                jsonify({"status": "error", "message": "No students found"}),
                404,
            )

        student = next(
            (s for s in load_students() if s["roll"] == normalized_roll),
            None,
        )
        if student:
            return jsonify({"status": "success", "student": student})
        return (
            jsonify({"status": "not_found", "message": "Student not found"}),
            404,
        )
    except Exception as exc:
        logger.error("Get student error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to get student"}),
            500,
        )


@app.route("/get_student", methods=["POST"])
def get_student():
    """Legacy POST endpoint to look up a student by roll number."""
    data = request.get_json()
    roll = data.get("roll", "").upper()

    if not os.path.exists(STUDENTS_FILE):
        return jsonify({"status": "not_found"})

    student = next((s for s in load_students() if s["roll"] == roll), None)
    if student:
        return jsonify(
            {
                "status": "found",
                "name": student["name"],
                "roll": student["roll"],
                "section": student["section"],
            }
        )
    return jsonify({"status": "not_found"})


@app.route("/api/update_student", methods=["POST"])
@handle_errors
def api_update_student():
    """Update an existing student's profile, optional photo, and roll number."""
    try:
        data = request.get_json()
        original_roll = data.get("original_roll", "").upper()
        name = data.get("name", "").strip()
        roll = data.get("roll", "").strip().upper()
        section = data.get("section", "").strip()
        semester = data.get("semester", "").strip()
        parent_phone = data.get("parent_phone", "").strip()
        photo = data.get("photo")

        if not original_roll or not name or not roll or not section or not semester:
            return (
                jsonify({"status": "error", "message": "All fields are required"}),
                400,
            )

        if parent_phone and not validate_phone_number(parent_phone):
            return (
                jsonify(
                    {"status": "error", "message": "Invalid parent phone number"}
                ),
                400,
            )

        students_list = load_students()
        student_index = next(
            (i for i, s in enumerate(students_list) if s["roll"] == original_roll),
            None,
        )
        if student_index is None:
            return (
                jsonify({"status": "not_found", "message": "Student not found"}),
                404,
            )

        if roll != original_roll and any(s["roll"] == roll for s in students_list):
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": f"Roll number {roll} already exists",
                    }
                ),
                409,
            )

        student = students_list[student_index]
        student["name"] = name
        student["roll"] = roll
        student["section"] = section
        student["semester"] = semester
        if parent_phone:
            student["parent_phone"] = parent_phone

        old_photo_path = get_student_photo_path(original_roll)
        old_embedding_path = get_student_embedding_path(original_roll)
        new_photo_path = get_student_photo_path(roll)
        new_embedding_path = get_student_embedding_path(roll)

        if photo:
            try:
                fixed_photo = fix_mirror_effect(photo)
                image = Image.open(BytesIO(decode_base64_image(fixed_photo)))
                if image.mode != "RGB":
                    image = image.convert("RGB")

                if roll != original_roll:
                    remove_file_if_exists(old_photo_path)
                    remove_file_if_exists(old_embedding_path)

                image.save(new_photo_path, "JPEG", quality=90)
                save_face_embedding(roll, new_photo_path)
            except Exception as exc:
                logger.error("Photo update error: %s", exc)
        elif roll != original_roll:
            if os.path.exists(old_photo_path):
                os.rename(old_photo_path, new_photo_path)
            if os.path.exists(old_embedding_path):
                os.rename(old_embedding_path, new_embedding_path)

        save_students(students_list)

        if roll != original_roll and os.path.exists(ATTENDANCE_FILE):
            attendance = load_attendance()
            for record in attendance:
                if record["roll"] == original_roll:
                    record["roll"] = roll
            save_attendance(attendance)

        logger.info("Student updated: %s (%s)", name, roll)
        return jsonify(
            {"status": "success", "message": "Student updated successfully!"}
        )
    except Exception as exc:
        logger.error("Update student error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to update student"}),
            500,
        )


@app.route("/api/delete_student", methods=["POST"])
@handle_errors
def api_delete_student():
    """Delete a student, their face files, and their attendance records."""
    try:
        data = request.get_json()
        roll = data.get("roll", "").upper()

        if not roll:
            return (
                jsonify({"status": "error", "message": "Roll number required"}),
                400,
            )

        students_list = load_students()
        updated_students = []
        student_found = False

        for student in students_list:
            if student["roll"] == roll:
                student_found = True
                remove_file_if_exists(
                    get_student_photo_path(roll), f"photo for student: {roll}"
                )
                remove_file_if_exists(
                    get_student_embedding_path(roll), f"embedding for student: {roll}"
                )
            else:
                updated_students.append(student)

        if not student_found:
            return (
                jsonify({"status": "not_found", "message": "Student not found"}),
                404,
            )

        updated_attendance = [r for r in load_attendance() if r["roll"] != roll]
        save_students(updated_students)
        save_attendance(updated_attendance)

        logger.info("Student deleted successfully: %s", roll)
        return jsonify(
            {
                "status": "success",
                "message": f"Student {roll} deleted successfully!",
            }
        )
    except Exception as exc:
        logger.error("Delete student error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to delete student"}),
            500,
        )


@app.route("/save_student", methods=["POST"])
@handle_errors
def save_student():
    """Register a new student with photo validation, duplicate face check, and embedding."""
    logger.info("Starting student registration")
    data = request.get_json()

    required_fields = ["name", "roll", "section", "semester", "parent_phone", "photo"]
    for field in required_fields:
        if not data.get(field):
            logger.warning("Missing required field: %s", field)
            return (
                jsonify({"status": "error", "message": f"Missing {field}"}),
                400,
            )

    name = data["name"].strip()
    roll = data["roll"].strip().upper()
    section = data["section"].strip()
    semester = data["semester"].strip()
    parent_phone = data["parent_phone"].strip()
    photo = data["photo"]

    if not validate_roll_format(roll):
        logger.warning("Invalid roll format: %s", roll)
        return (
            jsonify({"status": "error", "message": "Invalid roll number format"}),
            400,
        )

    if not validate_phone_number(parent_phone):
        logger.warning("Invalid parent phone: %s", parent_phone)
        return (
            jsonify(
                {
                    "status": "error",
                    "message": "Invalid parent phone number. Use format: 03001234567",
                }
            ),
            400,
        )

    logger.info("Registering student: %s (%s)", name, roll)

    students_list = load_students()
    for student in students_list:
        if student["roll"] == roll:
            if student["name"] != name:
                logger.warning(
                    "Roll number %s already assigned to %s", roll, student["name"]
                )
                return (
                    jsonify(
                        {
                            "status": "error",
                            "message": f"Roll number {roll} already registered to {student['name']}",
                        }
                    ),
                    409,
                )
            logger.warning("Student already registered: %s (%s)", name, roll)
            return (
                jsonify({"status": "error", "message": "Student already registered"}),
                409,
            )

    duplicate_face = check_duplicate_face(photo, roll)
    if duplicate_face:
        logger.warning(
            "Duplicate face detected! Already registered as %s (%s)",
            duplicate_face["name"],
            duplicate_face["roll"],
        )
        return (
            jsonify(
                {
                    "status": "error",
                    "message": (
                        f"Face already registered as "
                        f"{duplicate_face['name']} ({duplicate_face['roll']})"
                    ),
                }
            ),
            409,
        )

    try:
        fixed_photo = fix_mirror_effect(photo)
        image = Image.open(BytesIO(decode_base64_image(fixed_photo)))
        if image.size[0] < 100 or image.size[1] < 100:
            logger.warning("Photo too small")
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Photo too small. Minimum 100x100 pixels",
                    }
                ),
                400,
            )

        if image.mode != "RGB":
            image = image.convert("RGB")

        photo_path = get_student_photo_path(roll)
        image.save(photo_path, "JPEG", quality=90)

        logger.info("Generating face embedding for %s...", roll)
        if not save_face_embedding(roll, photo_path):
            remove_file_if_exists(photo_path)
            logger.warning("Face not detectable in photo")
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Face not clearly visible. Please retake photo with better lighting.",
                    }
                ),
                400,
            )
    except Exception as exc:
        logger.error("Photo processing error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Invalid photo format"}),
            400,
        )

    now = datetime.now()
    students_list.append(
        {
            "name": name,
            "roll": roll,
            "section": section,
            "semester": semester,
            "parent_phone": parent_phone,
            "date": now.strftime("%d %b %Y"),
            "timestamp": now.isoformat(),
        }
    )
    save_students(students_list, atomic=True)

    logger.info("Student registered successfully: %s (%s)", name, roll)
    return jsonify(
        {"status": "success", "message": "Student registered successfully!"}
    )


# ---------------------------------------------------------------------------
# Attendance Recognition API Route
# ---------------------------------------------------------------------------


@app.route("/recognize_and_mark", methods=["POST"])
@handle_errors
def recognize_and_mark():
    """Recognize a student's face from a camera photo and mark their attendance."""
    logger.info("Starting face recognition and attendance marking")
    data = request.get_json()
    if not data or "photo" not in data:
        logger.warning("Missing photo data")
        return (
            jsonify({"status": "error", "message": "No photo provided"}),
            400,
        )

    fixed_photo = fix_mirror_effect(data["photo"])
    recognition_result = recognize_face_deepface(fixed_photo)

    if not recognition_result["recognized"]:
        logger.info(
            "Face not recognized: %s",
            recognition_result.get("message", "Unknown"),
        )
        return (
            jsonify(
                {
                    "status": "not_recognized",
                    "message": recognition_result.get(
                        "message", "Face not recognized"
                    ),
                }
            ),
            404,
        )

    student_roll = recognition_result["roll"]
    student_name = recognition_result["name"]
    confidence = recognition_result["confidence"]
    logger.info(
        "Face recognized: %s (%s) with %.1f%% confidence",
        student_name,
        student_roll,
        confidence,
    )

    attendance_check = check_attendance_12_hours(student_roll)
    if attendance_check["marked"]:
        logger.info(
            "Attendance already marked within last 12 hours for: %s", student_roll
        )
        return (
            jsonify(
                {
                    "status": "already",
                    "message": (
                        f"Your attendance was already marked at {attendance_check['time']}. "
                        "You can mark again after 12 hours."
                    ),
                    "name": student_name,
                    "roll": student_roll,
                    "time": attendance_check["time"],
                    "remaining_hours": attendance_check["remaining_hours"],
                }
            ),
            200,
        )

    result = mark_attendance_safe(student_roll, student_name)
    if not result["success"]:
        logger.error("Failed to mark attendance: %s", result["message"])
        return jsonify({"status": "error", "message": result["message"]}), 500

    try:
        student = next(
            (s for s in load_students() if s["roll"] == student_roll),
            None,
        )
        if student and "parent_phone" in student:
            success, msg_id = whatsapp_service.send_attendance_message(
                student["parent_phone"],
                student_name,
                student_roll,
            )
            if success:
                logger.info("WhatsApp message sent to parent of %s", student_name)
            else:
                logger.warning("Failed to send WhatsApp: %s", msg_id)
    except Exception as exc:
        logger.error("WhatsApp sending error: %s", exc)

    logger.info("Attendance marked successfully: %s (%s)", student_name, student_roll)
    return (
        jsonify(
            {
                "status": "success",
                "name": student_name,
                "roll": student_roll,
                "date": result["date"],
                "time": result["time"],
                "confidence": f"{confidence:.1f}%",
                "whatsapp_sent": True,
            }
        ),
        201,
    )


# ---------------------------------------------------------------------------
# System Status, Reports & Export API Routes
# ---------------------------------------------------------------------------


@app.route("/api/system_status")
def api_system_status():
    """Return real-time system status metrics for the admin panel."""
    try:
        student_count = len(load_students())
        today = datetime.now().strftime("%Y-%m-%d")
        today_count = sum(
            1 for record in load_attendance() if record["date"] == today
        )
        return jsonify(
            {
                "status": "operational",
                "registered_students": student_count,
                "today_attendance": today_count,
                "today_percentage": _calculate_percentage(today_count, student_count),
                "system_time": datetime.now().isoformat(),
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/system_status")
def system_status():
    """Return simplified system status metrics for debugging."""
    try:
        student_count = len(load_students())
        today = datetime.now().strftime("%Y-%m-%d")
        today_count = sum(
            1 for record in load_attendance() if record["date"] == today
        )
        return jsonify(
            {
                "status": "operational",
                "registered_students": student_count,
                "today_attendance": today_count,
                "system_time": datetime.now().isoformat(),
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/daily_report")
def api_daily_report():
    """Return the daily attendance report for the requested date."""
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        return jsonify(build_daily_report_data(date))
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/weekly_report")
def api_weekly_report():
    """Return the attendance report for the last 7 days."""
    try:
        return jsonify(build_weekly_report_data())
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/monthly_report")
def api_monthly_report():
    """Return the attendance report for the current month."""
    try:
        return jsonify(build_monthly_report_data())
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/student_report")
def api_student_report():
    """Return an individual student's attendance history."""
    try:
        roll = request.args.get("roll", "").upper()
        if not roll:
            return (
                jsonify({"status": "error", "message": "Roll number required"}),
                400,
            )

        if not os.path.exists(STUDENTS_FILE):
            return (
                jsonify({"status": "error", "message": "No students registered"}),
                404,
            )

        student = next((s for s in load_students() if s["roll"] == roll), None)
        if not student:
            return (
                jsonify({"status": "not_found", "message": "Student not found"}),
                404,
            )

        student_attendance = [
            {
                "date": record["date"],
                "time": record["time"],
                "status": "Present",
            }
            for record in load_attendance()
            if record["roll"] == roll
        ]
        student_attendance.sort(
            key=lambda x: datetime.strptime(x["date"], "%d %b %Y"),
            reverse=True,
        )

        return jsonify(
            {
                "status": "success",
                "student": {
                    "name": student["name"],
                    "roll": student["roll"],
                    "section": student["section"],
                },
                "history": student_attendance,
                "total_records": len(student_attendance),
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/section_report")
def api_section_report():
    """Return today's attendance summary for a specific section."""
    try:
        section = request.args.get("section", "")
        if not section:
            return (
                jsonify({"status": "error", "message": "Section required"}),
                400,
            )

        section_students = [s for s in load_students() if s["section"] == section]
        total_students = len(section_students)
        section_rolls = {s["roll"] for s in section_students}

        today = datetime.now().strftime("%d %b %Y")
        present_today = sum(
            1
            for record in load_attendance()
            if record["date"] == today and record["roll"] in section_rolls
        )
        absent_today = total_students - present_today

        return jsonify(
            {
                "status": "success",
                "section": section,
                "total_students": total_students,
                "present_today": present_today,
                "absent_today": absent_today,
                "percentage": _calculate_percentage(present_today, total_students),
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/export_daily")
def api_export_daily():
    """Export the daily attendance report as a CSV download."""
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        data = build_daily_report_data(date)

        csv_lines = [
            f"Daily Attendance Report - {data['date']}",
            f"Total Students: {data['total_students']}",
            f"Present Count: {data['present_count']}",
            f"Attendance Percentage: {data['percentage']}%",
            "",
            "Roll Number,Name,Section,Time",
        ]

        if os.path.exists(ATTENDANCE_FILE):
            formatted_date = datetime.strptime(date, "%Y-%m-%d").strftime("%d %b %Y")
            for record in load_attendance():
                if record["date"] == formatted_date:
                    csv_lines.append(
                        f"{record['roll']},{record['name']},"
                        f"{record.get('section', 'N/A')},{record['time']}"
                    )

        return _csv_response("\n".join(csv_lines) + "\n", f"daily_report_{date}.csv")
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/export_weekly")
def api_export_weekly():
    """Export the weekly attendance report as a CSV download."""
    try:
        data = build_weekly_report_data()
        csv_lines = [
            "Weekly Attendance Report",
            f"Period: {data['start_date']} to {data['end_date']}",
            f"Average Attendance: {data['average']}%",
            "",
            "Date,Attendance Percentage",
        ]

        start_date = datetime.strptime(data["start_date"], "%Y-%m-%d")
        for offset, percentage in enumerate(data["daily_percentages"]):
            current_date = start_date + timedelta(days=offset)
            csv_lines.append(f"{current_date.strftime('%d %b %Y')},{percentage}%")

        filename = f"weekly_report_{datetime.now().strftime('%Y%m%d')}.csv"
        return _csv_response("\n".join(csv_lines) + "\n", filename)
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/export_monthly")
def api_export_monthly():
    """Export the monthly attendance report as a CSV download."""
    try:
        data = build_monthly_report_data()
        csv_lines = [
            f"Monthly Attendance Report - {data['month']}",
            f"Average Attendance: {data['average']}%",
            f"Total Days: {data['total_days']}",
            "",
            "Date,Attendance Percentage",
        ]

        current_date = datetime.now().replace(day=1)
        for percentage in data["daily_percentages"]:
            csv_lines.append(f"{current_date.strftime('%d %b %Y')},{percentage}%")
            current_date += timedelta(days=1)

        filename = f"monthly_report_{datetime.now().strftime('%Y%m')}.csv"
        return _csv_response("\n".join(csv_lines) + "\n", filename)
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


# ---------------------------------------------------------------------------
# Admin Maintenance & Backup API Routes
# ---------------------------------------------------------------------------


@app.route("/api/reset_attendance", methods=["POST"])
@handle_errors
def api_reset_attendance():
    """Delete attendance records for a specific date."""
    try:
        data = request.get_json()
        date = data.get("date", "")
        if not date:
            return jsonify({"status": "error", "message": "Date required"}), 400

        try:
            formatted_date = datetime.strptime(date, "%Y-%m-%d").strftime("%d %b %Y")
        except ValueError:
            formatted_date = date

        attendance = load_attendance()
        updated_attendance = [r for r in attendance if r["date"] != formatted_date]
        removed_count = len(attendance) - len(updated_attendance)
        save_attendance(updated_attendance)

        logger.info(
            "Attendance reset for date: %s, removed %d records", date, removed_count
        )
        return jsonify(
            {
                "status": "success",
                "message": f"Attendance reset for {date}, removed {removed_count} records",
                "removed_count": removed_count,
            }
        )
    except Exception as exc:
        logger.error("Reset attendance error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to reset attendance"}),
            500,
        )


@app.route("/clear_all_data", methods=["POST"])
@handle_errors
def clear_all_data():
    """Clear all student records, attendance records, and saved face files."""
    logger.info("Starting data clear operation")
    try:
        for file_path in (STUDENTS_FILE, ATTENDANCE_FILE):
            remove_file_if_exists(file_path, file_path)

        if FACES_DIR.exists():
            shutil.rmtree(FACES_DIR)
            FACES_DIR.mkdir(parents=True, exist_ok=True)
            logger.info("Cleared faces folder")

        save_students([])
        save_attendance([])

        logger.info("All data cleared successfully!")
        return jsonify(
            {
                "status": "success",
                "message": "All data cleared! Ready for fresh start.",
            }
        )
    except Exception as exc:
        logger.error("Clear data error: %s", exc)
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/create_backup", methods=["POST"])
@handle_errors
def api_create_backup():
    """Create a timestamped ZIP backup of data files and face images."""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"backup_{timestamp}.zip"
        backup_path = BACKUPS_DIR / backup_filename

        with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as backup_zip:
            for file_path in (STUDENTS_FILE, ATTENDANCE_FILE, PASSWORD_FILE):
                if os.path.exists(file_path):
                    backup_zip.write(file_path, file_path)

            if FACES_DIR.exists():
                for root, _, files in os.walk(FACES_DIR):
                    for file_name in files:
                        full_path = os.path.join(root, file_name)
                        arcname = os.path.relpath(full_path, "static")
                        backup_zip.write(full_path, arcname)

        logger.info("Backup created successfully: %s", backup_filename)
        return jsonify(
            {
                "status": "success",
                "message": f"Backup created successfully: {backup_filename}",
                "filename": backup_filename,
            }
        )
    except Exception as exc:
        logger.error("Create backup error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to create backup"}),
            500,
        )


@app.route("/api/restore_backup", methods=["POST"])
@handle_errors
def api_restore_backup():
    """Restore student data, attendance records, and face images from the latest backup."""
    try:
        backup_files = [
            f
            for f in os.listdir(BACKUPS_DIR)
            if f.startswith("backup_") and f.endswith(".zip")
        ]
        if not backup_files:
            return (
                jsonify({"status": "error", "message": "No backup files found"}),
                404,
            )

        latest_backup = sorted(backup_files)[-1]
        backup_path = BACKUPS_DIR / latest_backup

        remove_file_if_exists(STUDENTS_FILE)
        remove_file_if_exists(ATTENDANCE_FILE)
        if FACES_DIR.exists():
            shutil.rmtree(FACES_DIR)

        with zipfile.ZipFile(backup_path, "r") as backup_zip:
            backup_zip.extractall(".")

        logger.info("System restored from backup: %s", latest_backup)
        return jsonify(
            {
                "status": "success",
                "message": f"System restored from backup: {latest_backup}",
            }
        )
    except Exception as exc:
        logger.error("Restore backup error: %s", exc)
        return (
            jsonify({"status": "error", "message": "Failed to restore backup"}),
            500,
        )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("\t\t === ATTENDANCE SYSTEM STARTING ===")
    logger.info("   A PROJECT BY ABDUL MOIZ, And ZOHAIB RASHID")
    app.run(debug=False, threaded=True)
