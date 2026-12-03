-- Run as root after schema.sql and views.sql, in the same database (USE ubs;),
-- once the application account 'ubs_app'@'127.0.0.1' exists. Safe to re-run.
-- Unqualified names below refer to that database; ON * means the whole database.

CREATE ROLE IF NOT EXISTS ubs_user, ubs_student, ubs_instructor, ubs_admin;

-- Shared by every signed-in role: changing one's own password.
GRANT SELECT (user_id, password_hash), UPDATE (password_hash) ON AppUser TO ubs_user;

-- Student: course registration, schedule, transcript, attendance, profile.
GRANT ubs_user TO ubs_student;
GRANT SELECT ON Semester TO ubs_student;
GRANT SELECT ON Department TO ubs_student;
GRANT SELECT ON Course TO ubs_student;
GRANT SELECT ON Prerequisite TO ubs_student;
GRANT SELECT ON Classroom TO ubs_student;
GRANT SELECT ON ScheduleSlot TO ubs_student;
GRANT SELECT ON Student TO ubs_student;
GRANT SELECT ON Attendance TO ubs_student;
GRANT SELECT (person_id, first_name, last_name, email, phone, birth_date),
      UPDATE (first_name, last_name, email, phone) ON Person TO ubs_student;
GRANT SELECT, UPDATE (enrolled_count) ON Section TO ubs_student;
GRANT SELECT, INSERT (student_id, section_id, enroll_date, status), DELETE ON Enrollment TO ubs_student;
GRANT SELECT ON v_transcript TO ubs_student;
GRANT SELECT ON v_attendance_summary TO ubs_student;
-- SELECT ... FOR UPDATE on Student needs UPDATE, DELETE or LOCK TABLES; LOCK TABLES changes no data.
GRANT LOCK TABLES ON * TO ubs_student;

-- Instructor: own sections, class list, grades, attendance, advisor approval.
GRANT ubs_user TO ubs_instructor;
GRANT SELECT ON Semester TO ubs_instructor;
GRANT SELECT ON Course TO ubs_instructor;
GRANT SELECT (person_id, first_name, last_name, email, phone) ON Person TO ubs_instructor;
GRANT SELECT, UPDATE (gpa) ON Student TO ubs_instructor;
GRANT SELECT, UPDATE (enrolled_count) ON Section TO ubs_instructor;
GRANT SELECT, UPDATE (status, approved_by, approved_at, midterm, final, letter_grade)
      ON Enrollment TO ubs_instructor;
GRANT SELECT, INSERT, UPDATE (is_present) ON Attendance TO ubs_instructor;
GRANT SELECT ON v_section_roster TO ubs_instructor;
GRANT SELECT ON v_instructor_load TO ubs_instructor;

-- Administrator: definitions, sections, user accounts and reports. Data only, no DDL.
GRANT SELECT, INSERT, UPDATE, DELETE ON * TO ubs_admin;

-- The application account may only read credentials directly; everything else
-- comes from the role the application activates (SET ROLE) for the signed-in user.
REVOKE IF EXISTS ALL PRIVILEGES, GRANT OPTION FROM 'ubs_app'@'127.0.0.1';
GRANT SELECT (user_id, person_id, username, password_hash, role) ON AppUser TO 'ubs_app'@'127.0.0.1';
GRANT SELECT (person_id, first_name, last_name) ON Person TO 'ubs_app'@'127.0.0.1';
GRANT ubs_student, ubs_instructor, ubs_admin TO 'ubs_app'@'127.0.0.1';
SET DEFAULT ROLE NONE TO 'ubs_app'@'127.0.0.1';
