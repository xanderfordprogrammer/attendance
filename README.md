# QR Attend — Web-Based Attendance System

A fully web-based QR code attendance system. No dedicated hardware required — works on any phone or computer with a browser.

---

## Folder Structure

```
qr-attendance/
├── app.py                  ← Flask backend (all routes & logic)
├── requirements.txt        ← Python dependencies
├── README.md               ← This file
├── instance/
│   └── attendance.db       ← SQLite database (auto-created)
├── static/
│   ├── css/
│   │   └── main.css        ← Dark mode design system
│   └── js/
│       └── main.js         ← Shared JS utilities
└── templates/
    ├── base.html           ← Base HTML layout
    ├── index.html          ← Login / Register page
    ├── dashboard.html      ← Student / Employee dashboard
    ├── admin.html          ← Admin dashboard
    └── scanner.html        ← QR scanner (camera)
```

---

## Installation Guide

### 1. Prerequisites
- Python 3.9 or higher
- pip (Python package manager)
- A modern web browser (Chrome recommended for camera access)

### 2. Clone or download the project
```bash
cd qr-attendance
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the server
```bash
python app.py
```

The server starts at: **http://localhost:5000**

### 5. Access the app

| URL | Description |
|-----|-------------|
| http://localhost:5000 | Login / Register |
| http://localhost:5000/dashboard | Student dashboard |
| http://localhost:5000/admin | Admin dashboard |
| http://localhost:5000/scanner | QR Scanner |

---

## Default Admin Account

| Field | Value |
|-------|-------|
| Email | admin@school.edu |
| Password | admin123 |

> ⚠ Change this password in production!

---

## Database Tables (SQLite)

### `user`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| name | TEXT | Full name |
| user_id | TEXT UNIQUE | Student / Employee ID |
| email | TEXT UNIQUE | Email address |
| password | TEXT | Bcrypt hashed |
| role | TEXT | 'user' or 'admin' |
| qr_token | TEXT UNIQUE | SHA-256 unique token |
| created_at | DATETIME | Registration date |

### `attendance`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| user_id | INTEGER FK | References user.id |
| session_id | TEXT | References session |
| time_in | DATETIME | Timestamp of scan |
| date | DATE | Date of attendance |
| status | TEXT | 'present' |

### `attendance_session`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| session_id | TEXT UNIQUE | Random hex token |
| name | TEXT | e.g. "BSIT101 Morning" |
| created_by | INTEGER FK | Admin user ID |
| created_at | DATETIME | Session start time |
| is_active | BOOLEAN | Only one active at a time |

---

## How the System Works (Step by Step)

### Student/Employee Flow
1. Go to **http://your-server:5000** and register or log in
2. After login, you land on **My Dashboard**
3. Click **"My QR Code"** — a unique QR code is generated
4. Show the QR code on your phone screen to the admin/teacher
5. View your attendance history under **"My Attendance"**
6. Download the QR code as PNG to save offline

### Admin/Teacher Flow
1. Log in with an admin account
2. Go to **Admin Dashboard**
3. Create a new **Attendance Session** (e.g. "BSIT101 - Monday AM")
4. Open the **QR Scanner** (on phone or tablet)
5. Select the active session in the scanner
6. Scan students' QR codes as they present their screens
7. Each scan: auto-marks attendance, shows instant confirmation, prevents duplicates
8. Go back to dashboard to view records, filter by date, and export CSV

---

## API Endpoints

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/register | Register new user |
| POST | /api/login | Login |
| POST | /api/logout | Logout |
| GET  | /api/me | Get current user info |

### QR Code
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/qr/generate | Generate QR (base64) |
| GET | /api/qr/download | Download QR as PNG |

### Sessions (Admin only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/sessions | List all sessions |
| POST | /api/sessions | Create new session |
| POST | /api/sessions/{id}/close | Close a session |

### Attendance (Admin only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/scan | Process QR scan |
| GET | /api/attendance | Get records (filterable) |
| GET | /api/attendance/export | Download CSV |
| GET | /api/stats | Dashboard statistics |
| GET | /api/users | All registered users |

---

## Security Features

- **Passwords**: Hashed with Werkzeug (bcrypt-like PBKDF2)
- **QR tokens**: SHA-256 of random salt + user data — cannot be forged
- **Session auth**: Server-side Flask sessions with 1-hour auto-expiry
- **Duplicate prevention**: One attendance record per user per session (enforced at DB level)
- **Admin protection**: All admin routes check `role == 'admin'` server-side
- **XSS prevention**: All output HTML-escaped in templates

---

## Running on a LAN (Local Network)

To let phones on the same WiFi scan:

```bash
python app.py
# Server prints: Running on http://192.168.x.x:5000
```

Students open that IP on their phones. Admin opens the scanner on a tablet.

> Camera access requires **HTTPS** in production. For LAN use, Chrome on Android allows camera on HTTP local IPs.

---

## Production Deployment (Optional)

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

For HTTPS (required for camera on production):
- Use **nginx** as reverse proxy
- Get a free SSL cert from **Let's Encrypt**

---

## Technologies Used

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, Vanilla JS |
| Backend | Python Flask |
| Database | SQLite (via SQLAlchemy) |
| QR Generation | `qrcode` + Pillow |
| QR Scanning | `jsQR` (browser, camera API) |
| Auth | Flask sessions + Werkzeug hashing |
| Fonts | Syne + DM Sans (Google Fonts) |
