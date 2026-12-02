# KAVACH-X V2: Emergency Response & Personal Safety Web Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-336791.svg)](https://www.postgresql.org/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3.svg)](https://getbootstrap.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**KAVACH-X V2** is a personal safety and emergency response web application engineered to protect citizens in vulnerable situations. The platform enables users to rapidly trigger emergency alerts, broadcast live GPS coordinates via SMS, notify verified emergency contacts, deploy acoustic sirens, capture ambient audio evidence, and navigate along safety-oriented corridors.

---

## 1. Key Features

- **Master Emergency SOS Trigger**:
  - One-click trigger turning screen completely dark (Stealth Screen Mode) for personal safety without interrupting the SOS transmission.
  - Automatic browser GPS coordinate acquisition.
  - Sends immediate SMS alert with live Google Maps tracking link (`https://www.google.com/maps?q={lat},{lng}`) to verified emergency contacts.
- **Guest Emergency Access**:
  - Distressed individuals can trigger SOS by entering a personal emergency contact number without requiring registration or sign-in.
  - Guest requests use backend SMS delivery while strictly preserving privacy (guest requests do not create permanent user accounts).
- **Trusted Emergency Contacts & OTP Verification**:
  - Normal users manage their circle of safety contacts (name, relationship, phone).
  - Contacts require 6-digit OTP verification via SMS before receiving emergency alerts, preventing accidental alerts to invalid numbers.
- **Independent Loud Acoustic Buzzer**:
  - Synthesized dual-tone siren (750 Hz – 1300 Hz) using the Web Audio API.
  - Works entirely offline; does not trigger SOS or dispatch SMS.
- **Simulated Fake Incoming Call**:
  - Realistic decoy incoming phone call with ringtone synthesizer, custom caller name (e.g., "Dad", "Police Control"), and connected timer to excuse oneself from unsafe environments.
- **Ambient Audio Evidence Recording**:
  - User-started recording captures the selected microphone with echo cancellation and noise suppression disabled, while requesting automatic gain control to make quieter room sounds more audible; a live meter shows whether the microphone is receiving sound.
  - It captures microphone input only, not computer playback or fake-call audio. Check the browser-selected microphone and Windows input level if the meter stays flat.
  - Recordings are converted to MP3 by the backend with FFmpeg, then can be previewed, downloaded, or saved to the vault by authenticated users. If conversion is unavailable, the original recording remains available with its correct extension.
- **Safe Route Advisory & Corridor Mapping**:
  - Calculates safety-oriented routes based on active police station checkpoints, high illumination, and CCTV corridors.
  - Interactive Leaflet / OpenStreetMap visualization with waypoint markers and direct Google Maps navigation links.
- **Nearby Police Stations & Community Volunteers**:
  - Uses browser-provided current coordinates to find nearby verified police units and volunteers; location permission is required and the app does not substitute a fixed location.
  - Provides direct emergency dial options (`tel:112`).
  - Community volunteer mutual-aid directory with admin vetting and approvals.
- **Dedicated Administrator Command HQ**:
  - Isolated admin login via stealth footer link ("Sign in as Admin").
  - Role-based access control (RBAC).
  - Live incident monitoring with GPS maps and resolution status toggle.
  - Volunteer application approval/rejection.
  - Authorized audio evidence playback repository.
  - Local demo session isolation (`APP_SESSION_ID`) and one-click demo data seeder.

---

## 2. System Architecture

```
KAVACH-X Architecture
┌────────────────────────────────────────────────────────┐
│               Frontend (Responsive Client)              │
│   HTML5 / CSS3 / Vanilla JS / Bootstrap 5 / Leaflet     │
└───────────────────────────┬────────────────────────────┘
                            │ REST APIs (JSON / Multipart)
┌───────────────────────────▼────────────────────────────┐
│                  FastAPI Backend Server                │
│  - JWT Bearer Authentication & BCrypt Password Hash    │
│  - Role-Based Access Control (Admin / User / Guest)     │
│  - Rate Limiting & Input Validation                    │
├────────────────────────────────────────────────────────┤
│ Services:                                              │
│  - Twilio SMS Service (Carrier Gateway & Simulator)    │
│  - Location Service (OSM Overpass & Haversine Distance)│
│  - Notification Service (Verified Contacts Dispatcher) │
└─────────────┬────────────────────────────┬─────────────┘
              │ SQLAlchemy ORM             │ Local Disk
┌─────────────▼─────────────┐   ┌──────────▼─────────────┐
│ PostgreSQL Relational DB  │   │  Encrypted Audio Vault │
│  - users                  │   │  uploads/recordings/   │
│  - emergency_contacts     │   └────────────────────────┘
│  - contact_verifications  │
│  - sos_records            │
│  - recordings             │
│  - volunteers             │
└───────────────────────────┘
```

---

## 3. Project Directory Structure

```
Kavach-X/
│
├── frontend/
│   ├── index.html              # Public Home & Guest SOS Portal
│   ├── login.html              # Citizen Sign In
│   ├── register.html           # Citizen Registration
│   ├── dashboard.html          # User Safety Command Center
│   ├── admin.html              # Administrator Control Center
│   │
│   ├── css/
│   │   ├── styles.css          # Core Design System & Radar Wave
│   │   ├── auth.css            # Authentication Cards
│   │   ├── dashboard.css       # Widgets, SOS Dock, Fake Call UI
│   │   └── admin.css           # Admin Analytics & Incident Tables
│   │
│   ├── js/
│   │   ├── app.js              # Central API Client & Toast Alerts
│   │   ├── auth.js             # Auth State & Registration Handler
│   │   ├── sos.js              # Emergency SOS & Stealth Black Screen
│   │   ├── contacts.js         # Contacts CRUD & OTP Verification
│   │   ├── buzzer.js           # Web Audio Siren Alarm
│   │   ├── recording.js        # MediaRecorder Audio Evidence
│   │   ├── fakecall.js         # Decoy Incoming Call Simulator
│   │   ├── routes.js           # Safe Route Advisory & Leaflet Map
│   │   ├── nearby.js           # Nearby Police & Volunteer Directory
│   │   └── admin.js            # Admin Metrics, Audits & Vetting
│   │
│   └── assets/                 # Static Icons & Audio Assets
│
├── backend/
│   ├── main.py                 # FastAPI Application & Route Mounts
│   ├── database.py             # SQLAlchemy Engine & PostgreSQL/SQLite Fallback
│   ├── config.py               # Pydantic Settings & Environment Variables
│   ├── dependencies.py         # JWT Security, RBAC & Rate Limiting
│   ├── seed.py                 # Demo Dataset Seeder
│   ├── create_admin.py         # Admin CLI Initializer
│   │
│   ├── models/                 # SQLAlchemy Relational Models
│   │   ├── user.py
│   │   ├── contact.py
│   │   ├── sos.py
│   │   ├── recording.py
│   │   └── volunteer.py
│   │
│   ├── schemas/                # Pydantic Request & Response Schemas
│   │   ├── auth.py
│   │   ├── contact.py
│   │   ├── sos.py
│   │   ├── recording.py
│   │   └── volunteer.py
│   │
│   ├── routes/                 # REST API Endpoints
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── contacts.py
│   │   ├── sos.py
│   │   ├── admin.py
│   │   ├── location.py
│   │   ├── volunteers.py
│   │   └── recordings.py
│   │
│   ├── services/               # Core Business Logic
│   │   ├── sms_service.py      # Twilio Gateway & Local Simulator
│   │   ├── auth_service.py     # BCrypt Hashing, JWT & OTP Engine
│   │   ├── location_service.py # Haversine Distance & Safety Corridors
│   │   └── notification_service.py # Verified Contact Dispatcher
│   │
│   ├── tests/
│   │   └── test_full_suite.py  # Automated Test Suite (10 Comprehensive Suites)
│   │
│   └── requirements.txt        # Python Dependencies
│
├── database/
│   └── schema.sql              # Raw PostgreSQL Schema DDL
│
├── uploads/
│   └── recordings/             # Ambient Audio Evidence Storage
│
├── alembic/                    # Database Migrations
│   ├── env.py
│   └── versions/
│       └── 001_initial_schema.py
│
├── .env                        # Local Environment Config
├── .env.example                # Sample Configuration Template
├── .gitignore
├── README.md
└── alembic.ini
```

---

## 4. Prerequisites

1. **Python 3.10+** (Tested on Python 3.12).
2. **PostgreSQL 14+** (Optional for local testing; application includes automatic local fallback to SQLite if PostgreSQL service is not running).
3. **FFmpeg** installed and available on `PATH` for backend MP3 conversion (`ffmpeg -version` should work in the backend terminal).
4. **Web Browser** supporting modern JavaScript, Web Audio API, and MediaRecorder API (Chrome, Edge, Firefox, Safari).
5. Open the app through `http://localhost:8000` or HTTPS and allow microphone/location access when prompted. If microphone access was previously blocked, update this site's browser permissions; browsers do not prompt again while permission is already set.

---

## 5. Setup & Installation

### Step 1: Clone or Navigate to the Workspace
```powershell
cd d:\Kavach-X
```

### Step 2: Create and Activate a Python Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Required Dependencies
```powershell
pip install -r backend/requirements.txt
```

### Step 4: Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
copy .env.example .env
```
Default configuration values in `.env`:
```ini
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/kavach_x
SECRET_KEY=kavach_x_secure_session_secret_key_change_in_production_2026
JWT_SECRET_KEY=kavach_x_jwt_secret_key_change_in_production_2026
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
GOOGLE_MAPS_API_KEY=
DEMO_MODE=true
APP_SESSION_ID=kavach-local-demo-session
ADMIN_EMAIL=admin@kavach.org
ADMIN_PASSWORD=AdminSecurePass@2026
ADMIN_NAME=Kavach Administrator
ADMIN_PHONE=+919876543210
```

---

## 6. PostgreSQL Database Setup

### Option A: Local PostgreSQL Server
1. Create a PostgreSQL database named `kavach_x`:
   ```sql
   CREATE DATABASE kavach_x;
   ```
2. Apply the SQL schema directly:
   ```powershell
   psql -U postgres -d kavach_x -f database/schema.sql
   ```
   Or run database migrations using Alembic:
   ```powershell
   alembic upgrade head
   ```

### Option B: Automatic Local Fallback (For College Project Evaluation)
If PostgreSQL is not running locally, KAVACH-X automatically creates a local SQLite database (`kavach_x.db`) and initializes all tables and seed records without crashing or blocking evaluation.

---

## 7. Creating the Administrator Account

Initialize the default administrator account via CLI:
```powershell
python -m backend.create_admin
```
Or customize credentials:
```powershell
python -m backend.create_admin --email custom_admin@kavach.org --password MyStrongPassword! --name "Chief Security Officer"
```

---

## 8. Starting the Web Application

Start the FastAPI application:
```powershell
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Once running, access the application in your browser:
- **Public Emergency Portal**: `http://localhost:8000/`
- **Citizen Login**: `http://localhost:8000/login`
- **Citizen Registration**: `http://localhost:8000/register`
- **User Safety Dashboard**: `http://localhost:8000/dashboard`
- **Administrator Command Center**: `http://localhost:8000/admin`
- **Interactive OpenAPI Documentation (Swagger)**: `http://localhost:8000/docs`

---

## 9. Default Demo Credentials

For live demonstration and college project presentation:

| Role | Email | Password | Phone |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@kavach.org` | `AdminSecurePass@2026` | `+919876543210` |
| **Citizen (Priya)** | `priya.sharma@example.com` | `PriyaPass@123` | `+919811223344` |
| **Guest Mode** | *No account needed* | *No password* | Enter any emergency mobile number |

---

## 10. Third-Party Integrations Configuration

### Twilio SMS Gateway
To enable carrier SMS delivery:
1. Sign up at [Twilio](https://www.twilio.com/).
2. Obtain your `Account SID`, `Auth Token`, and Twilio Phone Number.
3. Update `.env`:
   ```ini
   TWILIO_ACCOUNT_SID=ACXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
   TWILIO_AUTH_TOKEN=your_auth_token_here
   TWILIO_PHONE_NUMBER=+1234567890
   ```
*Note: When Twilio credentials are blank, KAVACH-X runs in Local SMS Simulation Mode. It logs full carrier message payloads and returns transparent simulation delivery responses.*

### Google Maps Platform & OpenStreetMap
- Google Maps Platform API key is optional. Set `GOOGLE_MAPS_API_KEY` in `.env` if desired.
- When absent, the application automatically uses **Leaflet & OpenStreetMap**, rendering high-resolution interactive safety corridor maps at zero cost.

---

## 11. Running the Automated Test Suite

Run the full end-to-end test suite:
```powershell
python -m unittest backend.tests.test_full_suite -v
```

All 10 test suites validate:
1. Health and system integration status.
2. Guest SOS dispatch with GPS and SMS simulation without creating a user account.
3. User registration and BCrypt authentication.
4. User profile security and IDOR protection (403 Forbidden for normal user on admin endpoints).
5. Emergency contact addition, OTP dispatch, and contact verification.
6. Authenticated user SOS dispatching SMS to all verified contacts and persisting records.
7. MediaRecorder audio evidence upload, database link, and streaming.
8. Location-based police station discovery and safe navigation routing.
9. Safety volunteer public directory and registration flow.
10. Admin portal authentication, metrics, SOS audits, and volunteer vetting.

---

## 12. Security Architecture Highlights

- **Bcrypt Password Hashing**: Passwords salted with 12 rounds of bcrypt.
- **JWT Authorization**: Cryptographically signed HMAC-SHA256 tokens with configurable expiration.
- **In-Memory Rate Limiting**: Sensitive endpoints (login, register, SOS, OTP dispatch) protected against brute-force attacks.
- **IDOR Protection**: Database queries strictly filter by `user_id == current_user.id` so citizens can never access or modify other citizens' records.
- **Zero Plaintext Secrets in Frontend**: SMS credentials and secret keys reside strictly on the server backend.
