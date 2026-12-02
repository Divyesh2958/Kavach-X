-- =============================================================================
-- KAVACH-X V2 Database Schema (PostgreSQL)
-- Emergency Response & Personal Safety Web Platform
-- =============================================================================

-- Drop tables in reverse dependency order if resetting
DROP TABLE IF EXISTS support_messages CASCADE;
DROP TABLE IF EXISTS crime_import_batches CASCADE;
DROP TABLE IF EXISTS crime_statistics CASCADE;
DROP TABLE IF EXISTS crime_categories CASCADE;
DROP TABLE IF EXISTS crime_geographic_areas CASCADE;
DROP TABLE IF EXISTS crime_data_sources CASCADE;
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

-- 7. Official NCRB dataset sources and import metadata
CREATE TABLE crime_data_sources (
    id SERIAL PRIMARY KEY,
    organization VARCHAR(200) NOT NULL,
    dataset_title VARCHAR(300),
    publication_year INTEGER,
    source_url VARCHAR(500) NOT NULL,
    resource_id VARCHAR(200) UNIQUE,
    retrieved_at TIMESTAMP WITH TIME ZONE,
    last_successful_sync TIMESTAMP WITH TIME ZONE,
    dataset_metadata JSON
);

-- 8. Geographic areas actually represented in an imported official dataset
CREATE TABLE crime_geographic_areas (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES crime_data_sources(id) ON DELETE CASCADE,
    area_name VARCHAR(250) NOT NULL,
    area_type VARCHAR(80),
    state VARCHAR(150),
    official_code VARCHAR(100),
    parent_id INTEGER REFERENCES crime_geographic_areas(id) ON DELETE SET NULL,
    CONSTRAINT uq_crime_area_source_identity
        UNIQUE(source_id, area_name, area_type, state, official_code)
);

CREATE INDEX ix_crime_area_type_state ON crime_geographic_areas(area_type, state);

-- 9. Original crime classifications; legal frameworks are not normalized together
CREATE TABLE crime_categories (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES crime_data_sources(id) ON DELETE CASCADE,
    category_name VARCHAR(300) NOT NULL,
    official_code VARCHAR(100),
    applicable_legal_framework VARCHAR(150),
    description TEXT,
    CONSTRAINT uq_crime_category_source_identity
        UNIQUE(source_id, category_name, official_code)
);

-- 10. Normalized statistics plus original source values and field mapping
CREATE TABLE crime_statistics (
    id SERIAL PRIMARY KEY,
    area_id INTEGER NOT NULL REFERENCES crime_geographic_areas(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES crime_categories(id) ON DELETE SET NULL,
    source_id INTEGER NOT NULL REFERENCES crime_data_sources(id) ON DELETE CASCADE,
    reporting_year INTEGER NOT NULL,
    registered_cases INTEGER,
    official_crime_rate DOUBLE PRECISION,
    population_denominator INTEGER,
    geographic_level VARCHAR(80),
    source_fields JSON NOT NULL,
    source_record JSON NOT NULL,
    source_record_key VARCHAR(64) NOT NULL,
    retrieved_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_crime_stat_source_record UNIQUE(source_id, source_record_key)
);

CREATE INDEX ix_crime_stat_year_area ON crime_statistics(reporting_year, area_id);
CREATE INDEX ix_crime_stat_source_year ON crime_statistics(source_id, reporting_year);

-- 11. Auditable synchronization/import history
CREATE TABLE crime_import_batches (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES crime_data_sources(id) ON DELETE SET NULL,
    resource_id VARCHAR(200) NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,
    records_processed INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    records_updated INTEGER NOT NULL DEFAULT 0,
    records_rejected INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(30) NOT NULL DEFAULT 'running',
    error_details JSON
);

CREATE INDEX ix_crime_import_source_started ON crime_import_batches(source_id, started_at);

-- 12. Authenticated user support messages and administrator responses
CREATE TABLE support_messages (
    id SERIAL PRIMARY KEY,
    reference_number VARCHAR(40) NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    admin_response TEXT,
    responded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT uq_support_messages_reference_number UNIQUE(reference_number),
    CONSTRAINT ck_support_messages_status
        CHECK(status IN ('Pending', 'Under Review', 'Answered'))
);

CREATE INDEX ix_support_messages_user_created_at ON support_messages(user_id, created_at);
CREATE INDEX ix_support_messages_status_created_at ON support_messages(status, created_at);
CREATE INDEX ix_support_messages_responded_by ON support_messages(responded_by);
