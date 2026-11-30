-- ===========================================================================
-- UBS toplu veri yükleme (LOAD DATA LOCAL INFILE)
--
-- Önkoşullar:
--   1) Tablolar DDL betiği ile oluşturulmuş olmalı (boş tablolar).
--   2) CSV'ler üretilmiş olmalı:   python3 data/generate_data.py
--   3) Sunucuda local_infile açık olmalı (MySQL 8'de varsayılan KAPALI):
--        SET GLOBAL local_infile = 1;          -- root ile bir kez
--
-- Çalıştırma (data/ klasörünün içinden, yollar göreli):
--   cd data
--   mysql --local-infile=1 -u root -p ubs < load_data.sql
-- ===========================================================================

-- Hız için kontrolleri geçici olarak kapat (Ara Rapor 3.9).
-- Veri üretici tutarlılığı garanti ettiği için yükleme sonunda tekrar açılır;
-- doğrulama sorguları için data/verify_data.sql çalıştırılabilir.
SET @OLD_FK = @@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS = 0;
SET @OLD_UQ = @@UNIQUE_CHECKS,      UNIQUE_CHECKS = 0;
SET @OLD_AC = @@AUTOCOMMIT,         AUTOCOMMIT = 0;
SET NAMES utf8mb4;

-- Yeniden yüklemeye izin ver: önce eski veriyi temizle (bağımlıdan bağımsıza)
DELETE FROM Attendance;   DELETE FROM Enrollment;  DELETE FROM ScheduleSlot;
DELETE FROM Section;      DELETE FROM Prerequisite; DELETE FROM Course;
DELETE FROM AppUser;      DELETE FROM Student;     DELETE FROM Instructor;
DELETE FROM Person;       DELETE FROM Classroom;   DELETE FROM Semester;
DELETE FROM Department;   DELETE FROM Faculty;
COMMIT;

LOAD DATA LOCAL INFILE 'csv/Faculty.csv' INTO TABLE Faculty CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (faculty_id, name);

LOAD DATA LOCAL INFILE 'csv/Department.csv' INTO TABLE Department CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (dept_id, name, faculty_id);

LOAD DATA LOCAL INFILE 'csv/Semester.csv' INTO TABLE Semester CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (semester_id, year, term, start_date, end_date);

LOAD DATA LOCAL INFILE 'csv/Classroom.csv' INTO TABLE Classroom CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (room_id, building, room_no, capacity);

LOAD DATA LOCAL INFILE 'csv/Person.csv' INTO TABLE Person CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (person_id, national_id, first_name, last_name, email, phone, birth_date);

LOAD DATA LOCAL INFILE 'csv/Instructor.csv' INTO TABLE Instructor CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (person_id, dept_id, title, office, hire_date);

LOAD DATA LOCAL INFILE 'csv/Student.csv' INTO TABLE Student CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (person_id, student_no, dept_id, enroll_year, status, gpa, advisor_id);

LOAD DATA LOCAL INFILE 'csv/AppUser.csv' INTO TABLE AppUser CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (user_id, person_id, username, password_hash, role);

LOAD DATA LOCAL INFILE 'csv/Course.csv' INTO TABLE Course CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (course_id, code, name, credits, ects, dept_id);

LOAD DATA LOCAL INFILE 'csv/Prerequisite.csv' INTO TABLE Prerequisite CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (course_id, prereq_course_id);

LOAD DATA LOCAL INFILE 'csv/Section.csv' INTO TABLE Section CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (section_id, course_id, semester_id, instructor_id, section_no, quota, enrolled_count);

LOAD DATA LOCAL INFILE 'csv/ScheduleSlot.csv' INTO TABLE ScheduleSlot CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (slot_id, section_id, room_id, day_of_week, start_time, end_time);

LOAD DATA LOCAL INFILE 'csv/Enrollment.csv' INTO TABLE Enrollment CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (enrollment_id, student_id, section_id, enroll_date, status, approved_by, approved_at,
   midterm, final, letter_grade);
COMMIT;

LOAD DATA LOCAL INFILE 'csv/Attendance.csv' INTO TABLE Attendance CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (attendance_id, enrollment_id, att_date, is_present);
COMMIT;

SET FOREIGN_KEY_CHECKS = @OLD_FK, UNIQUE_CHECKS = @OLD_UQ, AUTOCOMMIT = @OLD_AC;

-- İndeks istatistiklerini güncelle (optimizer'ın doğru plan seçmesi için)
ANALYZE TABLE Faculty, Department, Person, Student, Instructor, Course, Prerequisite,
              Semester, Section, Classroom, ScheduleSlot, Enrollment, Attendance, AppUser;

SELECT 'Person' AS tablo, COUNT(*) AS satir FROM Person
UNION ALL SELECT 'Student', COUNT(*) FROM Student
UNION ALL SELECT 'Instructor', COUNT(*) FROM Instructor
UNION ALL SELECT 'Course', COUNT(*) FROM Course
UNION ALL SELECT 'Section', COUNT(*) FROM Section
UNION ALL SELECT 'ScheduleSlot', COUNT(*) FROM ScheduleSlot
UNION ALL SELECT 'Enrollment', COUNT(*) FROM Enrollment
UNION ALL SELECT 'Attendance', COUNT(*) FROM Attendance
UNION ALL SELECT 'AppUser', COUNT(*) FROM AppUser;
