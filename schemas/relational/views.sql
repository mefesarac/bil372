-- Run as root after schema.sql, in the same database (USE ubs;).
-- SQL SECURITY DEFINER lets a role read a view without SELECT on its base tables.

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_transcript AS
SELECT e.student_id, m.semester_id, m.year, m.term, m.start_date,
       c.code, c.name AS course_name, c.credits,
       e.midterm, e.final, e.letter_grade
FROM Enrollment e
JOIN Section  s ON s.section_id  = e.section_id
JOIN Course   c ON c.course_id   = s.course_id
JOIN Semester m ON m.semester_id = s.semester_id
WHERE e.status = 'COMPLETED';

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_section_roster AS
SELECT e.enrollment_id, e.section_id, s.instructor_id, e.student_id,
       x.student_no, p.first_name, p.last_name,
       e.status, e.midterm, e.final, e.letter_grade
FROM Enrollment e
JOIN Section s ON s.section_id = e.section_id
JOIN Student x ON x.person_id  = e.student_id
JOIN Person  p ON p.person_id  = e.student_id
WHERE e.status IN ('PENDING', 'APPROVED', 'COMPLETED');

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_instructor_load AS
SELECT i.person_id AS instructor_id, p.first_name, p.last_name, i.title,
       d.name AS department, s.semester_id,
       COUNT(*) AS sections, SUM(c.credits) AS total_credits,
       SUM(s.enrolled_count) AS total_students
FROM Instructor i
JOIN Person     p ON p.person_id     = i.person_id
JOIN Department d ON d.dept_id       = i.dept_id
JOIN Section    s ON s.instructor_id = i.person_id
JOIN Course     c ON c.course_id     = s.course_id
GROUP BY i.person_id, p.first_name, p.last_name, i.title, d.name, s.semester_id;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_attendance_summary AS
SELECT e.enrollment_id, e.student_id, e.section_id, s.semester_id, e.status,
       c.code, c.name AS course_name,
       COUNT(a.attendance_id) AS sessions,
       COALESCE(SUM(a.is_present = 0), 0) AS absences,
       ROUND(100 * SUM(a.is_present = 0) / NULLIF(COUNT(a.attendance_id), 0), 1) AS absence_pct
FROM Enrollment e
JOIN Section s ON s.section_id = e.section_id
JOIN Course  c ON c.course_id  = s.course_id
LEFT JOIN Attendance a ON a.enrollment_id = e.enrollment_id
GROUP BY e.enrollment_id, e.student_id, e.section_id, s.semester_id, e.status, c.code, c.name;
