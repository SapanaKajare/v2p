CREATE DATABASE IF NOT EXISTS voice_to_procedure;
USE voice_to_procedure;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'user',
    language VARCHAR(10) DEFAULT 'en',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS procedures (
    procedure_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(100),
    original_text TEXT NOT NULL,
    generated_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS procedure_steps (
    step_id INT AUTO_INCREMENT PRIMARY KEY,
    procedure_id INT NOT NULL,
    step_number INT NOT NULL,
    description TEXT NOT NULL,
    step_type VARCHAR(30) DEFAULT 'normal',
    FOREIGN KEY (procedure_id) REFERENCES procedures(procedure_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS procedure_warnings (
    warning_id INT AUTO_INCREMENT PRIMARY KEY,
    procedure_id INT NOT NULL,
    warning_text TEXT NOT NULL,
    FOREIGN KEY (procedure_id) REFERENCES procedures(procedure_id) ON DELETE CASCADE
);

ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user';
ALTER TABLE users ADD COLUMN language VARCHAR(10) DEFAULT 'en';