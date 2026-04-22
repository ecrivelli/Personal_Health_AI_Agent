-- Eduardo Crivelli Health Database Schema
-- Designed for extensibility: new biomarkers, data sources, and time periods

PRAGMA journal_mode=DELETE;
PRAGMA foreign_keys=ON;

-- ============================================================
-- PATIENT PROFILE
-- ============================================================
CREATE TABLE IF NOT EXISTS patient_profile (
    id INTEGER PRIMARY KEY DEFAULT 1,
    name TEXT NOT NULL,
    date_of_birth DATE NOT NULL,
    sex TEXT NOT NULL CHECK (sex IN ('M', 'F')),
    height_cm REAL,
    physician TEXT,
    physician_crm TEXT,
    notes TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- BODY COMPOSITION (FitDays Scale — daily/every few days)
-- ============================================================
CREATE TABLE IF NOT EXISTS body_composition (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    time TEXT,
    weight_kg REAL,
    bmi REAL,
    body_fat_pct REAL,
    subcutaneous_fat_pct REAL,
    heart_rate INTEGER,
    cardiac_index REAL,
    visceral_fat REAL,
    body_water_pct REAL,
    skeletal_muscle_pct REAL,
    muscle_mass_kg REAL,
    bone_mass_kg REAL,
    protein_pct REAL,
    bmr_kcal REAL,
    body_age INTEGER,
    fat_mass_kg REAL,
    water_weight_kg REAL,
    skeletal_muscle_mass_kg REAL,
    muscle_rate_pct REAL,
    protein_mass_kg REAL,
    obesity_pct REAL,
    fat_free_weight_kg REAL,
    smi REAL,
    body_score REAL,
    recommended_target_weight_kg REAL,
    weight_control_kg REAL,
    fat_control_kg REAL,
    muscle_control_kg REAL,
    seg_fat_right_arm REAL,
    seg_fat_left_arm REAL,
    seg_fat_trunk REAL,
    seg_fat_right_leg REAL,
    seg_fat_left_leg REAL,
    seg_muscle_right_arm REAL,
    seg_muscle_left_arm REAL,
    seg_muscle_trunk REAL,
    seg_muscle_right_leg REAL,
    seg_muscle_left_leg REAL,
    impedance_right_arm REAL,
    impedance_left_arm REAL,
    impedance_trunk REAL,
    impedance_right_leg REAL,
    impedance_left_leg REAL,
    source TEXT DEFAULT 'FitDays',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, time)
);

CREATE INDEX IF NOT EXISTS idx_body_comp_date ON body_composition(date);

-- ============================================================
-- GARMIN WEEKLY METRICS
-- ============================================================
CREATE TABLE IF NOT EXISTS garmin_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_ending_date DATE NOT NULL UNIQUE,
    weekly_steps INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS garmin_stress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_ending_date DATE NOT NULL UNIQUE,
    avg_stress_score INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS garmin_floors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_ending_date DATE NOT NULL UNIQUE,
    floors_climbed INTEGER,
    floors_descended INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS garmin_sleep (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_range TEXT NOT NULL,
    week_ending_date DATE,  -- computed approximation for joins
    avg_sleep_score INTEGER,
    avg_quality TEXT,
    duration_minutes INTEGER,
    sleep_need_minutes INTEGER,
    avg_bedtime TEXT,
    avg_wake_time TEXT,
    sleep_deficit_minutes INTEGER,  -- computed: duration - sleep_need
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sleep_week ON garmin_sleep(week_ending_date);

-- ============================================================
-- GARMIN MONTHLY METRICS
-- ============================================================
CREATE TABLE IF NOT EXISTS garmin_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL,  -- YYYY-MM
    activity_type TEXT NOT NULL,
    count INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(month, activity_type)
);

CREATE TABLE IF NOT EXISTS garmin_activity_time (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL,  -- YYYY-MM
    activity_type TEXT NOT NULL,
    total_minutes REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(month, activity_type)
);

CREATE TABLE IF NOT EXISTS garmin_pilates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL UNIQUE,  -- YYYY-MM
    avg_session_minutes INTEGER,
    total_sessions INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- LABORATORY RESULTS
-- ============================================================
CREATE TABLE IF NOT EXISTS lab_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    biomarker TEXT NOT NULL,
    value REAL,
    unit TEXT,
    reference_range TEXT,
    flag TEXT CHECK (flag IN ('normal', 'high', 'low', 'below_detection', 'unknown')),
    category TEXT,
    source TEXT DEFAULT 'Fleury',
    ficha TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, biomarker)
);

CREATE INDEX IF NOT EXISTS idx_lab_date ON lab_results(date);
CREATE INDEX IF NOT EXISTS idx_lab_biomarker ON lab_results(biomarker);
CREATE INDEX IF NOT EXISTS idx_lab_category ON lab_results(category);

-- ============================================================
-- REFERENCE RANGES (extensible metadata table)
-- ============================================================
CREATE TABLE IF NOT EXISTS reference_ranges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    biomarker TEXT NOT NULL UNIQUE,
    unit TEXT,
    reference_range TEXT,
    category TEXT,
    optimal_range TEXT,  -- tighter "optimal" range for integrative medicine
    notes TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- SLEEP STUDIES (Polysomnography / Home Sleep Tests)
-- ============================================================
CREATE TABLE IF NOT EXISTS sleep_studies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    study_type TEXT NOT NULL DEFAULT 'polysomnography',  -- polysomnography, HST
    location TEXT DEFAULT 'home',  -- home, lab
    equipment TEXT,
    -- Recording parameters
    total_recording_time_min REAL,
    total_sleep_time_min REAL,
    sleep_efficiency_pct REAL,
    sleep_latency_min REAL,
    rem_latency_min REAL,
    wake_after_sleep_onset_min REAL,
    -- Sleep architecture (% of TST)
    n1_pct REAL,
    n2_pct REAL,
    n3_pct REAL,
    rem_pct REAL,
    -- Respiratory events
    obstructive_apneas INTEGER,
    central_apneas INTEGER,
    mixed_apneas INTEGER,
    hypopneas INTEGER,
    ahi REAL,  -- Apnea-Hypopnea Index (events/hour)
    apnea_index REAL,
    hypopnea_index REAL,
    ahi_severity TEXT CHECK (ahi_severity IN ('normal', 'mild', 'moderate', 'severe')),
    -- Oxygenation
    spo2_awake_pct REAL,
    spo2_mean_pct REAL,
    spo2_min_pct REAL,
    time_below_90_pct REAL,  -- % of recording time
    -- Arousals and movements
    microarousals_per_hour REAL,
    full_awakenings INTEGER,
    plm_index REAL,  -- Periodic limb movements per hour
    -- Other
    snoring_severity TEXT CHECK (snoring_severity IN ('none', 'mild', 'moderate', 'severe')),
    mean_heart_rate REAL,
    epworth_score INTEGER,
    -- Metadata
    lab TEXT,
    reporting_physician TEXT,
    reporting_physician_crm TEXT,
    ficha TEXT,
    source TEXT DEFAULT 'Fleury',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, study_type)
);

CREATE INDEX IF NOT EXISTS idx_sleep_study_date ON sleep_studies(date);

-- ============================================================
-- IMAGING & FUNCTIONAL STUDIES (non-lab medical tests)
-- ============================================================
CREATE TABLE IF NOT EXISTS imaging_studies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    study_type TEXT NOT NULL,  -- vascular, cardiac, orthopedic, pulmonary
    study_name TEXT NOT NULL,  -- e.g. 'Doppler de Carótidas', 'Ecocardiograma'
    ficha TEXT,
    key_finding TEXT NOT NULL,
    value REAL,
    value_text TEXT,           -- for non-numeric values (e.g. 'não reagente')
    unit TEXT,
    reference TEXT,
    flag TEXT CHECK (flag IN ('normal', 'high', 'low', 'unknown')),
    notes TEXT,
    source TEXT DEFAULT 'Fleury',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, study_name, key_finding)
);

CREATE INDEX IF NOT EXISTS idx_imaging_date ON imaging_studies(date);
CREATE INDEX IF NOT EXISTS idx_imaging_type ON imaging_studies(study_type);

-- ============================================================
-- CPAP THERAPY SESSIONS (ResMed myAir nightly data)
-- ============================================================
CREATE TABLE IF NOT EXISTS cpap_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL UNIQUE,
    usage_hours REAL,               -- total hours of CPAP use that night
    ahi REAL,                       -- Apnea-Hypopnea Index (events/hour) on therapy
    mode TEXT DEFAULT 'AutoSet',    -- therapy mode (AutoSet, CPAP, etc.)
    sleep_score INTEGER,            -- myAir composite score (0-100)
    ahi_score INTEGER,              -- AHI component score (0-5)
    leak_score INTEGER,             -- leak component score (0-20)
    mask_score INTEGER,             -- mask fit component score (0-5)
    usage_score INTEGER,            -- usage hours component score (0-70)
    mask_session_count INTEGER,     -- number of mask-on/off events
    leak_50_percentile REAL,        -- median leak rate (L/min)
    leak_70_percentile REAL,        -- 70th percentile leak
    leak_95_percentile REAL,        -- 95th percentile leak
    device_serial TEXT,             -- flow generator serial number
    source TEXT DEFAULT 'ResMed myAir',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_cpap_date ON cpap_sessions(date);

-- CPAP device registry
CREATE TABLE IF NOT EXISTS cpap_devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serial_number TEXT NOT NULL UNIQUE,
    device_type TEXT DEFAULT 'PAP',
    product_code TEXT,
    mask_name TEXT,
    mask_code TEXT,
    assigned_date DATE,
    is_active BOOLEAN DEFAULT 1,
    source TEXT DEFAULT 'ResMed myAir',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- CLINICAL OBSERVATIONS (free-form notes, medications, events)
-- ============================================================
CREATE TABLE IF NOT EXISTS clinical_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('medication', 'supplement', 'diet_change', 'event', 'symptom', 'note')),
    description TEXT NOT NULL,
    start_date DATE,
    end_date DATE,
    active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_obs_date ON clinical_observations(date);
CREATE INDEX IF NOT EXISTS idx_obs_type ON clinical_observations(type);

-- ============================================================
-- DATA SOURCES REGISTRY (track what's been imported)
-- ============================================================
CREATE TABLE IF NOT EXISTS data_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,  -- 'fitdays', 'garmin', 'lab', 'manual'
    file_path TEXT,
    date_range_start DATE,
    date_range_end DATE,
    rows_imported INTEGER,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    notes TEXT
);

-- ============================================================
-- USEFUL VIEWS
-- ============================================================

-- Weekly summary: joins body comp averages with Garmin weekly data
CREATE VIEW IF NOT EXISTS v_weekly_summary AS
SELECT
    gs.week_ending_date,
    gs.weekly_steps,
    gst.avg_stress_score,
    gsl.avg_sleep_score,
    gsl.duration_minutes as sleep_duration_min,
    gsl.sleep_deficit_minutes,
    gf.floors_climbed,
    -- Body comp: average of measurements in that week
    ROUND(AVG(bc.weight_kg), 1) as avg_weight_kg,
    ROUND(AVG(bc.body_fat_pct), 1) as avg_body_fat_pct,
    ROUND(AVG(bc.visceral_fat), 1) as avg_visceral_fat,
    ROUND(AVG(bc.muscle_mass_kg), 1) as avg_muscle_mass_kg,
    ROUND(AVG(bc.bmr_kcal), 0) as avg_bmr_kcal,
    COUNT(bc.id) as measurements_in_week
FROM garmin_steps gs
LEFT JOIN garmin_stress gst ON gs.week_ending_date = gst.week_ending_date
LEFT JOIN garmin_sleep gsl ON gs.week_ending_date = gsl.week_ending_date
LEFT JOIN garmin_floors gf ON gs.week_ending_date = gf.week_ending_date
LEFT JOIN body_composition bc
    ON bc.date BETWEEN date(gs.week_ending_date, '-6 days') AND gs.week_ending_date
GROUP BY gs.week_ending_date
ORDER BY gs.week_ending_date;

-- Monthly activity summary with body comp trends
CREATE VIEW IF NOT EXISTS v_monthly_activity_summary AS
SELECT
    ga.month,
    SUM(CASE WHEN ga.activity_type IN ('Running', 'Cycling', 'Swimming', 'Walking') THEN ga.count ELSE 0 END) as cardio_sessions,
    SUM(CASE WHEN ga.activity_type = 'Gym & Fitness Equipment' THEN ga.count ELSE 0 END) as gym_sessions,
    SUM(ga.count) as total_sessions,
    -- Body comp for that month
    ROUND(AVG(bc.weight_kg), 1) as avg_weight_kg,
    ROUND(AVG(bc.body_fat_pct), 1) as avg_body_fat_pct,
    ROUND(AVG(bc.visceral_fat), 1) as avg_visceral_fat,
    ROUND(AVG(bc.muscle_mass_kg), 1) as avg_muscle_mass_kg
FROM garmin_activities ga
LEFT JOIN body_composition bc
    ON strftime('%Y-%m', bc.date) = ga.month
GROUP BY ga.month
ORDER BY ga.month;

-- Lab results pivot: latest values for all biomarkers
CREATE VIEW IF NOT EXISTS v_latest_labs AS
SELECT
    lr.biomarker,
    lr.value,
    lr.unit,
    lr.reference_range,
    lr.flag,
    lr.category,
    lr.date as latest_date,
    (SELECT lr2.value FROM lab_results lr2
     WHERE lr2.biomarker = lr.biomarker AND lr2.date < lr.date
     ORDER BY lr2.date DESC LIMIT 1) as previous_value,
    (SELECT lr2.date FROM lab_results lr2
     WHERE lr2.biomarker = lr.biomarker AND lr2.date < lr.date
     ORDER BY lr2.date DESC LIMIT 1) as previous_date
FROM lab_results lr
WHERE lr.date = (SELECT MAX(date) FROM lab_results WHERE biomarker = lr.biomarker)
ORDER BY lr.category, lr.biomarker;

-- Flagged lab results (out of range)
CREATE VIEW IF NOT EXISTS v_flagged_labs AS
SELECT date, biomarker, value, unit, reference_range, flag, category
FROM lab_results
WHERE flag IN ('high', 'low', 'below_detection')
ORDER BY date DESC, category, biomarker;

-- CPAP therapy weekly summary
CREATE VIEW IF NOT EXISTS v_cpap_weekly AS
SELECT
    strftime('%Y-W%W', date) as week,
    MIN(date) as week_start,
    MAX(date) as week_end,
    COUNT(*) as nights_used,
    ROUND(AVG(usage_hours), 1) as avg_usage_hours,
    ROUND(AVG(ahi), 1) as avg_ahi,
    ROUND(AVG(sleep_score), 0) as avg_sleep_score,
    SUM(CASE WHEN usage_hours >= 4.0 THEN 1 ELSE 0 END) as compliant_nights,
    ROUND(100.0 * SUM(CASE WHEN usage_hours >= 4.0 THEN 1 ELSE 0 END) / COUNT(*), 0) as compliance_pct,
    ROUND(MIN(ahi), 1) as min_ahi,
    ROUND(MAX(ahi), 1) as max_ahi
FROM cpap_sessions
GROUP BY week
ORDER BY week;

-- Imaging studies summary by date
CREATE VIEW IF NOT EXISTS v_imaging_timeline AS
SELECT
    date,
    study_type,
    study_name,
    GROUP_CONCAT(key_finding || ': ' || COALESCE(CAST(value AS TEXT), value_text, '') || ' ' || COALESCE(unit, ''), '; ') as findings_summary,
    MAX(CASE WHEN flag IN ('high', 'low') THEN 1 ELSE 0 END) as has_abnormal
FROM imaging_studies
GROUP BY date, study_type, study_name
ORDER BY date DESC;
