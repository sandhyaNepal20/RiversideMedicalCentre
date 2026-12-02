PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS Patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL CHECK (length(trim(first_name)) > 0),
    last_name TEXT NOT NULL CHECK (length(trim(last_name)) > 0),
    date_of_birth TEXT NOT NULL,
    full_address TEXT,
    phone TEXT,
    email TEXT,
    registration_date TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS HealthcareProfessionals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL CHECK (length(trim(first_name)) > 0),
    last_name TEXT NOT NULL CHECK (length(trim(last_name)) > 0),
    role TEXT NOT NULL CHECK (length(trim(role)) > 0),
    specialism TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS Services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_name TEXT NOT NULL UNIQUE CHECK (length(trim(service_name)) > 0),
    description TEXT,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS ProfessionalServices (
    professional_id INTEGER NOT NULL,
    service_id INTEGER NOT NULL,
    PRIMARY KEY (professional_id, service_id),
    FOREIGN KEY (professional_id) REFERENCES HealthcareProfessionals(id) ON DELETE RESTRICT,
    FOREIGN KEY (service_id) REFERENCES Services(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS Users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE CHECK (length(trim(username)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    role TEXT NOT NULL CHECK (role IN ('Admin', 'Receptionist', 'Clinician')),
    professional_id INTEGER UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (professional_id) REFERENCES HealthcareProfessionals(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS ProfessionalAvailability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    professional_id INTEGER NOT NULL,
    available_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    CHECK (start_time < end_time),
    UNIQUE (professional_id, available_date, start_time),
    FOREIGN KEY (professional_id) REFERENCES HealthcareProfessionals(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS Appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    professional_id INTEGER NOT NULL,
    service_id INTEGER NOT NULL,
    booked_by_user_id INTEGER NOT NULL,
    appointment_date TEXT NOT NULL,
    appointment_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Scheduled' CHECK (
        status IN ('Scheduled', 'Completed', 'Cancelled')
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES Patients(id) ON DELETE RESTRICT,
    FOREIGN KEY (professional_id) REFERENCES HealthcareProfessionals(id) ON DELETE RESTRICT,
    FOREIGN KEY (service_id) REFERENCES Services(id) ON DELETE RESTRICT,
    FOREIGN KEY (booked_by_user_id) REFERENCES Users(id) ON DELETE RESTRICT,
    FOREIGN KEY (professional_id, service_id) REFERENCES ProfessionalServices(professional_id, service_id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS AppointmentRecords (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL UNIQUE,
    outcome TEXT NOT NULL CHECK (length(trim(outcome)) > 0),
    notes TEXT,
    follow_up_date TEXT,
    recorded_by_user_id INTEGER NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (appointment_id) REFERENCES Appointments(id) ON DELETE RESTRICT,
    FOREIGN KEY (recorded_by_user_id) REFERENCES Users(id) ON DELETE RESTRICT
);