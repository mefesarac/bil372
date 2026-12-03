-- ===========================================================================
-- Yükleme sonrası doğrulama. FOREIGN_KEY_CHECKS kapalı yüklendiği için
-- referans bütünlüğü burada elle kontrol edilir.
-- "hata" sütunu 0 olmayan her satır bir tutarsızlıktır.
--   mysql -u root -p ubs < data/verify_data.sql
-- ===========================================================================

SELECT 'Department.faculty_id yetim' AS kontrol, COUNT(*) AS hata
  FROM Department d LEFT JOIN Faculty f ON f.faculty_id = d.faculty_id WHERE f.faculty_id IS NULL
UNION ALL SELECT 'Student.person_id yetim', COUNT(*)
  FROM Student s LEFT JOIN Person p ON p.person_id = s.person_id WHERE p.person_id IS NULL
UNION ALL SELECT 'Student.dept_id yetim', COUNT(*)
  FROM Student s LEFT JOIN Department d ON d.dept_id = s.dept_id WHERE d.dept_id IS NULL
UNION ALL SELECT 'Student.advisor_id yetim', COUNT(*)
  FROM Student s LEFT JOIN Instructor i ON i.person_id = s.advisor_id
  WHERE s.advisor_id IS NOT NULL AND i.person_id IS NULL
UNION ALL SELECT 'Instructor.person_id yetim', COUNT(*)
  FROM Instructor i LEFT JOIN Person p ON p.person_id = i.person_id WHERE p.person_id IS NULL
UNION ALL SELECT 'Kişi hem öğrenci hem öğretim elemanı', COUNT(*)
  FROM Student s JOIN Instructor i ON i.person_id = s.person_id
UNION ALL SELECT 'Course.dept_id yetim', COUNT(*)
  FROM Course c LEFT JOIN Department d ON d.dept_id = c.dept_id WHERE d.dept_id IS NULL
UNION ALL SELECT 'Prerequisite yetim', COUNT(*)
  FROM Prerequisite p LEFT JOIN Course a ON a.course_id = p.course_id
  LEFT JOIN Course b ON b.course_id = p.prereq_course_id
  WHERE a.course_id IS NULL OR b.course_id IS NULL
UNION ALL SELECT 'Section yetim (course/semester/instructor)', COUNT(*)
  FROM Section s LEFT JOIN Course c ON c.course_id = s.course_id
  LEFT JOIN Semester m ON m.semester_id = s.semester_id
  LEFT JOIN Instructor i ON i.person_id = s.instructor_id
  WHERE c.course_id IS NULL OR m.semester_id IS NULL
     OR (s.instructor_id IS NOT NULL AND i.person_id IS NULL)
UNION ALL SELECT 'ScheduleSlot yetim', COUNT(*)
  FROM ScheduleSlot x LEFT JOIN Section s ON s.section_id = x.section_id
  LEFT JOIN Classroom r ON r.room_id = x.room_id
  WHERE s.section_id IS NULL OR r.room_id IS NULL
UNION ALL SELECT 'Enrollment yetim', COUNT(*)
  FROM Enrollment e LEFT JOIN Student s ON s.person_id = e.student_id
  LEFT JOIN Section c ON c.section_id = e.section_id
  WHERE s.person_id IS NULL OR c.section_id IS NULL
UNION ALL SELECT 'Attendance yetim', COUNT(*)
  FROM Attendance a LEFT JOIN Enrollment e ON e.enrollment_id = a.enrollment_id
  WHERE e.enrollment_id IS NULL
UNION ALL SELECT 'AppUser yetim', COUNT(*)
  FROM AppUser u LEFT JOIN Person p ON p.person_id = u.person_id WHERE p.person_id IS NULL
-- Türetilmiş alanlar (kasıtlı denormalizasyon, Ara Rapor 3.4)
UNION ALL SELECT 'Section.enrolled_count uyuşmazlığı', COUNT(*)
  FROM Section s
  LEFT JOIN (SELECT section_id, COUNT(*) n FROM Enrollment
             WHERE status IN ('PENDING','APPROVED','COMPLETED') GROUP BY section_id) e
    ON e.section_id = s.section_id
  WHERE s.enrolled_count <> COALESCE(e.n, 0)
UNION ALL SELECT 'Kontenjan aşımı', COUNT(*) FROM Section WHERE enrolled_count > quota
UNION ALL SELECT 'Student.gpa uyuşmazlığı', COUNT(*)
  FROM Student s
  LEFT JOIN (SELECT e.student_id,
                    ROUND(SUM(c.credits * CASE e.letter_grade
                       WHEN 'AA' THEN 4.0 WHEN 'BA' THEN 3.5 WHEN 'BB' THEN 3.0 WHEN 'CB' THEN 2.5
                       WHEN 'CC' THEN 2.0 WHEN 'DC' THEN 1.5 WHEN 'DD' THEN 1.0 WHEN 'FD' THEN 0.5
                       ELSE 0 END) / SUM(c.credits), 2) AS gpa
             FROM Enrollment e JOIN Section x ON x.section_id = e.section_id
             JOIN Course c ON c.course_id = x.course_id
             WHERE e.status = 'COMPLETED' GROUP BY e.student_id) g
    ON g.student_id = s.person_id
  WHERE NOT (s.gpa <=> g.gpa)
UNION ALL SELECT 'Aynı dersi aynı dönemde iki şubeden alma', COUNT(*)
  FROM (SELECT e.student_id, x.course_id, x.semester_id FROM Enrollment e
        JOIN Section x ON x.section_id = e.section_id
        GROUP BY e.student_id, x.course_id, x.semester_id HAVING COUNT(*) > 1) t
UNION ALL SELECT 'Not aralığı dışı', COUNT(*) FROM Enrollment
  WHERE midterm NOT BETWEEN 0 AND 100 OR final NOT BETWEEN 0 AND 100
UNION ALL SELECT 'Aynı dönemde ders saati çakışması', COUNT(*)
  FROM Enrollment e1
  JOIN Enrollment e2 ON e2.student_id = e1.student_id AND e2.enrollment_id > e1.enrollment_id
  JOIN Section s1 ON s1.section_id = e1.section_id
  JOIN Section s2 ON s2.section_id = e2.section_id AND s2.semester_id = s1.semester_id
  JOIN ScheduleSlot t1 ON t1.section_id = e1.section_id
  JOIN ScheduleSlot t2 ON t2.section_id = e2.section_id AND t2.day_of_week = t1.day_of_week
   AND t1.start_time < t2.end_time AND t2.start_time < t1.end_time
  WHERE e1.status NOT IN ('REJECTED', 'DROPPED') AND e2.status NOT IN ('REJECTED', 'DROPPED');

-- Dağılımlara göz atmak için özet
SELECT status, COUNT(*) FROM Enrollment GROUP BY status;
SELECT letter_grade, COUNT(*) AS n FROM Enrollment WHERE letter_grade IS NOT NULL
  GROUP BY letter_grade ORDER BY letter_grade;
SELECT status, COUNT(*) AS n, ROUND(AVG(gpa), 2) AS ort_gpa FROM Student GROUP BY status;
SELECT ROUND(100 * AVG(is_present = 0), 1) AS devamsizlik_yuzde FROM Attendance;
