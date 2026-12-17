# RoadSafetyAI — Setup & Installation Guide

Follow these steps to set up and run **RoadSafetyAI** locally from a fresh clone or existing project folder.

---

## 1. Prerequisites

- **Python 3.11** (recommended)
- **Git**
- **Webcam** (optional, required only for Live Webcam Detection)

---

## 2. Clone the Repository

```powershell
git clone https://github.com/PRADEESH-5/RoadSafety_helmet_detection.git
cd RoadSafety_helmet_detection
```

---

## 3. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

---

## 5. Configure Environment Variables (`.env`)

Copy `.env.example` to `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

Generate two random secret keys and paste them into `SECRET_KEY` and `WTF_CSRF_SECRET_KEY` inside `.env`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Key settings in `.env`:
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `FLASK_ENV` | `development` | `development`, `testing`, or `production` |
| `SECRET_KEY` | *(required)* | Flask session signing key |
| `WTF_CSRF_SECRET_KEY` | *(required)* | Form CSRF secret key |
| `DATABASE_URL` | `sqlite:///database/roadsafety.db` | SQLite database path |
| `MODEL_PATH` | `models/best.pt` | Path to YOLO weights file |
| `CONFIDENCE_THRESHOLD` | `0.25` | Default detection confidence |
| `IOU_THRESHOLD` | `0.45` | Default NMS IoU threshold |
| `MAX_IMAGE_SIZE_MB` | `10` | Max uploaded image size (MB) |
| `MAX_VIDEO_SIZE_MB` | `200` | Max uploaded video size (MB) |

---

## 6. Place the YOLO Model Weights

Large `.pt` files inside `models/` are excluded by `.gitignore`. Copy the trained weights from the included results directory into `models/best.pt`:

**Windows (PowerShell):**
```powershell
Copy-Item RoadSafety_Model_Complete\Helmet_Improved\weights\best.pt models\best.pt
```

**Linux / macOS:**
```bash
cp RoadSafety_Model_Complete/Helmet_Improved/weights/best.pt models/best.pt
```

Verify the model loads properly:
```powershell
python -m scripts.test_detection --health
```
Expected output shows `"loaded": true` and classes `["With Helmet", "Without Helmet"]`.

---

## 7. Initialize the Database

Create all SQLite tables (`users`, `predictions`, `detections`, `model_information`) and required upload/report folders:

```powershell
python -m scripts.initialize_db
```

---

## 8. Create an Administrator Account

Run the interactive admin creation script (admin passwords must be at least **12 characters**):

```powershell
python -m scripts.create_admin
```

*(Alternatively, supply `ADMIN_EMAIL`, `ADMIN_FULL_NAME`, `ADMIN_PHONE`, and `ADMIN_PASSWORD` as environment variables before running the command.)*

---

## 9. Run the Automated Test Suite (Optional)

```powershell
pytest -v
```

---

## 10. Start the Application

```powershell
python app.py
```

Open **http://127.0.0.1:5000** in your browser.
