# RoadSafetyAI — User & Administrator Manual

Welcome to **RoadSafetyAI**, a web application for helmet compliance detection across images, videos, and live webcam feeds.

---

## 1. Getting Started

### Landing Page (`/`)
- Displays an overview of the detection system, validation metrics (`Recall`, `mAP@50`, `Precision`, `mAP@50–95`), workflow steps, and system capabilities.
- Click **Create account** to register as a standard user or **Sign in** if you already have an account.

### Registration (`/auth/register`) & Login (`/auth/login`)
- **Registration fields**: Full name (min 2 chars), email, phone (min 7 chars), and password.
- **Password requirements**: At least **8 characters**, containing at least one uppercase letter, one lowercase letter, one number, and one special character.
- **Automatic routing on login**:
  - Standard `USER` accounts open the **User Dashboard** (`/dashboard`).
  - `ADMIN` accounts open the **Admin Console** (`/admin`).

---

## 2. User Guide

### Dashboard (`/dashboard`)
- Shows your personal statistics: total **Predictions**, total **Detections**, **Without helmets** count, and **Average confidence**.
- Includes a searchable **Recent predictions** table with quick links to **View** any prediction or start a **New detection** / **Live webcam** session.

### Image & Video Detection (`/predict`)
1. Open **Detect** from the top navigation bar.
2. Choose an image (`JPG`, `PNG`, `BMP`, `WebP`, up to `10 MB`) or video (`MP4`, `AVI`, `MOV`, `MKV`, `WebM`, up to `200 MB`). A preview appears automatically before submission.
3. Adjust inference parameters if needed:
   - **Confidence** (`0.05` – `1.00`, default `0.25`): Lower values detect more boxes; higher values filter uncertain boxes.
   - **IoU threshold** (`0.05` – `1.00`, default `0.45`): Controls overlapping box suppression.
   - **Video frame stride** (`1` – `30`, default `2`): Runs YOLO on every *N*-th frame for faster video processing.
4. Click **Process media**. Once complete, you are redirected to the prediction detail view.

### Live Webcam Detection (`/prediction/live`)
1. Open **Live** from the top navigation bar.
2. Click **Start camera** (grant browser camera permission if prompted). If multiple cameras are connected, switch between them using the camera dropdown.
3. Use the live controls on the right panel:
   - **Speed / accuracy preset**: `Turbo (256)` (fastest on CPU), `Fast (320)`, `Balanced (416)`, or `High (640)`.
   - **Confidence & IoU sliders**: Tune detection sensitivity in real time.
   - **Mirror**: Flips the preview horizontally without breaking bounding-box alignment.
   - **Save snapshot**: Captures the current annotated frame and saves it to your Prediction History.
4. **Keyboard shortcuts**: Press `Space` to start/stop the camera, or `S` to save a snapshot.

### Prediction History (`/history` & `/history/<id>`)
- Filter your saved runs by **All**, **Image**, or **Video**, and navigate across pages.
- Click **View** on any prediction to:
  - Inspect the annotated image or video.
  - Review counts (`With Helmet`, `Without Helmet`), average confidence, and processing time.
  - Inspect the **Detected objects** table showing each detection's class, confidence, and `[x1, y1, x2, y2]` bounding box.
  - Download a single-prediction report in **PDF**, **Excel (`.xlsx`)**, or **CSV** format.
  - Click **Delete** to remove the record and its processed media file.

### Analytics (`/analytics`)
- View personal **Total predictions**, **Total detections**, **Helmet compliance %**, **Average confidence**, class distribution bars, and **30-day activity**.

### Reports (`/reports`)
- Export all predictions belonging to your account as a **PDF Document (`.pdf`)**, **Excel Workbook (`.xlsx`)**, or **CSV Spreadsheet (`.csv`)**.

### Profile (`/profile`)
- Update your **Full name** and **Phone**, or change your account password.

---

## 3. Administrator Guide

Administrators sign in to a dedicated **Admin Console** (`/admin`) with five tabs:

### Overview (`/admin`)
- Displays system-wide metrics (registered/active users, total predictions & detections, global helmet compliance %, and model load status), system class distribution, recent predictions across all users, and one-click **Export all (PDF)**.

### Users (`/admin/users`)
- **Create account**: Expand *Create new user or administrator account* to add a `USER` or `ADMIN` directly.
- **Search & filter**: Filter by name/email, role (`User`/`Admin`), or status (`Active`/`Inactive`).
- **Manage accounts**:
  - Change a user's role (`USER` / `ADMIN`, self-demotion is blocked).
  - **Activate / Deactivate** non-admin accounts (deactivated users cannot log in).
  - **Delete** non-admin users (cascades their predictions and removes processed media).
  - Click **Reports** on any user row to jump straight to their report management view.

### Predictions Audit (`/admin/predictions`)
- Browse predictions across all users.
- Filter by filename/user search, media type (`Image`/`Video`), or **Violations only** (`Without Helmet > 0`).
- **Inspect** any record, **Delete** predictions, or export system-wide **CSV** / **Excel** reports.

### Reports (`/admin/reports`)
- **Generate user report**: Select a specific user (or **All users**) and format (`PDF`, `Excel`, `CSV`) to generate and store a report on the server.
- **Saved report files**: Search and filter generated reports by format, **Download** any file, or **Delete** stored report files.

### Model & Diagnostics (`/admin/model`)
- Inspect deployed `ModelInformation`, runtime weights status, storage usage across `uploads/` and `reports/`, and the latest entries from `logs/app.log`.
- Click **Sync evaluation metrics** to refresh Precision, Recall, `mAP@50`, and `mAP@50–95` from `RoadSafety_Model_Complete/evaluation_metrics.json`.

---

## 4. Troubleshooting

| Issue | Resolution |
| :--- | :--- |
| **Model shows unavailable / `FileNotFoundError`** | Ensure `models/best.pt` exists (copy from `RoadSafety_Model_Complete/Helmet_Improved/weights/best.pt`) and restart `python app.py`. |
| **Camera won't start on Live page** | Allow camera permissions in your browser and ensure no other app is locking the webcam. Use `http://127.0.0.1:5000` or `localhost`. |
| **Few or no detections** | Lower **Confidence** to `0.20–0.27` and try **Balanced (416)** or **High (640)** on road/rider imagery. |
| **Admin login says invalid or lacks `/admin` access** | Verify an `ADMIN` account exists via `python -m scripts.create_admin`. |
