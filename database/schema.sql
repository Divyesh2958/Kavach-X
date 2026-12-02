-- =============================================================================
-- KAVACH-X V2 Database Schema (PostgreSQL)
-- Emergency Response & Personal Safety Web Platform
-- =============================================================================

-- Drop tables in reverse dependency order if resetting
DROP TABLE IF EXISTS recordings CASCADE;
DROP TABLE IF EXISTS sos_records CASCADE;
DROP TABLE IF EXISTS contact_verifications CASCADE;
DROP TABLE IF EXISTS emergency_contacts CASCADE;
DROP TABLE IF EXISTS volunteers CASCADE;
DROP TABLE IF EXISTS users CASCADE;

-- 1. Users Table
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(25) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user', -- 'user' or 'admin'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_phone ON users(phone);
CREATE INDEX idx_users_role ON users(role);

-- 2. Emergency Contacts Table
CREATE TABLE emergency_contacts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(25) NOT NULL,
    relationship VARCHAR(50) NOT NULL,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT uq_user_contact_phone UNIQUE(user_id, phone)
);

CREATE INDEX idx_contacts_user_id ON emergency_contacts(user_id);
CREATE INDEX idx_contacts_verified ON emergency_contacts(is_verified);

-- 3. Contact Verifications (OTP) Table
CREATE TABLE contact_verifications (
    id SERIAL PRIMARY KEY,
    contact_id INTEGER NOT NULL REFERENCES emergency_contacts(id) ON DELETE CASCADE,
    otp_hash VARCHAR(255) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    verified_at TIMESTAMP WITH TIME ZONE,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_verifications_contact_id ON contact_verifications(contact_id);

-- 4. SOS Emergency Records Table
CREATE TABLE sos_records (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, -- Nullable for guest/unauthenticated actions
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    location_address TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE', -- 'ACTIVE', 'RESOLVED', 'CANCELLED'
    session_id VARCHAR(100), -- Used for local demo session isolation
    sms_status TEXT, -- Log of delivery attempts / results
    emergency_type VARCHAR(50) DEFAULT 'GENERAL_SOS',
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_sos_user_id ON sos_records(user_id);
CREATE INDEX idx_sos_session_id ON sos_records(session_id);
CREATE INDEX idx_sos_created_at ON sos_records(created_at);

-- 5. Emergency Audio Recordings Table
CREATE TABLE recordings (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    sos_id INTEGER REFERENCES sos_records(id) ON DELETE SET NULL,
    file_path VARCHAR(255) NOT NULL,
    file_name VARCHAR(150),
    mime_type VARCHAR(50) DEFAULT 'audio/webm',
    duration DOUBLE PRECISION DEFAULT 0.0,
    file_size INTEGER DEFAULT 0,
    session_id VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_recordings_user_id ON recordings(user_id);
CREATE INDEX idx_recordings_sos_id ON recordings(sos_id);

-- 6. Safety Community Volunteers Table
CREATE TABLE volunteers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(25) NOT NULL UNIQUE,
    area VARCHAR(100) NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    is_approved BOOLEAN NOT NULL DEFAULT FALSE,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_volunteers_approved ON volunteers(is_approved);
CREATE INDEX idx_volunteers_available ON volunteers(is_available);
CREATE INDEX idx_volunteers_area ON volunteers(area);
