-- ===========================================================================
-- UBS demo sorguları (Ara Rapor 4.5) ve rapor sorguları (Ara Rapor 4.4)
-- MySQL 8.0 (CTE ve pencere fonksiyonları 8.0 ile gelir).
--
-- Parametreler kullanıcı değişkeni olarak verilir; uygulamada bunlar
-- prepared statement parametreleri (?) olur.
-- Her sorgunun planı:  EXPLAIN ANALYZE <sorgu>;   (MySQL 8.0.18+)
-- ===========================================================================

-- Güncel dönem ve örnek parametreler
SET @sem_id  = (SELECT MAX(semester_id) FROM Semester);
SET @prev_sem = (SELECT semester_id FROM Semester WHERE term <> 'YAZ' AND semester_id < @sem_id
                 ORDER BY semester_id DESC LIMIT 1);
SET @dept_id = 1;
-- en çok ders tamamlamış aktif öğrenci (transkripti ve güncel dönem kaydı olsun diye)
SET @student_id = (SELECT e.student_id FROM Enrollment e JOIN Student s ON s.person_id = e.student_id
                   WHERE s.status = 'ACTIVE' AND e.status = 'COMPLETED'
                   GROUP BY e.student_id ORDER BY COUNT(*) DESC, e.student_id LIMIT 1);

-- ---------------------------------------------------------------------------
-- D1. Çok tablolu JOIN: bir dönemde bir bölümün derslerindeki not dağılımı
-- ---------------------------------------------------------------------------
SELECT e.letter_grade,
       COUNT(*)                                        AS ogrenci,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS yuzde,
       ROUND(AVG(0.4 * e.midterm + 0.6 * e.final), 1)  AS ort_puan
FROM Enrollment e
JOIN Section    s ON s.section_id = e.section_id
JOIN Course     c ON c.course_id  = s.course_id
JOIN Semester   m ON m.semester_id = s.semester_id
WHERE c.dept_id = @dept_id
  AND s.semester_id = @prev_sem
  AND e.status = 'COMPLETED'
GROUP BY e.letter_grade
ORDER BY e.letter_grade;

-- ---------------------------------------------------------------------------
-- D2. GROUP BY + HAVING: güncel dönemde kontenjanının %90'ı dolan şubeler
-- ---------------------------------------------------------------------------
SELECT c.code, s.section_no, s.quota, COUNT(e.enrollment_id) AS kayitli,
       ROUND(100 * COUNT(e.enrollment_id) / s.quota, 1) AS doluluk_yuzde
FROM Section s
JOIN Course c ON c.course_id = s.course_id
LEFT JOIN Enrollment e ON e.section_id = s.section_id
                      AND e.status IN ('PENDING', 'APPROVED')
WHERE s.semester_id = @sem_id
GROUP BY s.section_id, c.code, s.section_no, s.quota
HAVING COUNT(e.enrollment_id) >= 0.9 * s.quota
ORDER BY doluluk_yuzde DESC, c.code;

-- ---------------------------------------------------------------------------
-- D3. Alt sorgu: bölüm ortalamasının üzerinde AGNO'ya sahip aktif öğrenciler
-- ---------------------------------------------------------------------------
-- (a) İlişkili (correlated) alt sorgu - okunması kolay
SELECT s.student_no, p.first_name, p.last_name, d.name AS bolum, s.gpa
FROM Student s
JOIN Person p     ON p.person_id = s.person_id
JOIN Department d ON d.dept_id = s.dept_id
WHERE s.status = 'ACTIVE'
  AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 WHERE s2.dept_id = s.dept_id)
ORDER BY d.name, s.gpa DESC;

-- (b) Aynı sorgu türetilmiş tablo ile: bölüm ortalamaları bir kez hesaplanır.
--     Karşılaştırma için bkz. optimization/benchmark.py (D3a / D3b)
SELECT s.student_no, p.first_name, p.last_name, d.name AS bolum, s.gpa
FROM Student s
JOIN (SELECT dept_id, AVG(gpa) AS ort FROM Student GROUP BY dept_id) da
     ON da.dept_id = s.dept_id
JOIN Person p     ON p.person_id = s.person_id
JOIN Department d ON d.dept_id = s.dept_id
WHERE s.status = 'ACTIVE' AND s.gpa > da.ort
ORDER BY d.name, s.gpa DESC;

-- ---------------------------------------------------------------------------
-- D4. Pencere fonksiyonu RANK(): önceki dönemde her derste öğrencilerin sıralaması
--     (bölümün dersleri için; her dersin ilk 3'ü)
-- ---------------------------------------------------------------------------
SELECT * FROM (
  SELECT c.code, s.section_no, x.student_no,
         ROUND(0.4 * e.midterm + 0.6 * e.final, 2) AS puan, e.letter_grade,
         RANK() OVER (PARTITION BY c.course_id
                      ORDER BY 0.4 * e.midterm + 0.6 * e.final DESC) AS sira
  FROM Enrollment e
  JOIN Section s ON s.section_id = e.section_id
  JOIN Course  c ON c.course_id  = s.course_id
  JOIN Student x ON x.person_id  = e.student_id
  WHERE s.semester_id = @prev_sem AND c.dept_id = @dept_id AND e.status = 'COMPLETED'
) t
WHERE sira <= 3
ORDER BY code, sira;

-- ---------------------------------------------------------------------------
-- D5. Pencere fonksiyonu LAG(): bir öğrencinin dönemlik ortalaması (DNO),
--     kümülatif AGNO ve önceki döneme göre değişimi
-- ---------------------------------------------------------------------------
WITH donem AS (
  SELECT e.student_id, m.semester_id, m.year, m.term,
         SUM(c.credits) AS kredi,
         SUM(c.credits * CASE e.letter_grade
               WHEN 'AA' THEN 4.0 WHEN 'BA' THEN 3.5 WHEN 'BB' THEN 3.0 WHEN 'CB' THEN 2.5
               WHEN 'CC' THEN 2.0 WHEN 'DC' THEN 1.5 WHEN 'DD' THEN 1.0 WHEN 'FD' THEN 0.5
               ELSE 0 END) AS puan
  FROM Enrollment e
  JOIN Section  s ON s.section_id = e.section_id
  JOIN Course   c ON c.course_id  = s.course_id
  JOIN Semester m ON m.semester_id = s.semester_id
  WHERE e.student_id = @student_id AND e.status = 'COMPLETED'
  GROUP BY e.student_id, m.semester_id, m.year, m.term
), kumulatif AS (
  SELECT d.*,
         ROUND(puan / kredi, 2) AS dno,
         ROUND(SUM(puan)  OVER w / SUM(kredi) OVER w, 2) AS agno
  FROM donem d
  WINDOW w AS (PARTITION BY student_id ORDER BY semester_id
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
)
SELECT year, term, kredi, dno, agno,
       LAG(agno) OVER (PARTITION BY student_id ORDER BY semester_id) AS onceki_agno,
       agno - LAG(agno) OVER (PARTITION BY student_id ORDER BY semester_id) AS degisim
FROM kumulatif
ORDER BY semester_id;

-- ===========================================================================
-- Yönetici raporları (Ara Rapor 4.4)
-- ===========================================================================

-- R1. Bölüm bazlı öğrenci sayısı ve ortalama AGNO (aktif öğrenciler)
SELECT d.name AS bolum, COUNT(*) AS ogrenci, ROUND(AVG(s.gpa), 2) AS ort_agno
FROM Student s JOIN Department d ON d.dept_id = s.dept_id
WHERE s.status = 'ACTIVE'
GROUP BY d.dept_id, d.name
ORDER BY ogrenci DESC;

-- R2. Dönem bazlı ders doluluk oranları
--     Section.enrolled_count (kasıtlı denormalizasyon) sayesinde Enrollment
--     tablosu taranmadan hesaplanır.
SELECT m.year, m.term, COUNT(*) AS sube,
       SUM(s.enrolled_count) AS kayit, SUM(s.quota) AS kontenjan,
       ROUND(100 * SUM(s.enrolled_count) / SUM(s.quota), 1) AS doluluk_yuzde
FROM Section s JOIN Semester m ON m.semester_id = s.semester_id
GROUP BY m.semester_id, m.year, m.term
ORDER BY m.semester_id;

-- R3. Başarısızlık oranı en yüksek dersler (önceki dönem, en az 20 öğrenci)
SELECT c.code, c.name, COUNT(*) AS ogrenci,
       SUM(e.letter_grade IN ('FD', 'FF')) AS basarisiz,
       ROUND(100 * AVG(e.letter_grade IN ('FD', 'FF')), 1) AS basarisizlik_yuzde
FROM Enrollment e
JOIN Section s ON s.section_id = e.section_id
JOIN Course  c ON c.course_id  = s.course_id
WHERE s.semester_id = @prev_sem AND e.status = 'COMPLETED'
GROUP BY c.course_id, c.code, c.name
HAVING COUNT(*) >= 20
ORDER BY basarisizlik_yuzde DESC
LIMIT 10;

-- R4. Öğretim elemanı ders yükü raporu (güncel dönem)
SELECT p.first_name, p.last_name, i.title, d.name AS bolum,
       COUNT(s.section_id) AS sube, COALESCE(SUM(c.credits), 0) AS toplam_kredi,
       COALESCE(SUM(s.enrolled_count), 0) AS toplam_ogrenci
FROM Instructor i
JOIN Person p     ON p.person_id = i.person_id
JOIN Department d ON d.dept_id   = i.dept_id
LEFT JOIN Section s ON s.instructor_id = i.person_id AND s.semester_id = @sem_id
LEFT JOIN Course  c ON c.course_id = s.course_id
GROUP BY i.person_id, p.first_name, p.last_name, i.title, d.name
ORDER BY toplam_kredi DESC, sube DESC
LIMIT 20;

-- R5. En çok devamsızlık yapılan dersler (güncel dönem)
SELECT c.code, c.name, COUNT(*) AS yoklama,
       ROUND(100 * (1 - AVG(a.is_present)), 1) AS devamsizlik_yuzde
FROM Attendance a
JOIN Enrollment e ON e.enrollment_id = a.enrollment_id
JOIN Section    s ON s.section_id    = e.section_id
JOIN Course     c ON c.course_id     = s.course_id
WHERE s.semester_id = @sem_id
GROUP BY c.course_id, c.code, c.name
ORDER BY devamsizlik_yuzde DESC
LIMIT 10;

-- R6. Bir öğrencinin ders bazında devamsızlık durumu (Öğrenci menüsü)
--     Kural: devamsızlık %30'u aşarsa "DZ" (devamsızlıktan kalma) riski
SELECT c.code, c.name, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi,
       ROUND(100 * (1 - AVG(a.is_present)), 1) AS devamsizlik_yuzde,
       CASE WHEN AVG(a.is_present) < 0.7 THEN 'RISKLI' ELSE 'NORMAL' END AS durum
FROM Enrollment e
JOIN Section    s ON s.section_id    = e.section_id
JOIN Course     c ON c.course_id     = s.course_id
JOIN Attendance a ON a.enrollment_id = e.enrollment_id
WHERE e.student_id = @student_id AND s.semester_id = @sem_id
GROUP BY c.course_id, c.code, c.name;
