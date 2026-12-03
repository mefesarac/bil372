-- Run in an empty MySQL 8.0.16+ database with utf8mb4.
CREATE TABLE Faculty (
    faculty_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE Department (
    dept_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    faculty_id INT NOT NULL,
    FOREIGN KEY (faculty_id) REFERENCES Faculty(faculty_id) ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Person (
    person_id INT AUTO_INCREMENT PRIMARY KEY,
    national_id CHAR(11) NOT NULL UNIQUE,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(20),
    birth_date DATE NOT NULL
) ENGINE=InnoDB;

CREATE TABLE Instructor (
    person_id INT PRIMARY KEY,
    dept_id INT NOT NULL,
    title VARCHAR(30) NOT NULL,
    office VARCHAR(30),
    hire_date DATE NOT NULL,
    FOREIGN KEY (person_id) REFERENCES Person(person_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id) ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE Student (
    person_id INT PRIMARY KEY,
    student_no CHAR(9) NOT NULL UNIQUE,
    dept_id INT NOT NULL,
    enroll_year SMALLINT NOT NULL,
    status VARCHAR(15) NOT NULL DEFAULT 'ACTIVE',
    gpa DECIMAL(3,2),
    advisor_id INT,
    FOREIGN KEY (person_id) REFERENCES Person(person_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id) ON UPDATE CASCADE,
    FOREIGN KEY (advisor_id) REFERENCES Instructor(person_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CHECK (status IN ('ACTIVE', 'GRADUATED', 'SUSPENDED', 'WITHDRAWN')),
    CHECK (gpa BETWEEN 0 AND 4)
) ENGINE=InnoDB;

CREATE TABLE Course (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    credits TINYINT NOT NULL,
    ects TINYINT NOT NULL,
    dept_id INT NOT NULL,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id) ON UPDATE CASCADE,
    CHECK (credits BETWEEN 1 AND 10),
    CHECK (ects > 0)
) ENGINE=InnoDB;

CREATE TABLE Prerequisite (
    course_id INT NOT NULL,
    prereq_course_id INT NOT NULL,
    PRIMARY KEY (course_id, prereq_course_id),
    FOREIGN KEY (course_id) REFERENCES Course(course_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (prereq_course_id) REFERENCES Course(course_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- MySQL rejects CHECK constraints on columns used by FK referential actions (error 3823).
DELIMITER $$
CREATE TRIGGER trg_prereq_no_self_ins BEFORE INSERT ON Prerequisite FOR EACH ROW
BEGIN
    IF NEW.course_id = NEW.prereq_course_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bir ders kendi önkoşulu olamaz.';
    END IF;
END$$
CREATE TRIGGER trg_prereq_no_self_upd BEFORE UPDATE ON Prerequisite FOR EACH ROW
BEGIN
    IF NEW.course_id = NEW.prereq_course_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bir ders kendi önkoşulu olamaz.';
    END IF;
END$$
DELIMITER ;

CREATE TABLE Semester (
    semester_id INT AUTO_INCREMENT PRIMARY KEY,
    year SMALLINT NOT NULL,
    term VARCHAR(5) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    UNIQUE (year, term),
    -- Binary collation: the default accent-insensitive collation would also accept 'GUZ'.
    CHECK (term COLLATE utf8mb4_bin IN ('GÜZ', 'BAHAR', 'YAZ')),
    CHECK (start_date < end_date)
) ENGINE=InnoDB;

CREATE TABLE Section (
    section_id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    semester_id INT NOT NULL,
    instructor_id INT,
    section_no TINYINT NOT NULL,
    quota SMALLINT NOT NULL,
    enrolled_count SMALLINT NOT NULL DEFAULT 0,
    UNIQUE (course_id, semester_id, section_no),
    KEY idx_section_sem_course (semester_id, course_id),
    FOREIGN KEY (course_id) REFERENCES Course(course_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (semester_id) REFERENCES Semester(semester_id) ON UPDATE CASCADE,
    FOREIGN KEY (instructor_id) REFERENCES Instructor(person_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CHECK (section_no > 0),
    CHECK (quota > 0 AND enrolled_count BETWEEN 0 AND quota)
) ENGINE=InnoDB;

CREATE TABLE Classroom (
    room_id INT AUTO_INCREMENT PRIMARY KEY,
    building VARCHAR(30) NOT NULL,
    room_no VARCHAR(10) NOT NULL,
    capacity SMALLINT NOT NULL,
    UNIQUE (building, room_no),
    CHECK (capacity > 0)
) ENGINE=InnoDB;

CREATE TABLE ScheduleSlot (
    slot_id INT AUTO_INCREMENT PRIMARY KEY,
    section_id INT NOT NULL,
    room_id INT NOT NULL,
    day_of_week TINYINT NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    UNIQUE (room_id, day_of_week, start_time),
    FOREIGN KEY (section_id) REFERENCES Section(section_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (room_id) REFERENCES Classroom(room_id) ON UPDATE CASCADE,
    CHECK (day_of_week BETWEEN 1 AND 7),
    CHECK (start_time < end_time)
) ENGINE=InnoDB;

CREATE TABLE Enrollment (
    enrollment_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    section_id INT NOT NULL,
    enroll_date DATETIME NOT NULL,
    status VARCHAR(10) NOT NULL DEFAULT 'PENDING',
    approved_by INT,
    approved_at DATETIME,
    midterm DECIMAL(5,2),
    final DECIMAL(5,2),
    letter_grade CHAR(2),
    UNIQUE (student_id, section_id),
    KEY idx_enroll_section (section_id),
    FOREIGN KEY (student_id) REFERENCES Student(person_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (section_id) REFERENCES Section(section_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES Instructor(person_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'COMPLETED', 'DROPPED')),
    CHECK (midterm BETWEEN 0 AND 100),
    CHECK (final BETWEEN 0 AND 100),
    CHECK (letter_grade IN ('AA', 'BA', 'BB', 'CB', 'CC', 'DC', 'DD', 'FD', 'FF'))
) ENGINE=InnoDB;

CREATE TABLE Attendance (
    attendance_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    enrollment_id INT NOT NULL,
    att_date DATE NOT NULL,
    is_present BOOLEAN NOT NULL,
    UNIQUE (enrollment_id, att_date),
    FOREIGN KEY (enrollment_id) REFERENCES Enrollment(enrollment_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CHECK (is_present IN (0, 1))
) ENGINE=InnoDB;

CREATE TABLE AppUser (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    person_id INT NOT NULL UNIQUE,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(10) NOT NULL,
    FOREIGN KEY (person_id) REFERENCES Person(person_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CHECK (role IN ('student', 'instructor', 'admin'))
) ENGINE=InnoDB;
