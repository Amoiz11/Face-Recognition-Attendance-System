# Face Recognition Attendance System

![Python](https://img.shields.io/badge/Python-3.10.11-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0.3-black?logo=flask&logoColor=white)
![DeepFace](https://img.shields.io/badge/DeepFace-Facenet-orange)
![Twilio](https://img.shields.io/badge/Twilio-WhatsApp_API-red?logo=twilio&logoColor=white)
![Achievement](https://img.shields.io/badge/Achievement-3rd_Position-gold?style=flat-square)

An automated web-based **Face Recognition Attendance System** built with **Python**, **Flask**, **DeepFace**, and **Twilio WhatsApp**. The application enables fast student registration, live camera face recognition with duplicate-attendance prevention, parent WhatsApp notifications, reporting/CSV exports, and an admin control panel.

---

## Academic Project & Achievement

> **Achievement — 3rd Position**  
> **Secured 3rd Position in our First Semester Final Project.**

This project was developed as our **First Semester Final Project** at **Sir Syed University of Engineering and Technology (SSUET)**. The backend was developed using Python, integrating face recognition technology with an automated attendance management system.

- **Institution:** Sir Syed University of Engineering and Technology (SSUET)
- **Project Type:** First Semester Final Project
- **Team Members:** Abdul Moiz, And Zohaib Rashid

---

## Key Features

- **Student Registration (`/register`)**
  - Captures student face photos via webcam with automatic mirror-effect correction.
  - Validates university roll number format (e.g., `2025F-BSE-097`) and Pakistani mobile numbers (`03001234567`).
  - Detects and prevents duplicate face registrations across different roll numbers using DeepFace embeddings.
  - Computes and caches each student's face embedding (`_embedding.npy`) for fast recognition.
- **Automated Face Recognition Attendance (`/mark_attendance`)**
  - Recognizes registered students from webcam captures using DeepFace (`Facenet` model with `opencv` detector backend) and cosine-distance matching, with a direct `DeepFace.verify` fallback.
  - Enforces a **12-hour duplicate-attendance check** per student.
  - Performs atomic file writes with a backup copy (`attendance.json.backup`).
  - Automatically sends a **WhatsApp notification** to the student's parent via Twilio upon successful attendance marking.
- **Registered Students Directory (`/students`)**
  - Displays all registered students with their saved photos and details.
- **Admin Control Panel (`/admin`)**
  - Password-protected admin login and password change functionality.
  - Real-time system status metrics (registered students, today's attendance count, percentage).
  - Student profile editing, photo updates, and student deletion (including associated face files and attendance records).
  - **Attendance Reports & CSV Exports:** Daily, weekly, monthly, individual student, and section-wise reports with downloadable CSV exports.
  - **Maintenance & Backups:** Reset attendance by date, clear all data, create timestamped ZIP backups, and restore from the latest backup.

---

## Technologies Used

| Category | Technology |
|---|---|
| **Language** | Python `3.10.11` |
| **Web Framework** | Flask `3.0.3` |
| **Face Recognition** | DeepFace `0.0.96` (`Facenet` model, `opencv` detector) |
| **Computer Vision / Image Processing** | OpenCV (`opencv-python==4.8.1.78`), Pillow `10.4.0`, NumPy `1.24.3` |
| **Messaging** | Twilio Python SDK `8.10.0` (WhatsApp API) |
| **Environment Configuration** | `python-dotenv==1.0.0` |
| **Frontend** | HTML5, Jinja2, CSS3, Vanilla JavaScript, Font Awesome |
| **Data Storage** | Local JSON files (`students.json`, `attendance.json`, `admin_password.json`) & NumPy embeddings |

---

## Project Folder Structure

```text
FACE RECOG. ATTENDANCE SYSTEM/
├── app.py                  # Main Flask application, routes, APIs, and face recognition logic
├── whatsapp_service.py     # Twilio WhatsApp notification service
├── requirements.txt        # Python dependencies
├── .env.example            # Template for required environment variables
├── .gitignore              # Excludes secrets, student data, backups, and caches
├── README.md               # Project documentation
├── templates/              # Jinja2 HTML templates
│   ├── index.html
│   ├── mark_attendance.html
│   ├── register.html
│   ├── view_registered.html
│   └── admin_panel.html
├── static/
│   ├── css/                # Page-specific stylesheets
│   │   ├── index.css
│   │   ├── attendance.css
│   │   ├── register.css
│   │   ├── view_registered.css
│   │   └── admin_panel.css
│   ├── js/                 # Page-specific JavaScript files
│   │   ├── attendance.js
│   │   ├── register.js
│   │   ├── view_registered.js
│   │   └── admin_panel.js
│   └── faces/              # (Ignored by Git) Saved student photos & face embeddings
├── data/                   # Runtime data directory
└── backups/                # (Ignored by Git) Timestamped ZIP backups
```

> **Note:** Local runtime files such as `.env`, `students.json`, `attendance.json`, `attendance.json.backup`, `admin_password.json`, `attendance_system.log`, `static/faces/`, and `backups/` are intentionally excluded from Git via `.gitignore`.

---

## Application Screenshots

> *Placeholders below are reserved for clean demo screenshots without real student photos or personal information.*

| Home Page | Mark Attendance |
| :---: | :---: |
| ![Home Page Screenshot](docs/screenshots/home.png) | ![Mark Attendance Screenshot](docs/screenshots/mark_attendance.png) |

| Register Student | Admin Panel |
| :---: | :---: |
| ![Register Student Screenshot](docs/screenshots/register.png) | ![Admin Panel Screenshot](docs/screenshots/admin_panel.png) |

---

## Prerequisites

- **Python 3.10.11** (recommended and tested version)
- **pip** (bundled with Python)
- A **webcam** for live face capture and recognition
- A **Twilio account** with WhatsApp Sandbox/API enabled (optional if testing without sending WhatsApp messages)

---

## Python 3.10.11 Setup

1. Download and install **Python 3.10.11** from the official [Python Downloads page](https://www.python.org/downloads/release/python-31011/).
2. During installation on Windows, check **"Add Python 3.10 to PATH"**.
3. Verify the installation:

```bash
python --version
```

Expected output:

```text
Python 3.10.11
```

---

## Installation Instructions

1. Clone the repository:

```bash
git clone <your-repository-url>
cd "FACE RECOG. ATTENDANCE SYSTEM"
```

2. (Recommended) Create and activate a virtual environment:

```bash
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# macOS / Linux
python3.10 -m venv .venv
source .venv/bin/activate
```

---

## Requirements Installation

Install all required dependencies from `requirements.txt`:

```bash
pip install -r requirements.txt
```

Installed packages include:

- `Flask==3.0.3`
- `deepface==0.0.96`
- `numpy==1.24.3`
- `Pillow==10.4.0`
- `twilio==8.10.0`
- `python-dotenv==1.0.0`
- `opencv-python==4.8.1.78`

---

## Environment Variables Configuration

The application loads sensitive configuration from a root-level `.env` file using `python-dotenv`.

| Variable | Description |
|---|---|
| `TWILIO_ACCOUNT_SID` | Your Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | Your Twilio Auth Token |
| `TWILIO_WHATSAPP_NUMBER` | Twilio WhatsApp sender number (e.g., `whatsapp:+14155238886`) |
| `SECRET_KEY` | Secret key used by Flask for session security |

### `.env.example` Setup Instructions

1. Copy `.env.example` to create your local `.env` file:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# macOS / Linux
cp .env.example .env
```

2. Open `.env` and replace the placeholder values with your own credentials:

```env
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
SECRET_KEY=your_secret_key
```

> Never commit your `.env` file to version control. It is already excluded in `.gitignore`.

---

## How to Run the Application

1. Start the Flask server:

```bash
python app.py
```

2. Open your web browser and navigate to:

```text
http://127.0.0.1:5000
```

3. Use the home page to navigate to:
   - **Mark Attendance:** `/mark_attendance`
   - **Register Student:** `/register`
   - **View Registered Students:** `/students`
   - **Admin Panel:** `/admin`

---

## Security and Privacy

- All Twilio credentials and the Flask `SECRET_KEY` are loaded exclusively from environment variables via `.env` and are never hardcoded in source files.
- `.gitignore` excludes:
  - `.env` and environment-specific env files (while keeping `.env.example` trackable)
  - Student photos and face embeddings (`static/faces/`)
  - Student and attendance records (`students.json`, `attendance.json`, `attendance.json.backup`)
  - Admin password storage (`admin_password.json`)
  - Logs, temporary captures, and backup archives (`*.log`, `*.tmp`, `temp_*.jpg`, `backups/`)
- Always rotate any API keys or tokens before making a repository public if they were ever stored locally in source code previously.

---

## Academic Project Information

- **University:** Sir Syed University of Engineering and Technology (SSUET)
- **Course Level:** First Semester Final Project
- **Achievement:** **3rd Position**
- **Developers:** Abdul Moiz, And Zohaib Rashid
