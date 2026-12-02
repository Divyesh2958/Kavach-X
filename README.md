# KAVACH-X V2: Emergency Response & Personal Safety Web Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-336791.svg)](https://www.postgresql.org/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3.svg)](https://getbootstrap.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**KAVACH-X V2** is a personal safety and emergency response web application engineered to protect citizens in vulnerable situations. The platform enables users to rapidly trigger emergency alerts, broadcast live GPS coordinates via SMS, notify verified emergency contacts, deploy acoustic sirens, capture ambient audio evidence, and view illustrative route estimates with nearby emergency resources.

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
  - Shows clearly labeled illustrative route estimates and nearby police-station information; it does not claim a verified road route or route-safety assessment.
  - Official NCRB area-level statistics are displayed separately and are never used to rank or score routes.
  - Interactive Leaflet / OpenStreetMap visualization with waypoint markers and direct Google Maps navigation links.
- **Nearby Police Stations & Community Volunteers**:
  - Uses browser-provided current coordinates to find nearby verified police units and volunteers; location permission is required and the app does not substitute a fixed location.
  - Provides direct emergency dial options (`tel:112`).
  - Community volunteer mutual-aid directory with admin vetting and approvals.
- **Safety & Support**:
  - Public accordion guidance is available without an account and links directly to the relevant official resources.
  - Authenticated users can submit a support message and later view the administrator's saved response in their dashboard.
  - KAVACH-X is not an emergency service or government complaint authority; support messages are not forwarded to police or government agencies.
- **Dedicated Administrator Command HQ**:
  - Isolated admin login via stealth footer link ("Sign in as Admin").
  - Role-based access control (RBAC).
  - Review registered users and recent SOS, registration, volunteer, and recording activity.
  - Live incident monitoring with GPS maps and resolution status controls.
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
│  - NCRB Service (official data.gov.in API; optional)    │
│  - Support Message API (authenticated user/admin)       │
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
│  - crime_data_sources     │
│  - crime_geographic_areas │
│  - crime_categories       │
│  - crime_statistics       │
│  - crime_import_batches   │
│  - support_messages       │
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
│   │   ├── dashboard.css       # Widgets, SOS Dock, support sections
│   │   └── admin.css           # Admin analytics, incident and support tables
│   │
│   ├── js/
│   │   ├── app.js              # Central API Client & Toast Alerts
│   │   ├── auth.js             # Auth State & Registration Handler
│   │   ├── sos.js              # Emergency SOS & Stealth Black Screen
│   │   ├── contacts.js         # Contacts CRUD & OTP Verification
│   │   ├── buzzer.js           # Web Audio Siren Alarm
│   │   ├── recording.js        # MediaRecorder Audio Evidence
│   │   ├── fakecall.js         # Decoy Incoming Call Simulator
│   │   ├── routes.js           # Illustrative route estimates & official NCRB context panel
│   │   ├── nearby.js           # Nearby Police & Volunteer Directory
│   │   ├── support.js          # Public guidance, submissions and user message history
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
│   │   ├── volunteer.py
│   │   ├── crime.py            # Official dataset source, area and statistic models
│   │   └── support_message.py  # User submissions and admin responses
│   │
│   ├── schemas/                # Pydantic Request & Response Schemas
│   │   ├── auth.py
│   │   ├── contact.py
│   │   ├── sos.py
│   │   ├── recording.py
│   │   ├── volunteer.py
│   │   ├── crime.py            # NCRB integration response schemas
│   │   └── support.py          # User and admin support-message API schemas
│   │
│   ├── routes/                 # REST API Endpoints
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── contacts.py
│   │   ├── sos.py
│   │   ├── admin.py
│   │   ├── location.py
│   │   ├── volunteers.py
│   │   ├── recordings.py
│   │   ├── crime.py            # Versioned NCRB API and admin sync endpoints
│   │   └── support.py          # Authenticated support-message endpoints
│   │
│   ├── services/               # Core Business Logic
│   │   ├── sms_service.py      # Twilio Gateway & Local Simulator
│   │   ├── auth_service.py     # BCrypt Hashing, JWT & OTP Engine
│   │   ├── location_service.py # Haversine Distance & Safety Corridors
│   │   ├── notification_service.py # Verified Contact Dispatcher
│   │   └── ncrb_service.py     # data.gov.in client, mapping and import validation
│   │
│   ├── tests/
│   │   ├── test_full_suite.py  # Automated application test suite
│   │   ├── test_ncrb_integration.py # Mocked API and in-memory database tests
│   │   └── test_support_messages.py # Support ownership and response tests
│   │
│   └── requirements.txt        # Python Dependencies
│
├── database/
│   ├── schema.sql              # Raw PostgreSQL Schema DDL
│   └── optional_enable_postgis.sql # Optional; not needed by current integration
│
├── uploads/
│   └── recordings/             # Ambient Audio Evidence Storage
│
├── alembic/                    # Database Migrations
│   ├── env.py
│   └── versions/
│       ├── 001_initial_schema.py
│       ├── 002_ncrb_crime_data.py
│       └── 003_support_messages.py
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
DATA_GOV_API_KEY=
NCRB_RESOURCE_ID=
NCRB_API_BASE_URL=https://api.data.gov.in/resource
NCRB_API_ENABLED=false
NCRB_DATA_YEAR=
NCRB_DATASET_TITLE=
NCRB_FIELD_MAPPING=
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
2. Apply the database schema using Alembic (recommended):
   ```powershell
   alembic upgrade head
   ```
   Or initialize/reset the PostgreSQL schema from SQL:
   ```powershell
   psql -U postgres -d kavach_x -f database/schema.sql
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
- When absent, the application automatically uses **Leaflet & OpenStreetMap** to display the illustrative route estimates and nearby emergency resources.

### Official NCRB / data.gov.in crime statistics

The integration is implemented but intentionally inactive until the actual NCRB dataset resource ID and its field schema are known. In `.env.example`, the API key, resource ID, and field mapping are blank, and `NCRB_API_ENABLED=false`. The status, coverage, area, source, and statistics read endpoints do not make a live upstream request. Admin synchronization is refused until the required configuration is complete.

1. Sign in or create an account on [data.gov.in](https://data.gov.in/) and obtain an API key through its API access settings.
2. Locate the specific Crime in India resource published by NCRB. Verify the publisher, dataset title/year, Resource ID, API availability/usage terms, and actual field names in the resource metadata or response. Do not guess the Resource ID or use an unrelated crime dataset.
3. Keep the key only in the backend `.env` file. Set `DATA_GOV_API_KEY`, `NCRB_RESOURCE_ID`, `NCRB_DATASET_TITLE`, and, if the records do not contain a year field, the verified integer `NCRB_DATA_YEAR`.
4. Set `NCRB_FIELD_MAPPING` to a JSON object mapping logical names used by this integration to exact column names in the selected resource. Required: `area_name`, and either `reporting_year` or a verified fixed `NCRB_DATA_YEAR`. Optional logical names are `area_type`, `state`, `area_code`, `parent_area_code`, `crime_category`, `category_code`, `legal_framework`, `category_description`, `registered_cases`, `official_crime_rate`, `population_denominator`, and `geographic_level`. `record_key_fields` can list additional source columns needed to distinguish records at the actual dataset grain. Use only field names verified from the resource, and do not leave the illustrative placeholders as configured values:
   ```json
   {
     "area_name": "EXACT_AREA_COLUMN_FROM_RESOURCE",
     "reporting_year": "EXACT_YEAR_COLUMN_FROM_RESOURCE",
     "registered_cases": "EXACT_CASE_COUNT_COLUMN_FROM_RESOURCE",
     "record_key_fields": ["EXACT_ADDITIONAL_DIMENSION_COLUMN"]
   }
   ```
   Put this JSON on one line as the value of `NCRB_FIELD_MAPPING` in `.env`.
5. Before enabling sync, review the resource's row granularity and map dimensions such as category, geography, or other dimensions where present. Set `NCRB_API_ENABLED=true`, restart the backend, and check `GET /api/v1/crime/status`. Start a sync from the authenticated admin page's **Sync NCRB Data** button or `POST /api/v1/admin/crime/sync`. Admins can inspect import counts and rejected-record details at `GET /api/v1/admin/crime/imports`.
6. Apply database changes with `alembic upgrade head` before deploying. `database/schema.sql` also contains the tables for a fresh/reset raw SQL setup. The backend creates missing ORM tables on startup for local development; Alembic is the recommended migration path for an existing database.

Read-only endpoints:

- `GET /api/v1/crime/statistics` (filters: `area_id`, `year`, `category_id`, `limit`, `offset`)
- `GET /api/v1/crime/areas` (filters: `area_type`, `state`, `limit`, `offset`)
- `GET /api/v1/crime/sources`
- `GET /api/v1/crime/coverage`
- `GET /api/v1/crime/status`

The API key is sent only by the backend and is never returned by these endpoints or placed in frontend code. Requests are restricted to the official `api.data.gov.in` host, use bounded pagination and request timeouts, and report upstream failures explicitly. Imported source records and the field mappings are retained for traceability. Invalid records are counted and their reasons are recorded in the import history. Repeated imports upsert by a stable key built from configured record dimensions. Missing case counts, rates, and population denominators remain `NULL`; KAVACH-X does not calculate official rates or compare classifications across legal frameworks.

The map panel displays only records actually imported for the selected official area and year, alongside source and retrieval details. It explains when coverage is unavailable. Area-level counts are not road-level safety information and never affect route estimates or rankings. Current route previews remain illustrative and do not claim verified road geometry or a safety assessment.

If a synchronization fails, previously stored records remain available and the last import status is exposed. Actual geographic and temporal coverage cannot be stated until the NCRB resource is selected and successfully synchronized. To activate the integration, provide the real Resource ID, API key, verified dataset title/year, resource schema/field names, and mappings (including any additional row dimensions needed to distinguish records).

`database/optional_enable_postgis.sql` is an optional manual PostgreSQL extension script for a future feature that stores official boundary geometries; current NCRB tables do not require PostGIS.

### Safety & Support messages

The public homepage contains five expandable safety-guidance answers and links to the official cybercrime and SHe-Box portals. The guidance is readable without signing in and is not a formal complaint, legal advice, or a government service.

Authenticated users can submit a message from the public support section. Messages are associated with the authenticated user ID, limited to 10–5,000 non-whitespace characters, and protected by a five-submissions-per-five-minutes per-client-IP rate limit. Users can read only their own submissions and saved responses in the dashboard. The admin portal uses the existing `get_current_admin` authorization dependency to list, filter, review, and respond; a user's response is written once and stored with the responding admin ID and timestamps. User-entered content is rendered as text, not HTML.

Endpoints (all require a bearer token; admin routes require the admin role):

- `POST /api/v1/support/messages` — create a Pending submission; the server generates its unique reference.
- `GET /api/v1/support/messages` — paginated submissions belonging only to the current user.
- `GET /api/v1/support/messages/{message_id}` — one owned submission; non-owned or missing IDs return 404.
- `GET /api/v1/admin/support/messages` — admin list with `status`, `limit`, and `offset` filters.
- `GET /api/v1/admin/support/messages/{message_id}` — admin detail.
- `PATCH /api/v1/admin/support/messages/{message_id}/status` — mark a Pending submission Under Review.
- `POST /api/v1/admin/support/messages/{message_id}/respond` — save the admin response and mark the submission Answered.

Apply the non-destructive migration with `alembic upgrade head`. Revision `003_support_messages` creates the `support_messages` table, references existing user rows, and adds status, ownership, response, and reference-number constraints/indexes without dropping or rewriting existing tables. The backend's local `create_all` initialization also creates the new table during development.

The form advises users not to include passwords, banking details, or unnecessary sensitive information. Messages are visible to the submitting user and authorized administrators; KAVACH-X does not promise absolute confidentiality or a guaranteed resolution, and does not forward these messages to police or government agencies. For immediate danger, contact local emergency services.

---

## 11. Running the Automated Test Suite

Run the full end-to-end test suite:
```powershell
python -m unittest backend.tests.test_full_suite -v
```

Run the focused support and NCRB integration tests:
```powershell
python -m unittest backend.tests.test_support_messages backend.tests.test_ncrb_integration -v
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
