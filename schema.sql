-- ============================================================
-- Manufacturing Performance Narrative Agent — MySQL Schema
-- ============================================================
-- Tables are also auto-created by SQLAlchemy on startup. This file
-- is provided so you can pre-create them manually if you prefer.

CREATE DATABASE IF NOT EXISTS manufacturing_agent
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE manufacturing_agent;

-- --------------------------------------------------------
-- uploaded_files
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS uploaded_files (
    id INT NOT NULL AUTO_INCREMENT,
    filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(512) NOT NULL,
    file_type VARCHAR(50) NOT NULL DEFAULT 'csv',
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) NOT NULL DEFAULT 'parsed',
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- manufacturing_kpis
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS manufacturing_kpis (
    id INT NOT NULL AUTO_INCREMENT,
    file_id INT NULL,
    plant VARCHAR(100) NULL,
    department VARCHAR(100) NULL,
    line VARCHAR(100) NULL,
    shift VARCHAR(50) NULL,
    metric_date DATE NULL,
    period_type VARCHAR(20) NULL,
    production_volume DOUBLE NULL,
    target_volume DOUBLE NULL,
    scrap_quantity DOUBLE NULL,
    scrap_percent DOUBLE NULL,
    oee DOUBLE NULL,
    downtime_minutes DOUBLE NULL,
    downtime_reason VARCHAR(255) NULL,
    mtbf DOUBLE NULL,
    mttr DOUBLE NULL,
    copq DOUBLE NULL,
    expense_actual DOUBLE NULL,
    expense_budget DOUBLE NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_plant (plant),
    KEY idx_line (line),
    KEY idx_shift (shift),
    KEY idx_period (period_type),
    KEY idx_date (metric_date),
    KEY idx_file (file_id),
    CONSTRAINT fk_kpi_file FOREIGN KEY (file_id) REFERENCES uploaded_files (id)
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- performance_reports
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS performance_reports (
    id INT NOT NULL AUTO_INCREMENT,
    plant VARCHAR(100) NULL,
    period_type VARCHAR(20) NULL,
    period_start DATE NULL,
    period_end DATE NULL,
    executive_summary TEXT NULL,
    full_narrative LONGTEXT NULL,
    kpi_scorecard_json LONGTEXT NULL,
    anomalies_json LONGTEXT NULL,
    drivers_json LONGTEXT NULL,
    recommendations_json LONGTEXT NULL,
    docx_path VARCHAR(512) NULL,
    pdf_path VARCHAR(512) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_plant (plant),
    KEY idx_period (period_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- agent_audit_logs
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS agent_audit_logs (
    id INT NOT NULL AUTO_INCREMENT,
    agent_name VARCHAR(100) NOT NULL,
    action VARCHAR(100) NOT NULL,
    input_json LONGTEXT NULL,
    output_json LONGTEXT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'success',
    error_message TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- connectors
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS connectors (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(255) NOT NULL,
    connector_type VARCHAR(50) NOT NULL DEFAULT 'CSV',
    detail VARCHAR(512) NULL DEFAULT 'Not configured',
    status VARCHAR(50) NOT NULL DEFAULT 'Not Configured',
    source_url TEXT NULL,
    file_path VARCHAR(512) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- chatbot_sessions
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS chatbot_sessions (
    id INT NOT NULL AUTO_INCREMENT,
    user_id VARCHAR(100) NULL,
    session_summary TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- roles
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS roles (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------
-- users
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id INT NOT NULL AUTO_INCREMENT,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_role_id (role_id),
    CONSTRAINT fk_user_role FOREIGN KEY (role_id) REFERENCES roles (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insert initial roles
INSERT IGNORE INTO roles (id, name, description) VALUES
(1, 'plant_manager', 'Plant Manager'),
(2, 'operations_director', 'Operations Director'),
(3, 'mfg_excellence_lead', 'Manufacturing Excellence Lead'),
(4, 'cxo', 'CXO / Leadership'),
(5, 'shift_supervisor', 'Shift Supervisor');

-- Insert initial users (Password: Password123)
-- Hash generated via bcrypt
INSERT IGNORE INTO users (id, username, password_hash, role_id) VALUES
(1, 'plant.manager', '$2b$12$U6nOHu1.cxh/d3hSqkuSzeiXYBvhRrtoW9nSIL85SL105DwyLLFHS', 1),
(2, 'operations.director', '$2b$12$U6nOHu1.cxh/d3hSqkuSzeiXYBvhRrtoW9nSIL85SL105DwyLLFHS', 2),
(3, 'mfg.lead', '$2b$12$U6nOHu1.cxh/d3hSqkuSzeiXYBvhRrtoW9nSIL85SL105DwyLLFHS', 3),
(4, 'cxo.user', '$2b$12$U6nOHu1.cxh/d3hSqkuSzeiXYBvhRrtoW9nSIL85SL105DwyLLFHS', 4),
(5, 'shift.supervisor', '$2b$12$U6nOHu1.cxh/d3hSqkuSzeiXYBvhRrtoW9nSIL85SL105DwyLLFHS', 5);
