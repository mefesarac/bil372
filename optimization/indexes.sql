-- ===========================================================================
-- UBS indeks tasarımı (Ara Rapor 3.5'in gözden geçirilmiş hali)
--
-- Veri yüklendikten SONRA çalıştırılır (indeksi boş tabloya kurup sonra
-- 1M+ satır yüklemek, yüklemeden sonra tek seferde kurmaktan yavaştır):
--   mysql -u root -p ubs < optimization/indexes.sql
--
-- Geri almak için dosyanın sonundaki DROP INDEX satırları kullanılabilir.
-- ===========================================================================
--
-- 1) Ara Rapor 3.5'teki planlanan indekslerin durumu
-- ---------------------------------------------------------------------------
-- InnoDB'de bir bileşik indeksin en soldaki sütun(lar)ı ayrı bir indeks gibi
-- kullanılabilir (leftmost prefix) ve her UNIQUE kısıt zaten bir indekstir.
-- Ayrıca InnoDB, indeksi olmayan her FOREIGN KEY sütunu için otomatik indeks açar.
-- Bu yüzden planlanan indekslerin bir kısmı mevcut şemada zaten vardır;
-- tekrar oluşturmak yalnızca yazma maliyetini ve disk kullanımını artırır.
--
--  Planlanan                Durum
--  -----------------------  ------------------------------------------------
--  idx_enroll_student       GEREKSİZ: UNIQUE(student_id, section_id) aynı işi görür
--  idx_enroll_section       Şemada var. Aşağıda kapsayan (covering) sürümüyle değiştirildi
--  idx_section_sem_course   Şemada var, korunuyor
--  idx_student_dept         FK için otomatik indeks zaten var. Aşağıda rapor
--                           sorgusunu kapsayan bileşik sürümü eklendi
--  idx_att_enroll_date      GEREKSİZ: UNIQUE(enrollment_id, att_date) aynı işi görür
--  idx_course_code          GEREKSİZ: UNIQUE(code) aynı işi görür
--
-- 2) Eklenen indeksler ve gerekçeleri
-- ---------------------------------------------------------------------------
-- Ölçümler için: python3 optimization/benchmark.py  (sonuçlar optimization/RESULTS.md)

-- (a) Devamsızlık hesabı: SUM(is_present) / COUNT(*) için Attendance tablosunun
--     satırlarına hiç gitmeden yalnızca indeksten okunur (covering index).
--     UNIQUE(enrollment_id, att_date) is_present'ı içermediği için her satırda
--     birincil anahtar üzerinden tabloya tekrar erişmek gerekiyordu.
CREATE INDEX idx_att_enroll_present ON Attendance (enrollment_id, is_present);

-- (b) Şube listesi, doluluk ve başarısızlık oranı raporları: section_id ile
--     aranıp status / letter_grade'e bakılır. idx_enroll_section(section_id)'ın
--     yerine geçer (aynı sol önek), bu yüzden eskisi kaldırılır.
CREATE INDEX idx_enroll_section_status ON Enrollment (section_id, status, letter_grade);
DROP INDEX idx_enroll_section ON Enrollment;

-- (c) "Bölüm bazlı öğrenci sayısı ve ortalama AGNO" raporu ile bölüm ortalaması
--     alt sorgusu. dept_id FK'sının otomatik indeksinin yerini alır (MySQL,
--     FK'yi karşılayan yeni bir indeks eklenince otomatik olanı kendisi kaldırır).
CREATE INDEX idx_student_dept_status_gpa ON Student (dept_id, status, gpa);

-- (d) Öğretim elemanı menüsü "Derslerim" ve ders yükü raporu:
--     WHERE instructor_id = ? AND semester_id = ?
--     instructor_id FK'sının otomatik indeksinin yerini alır.
CREATE INDEX idx_section_instr_sem ON Section (instructor_id, semester_id);

-- (e) Yönetici kullanıcı arama ekranı: soyad (+ad) ile önek araması.
CREATE INDEX idx_person_name ON Person (last_name, first_name);

-- Yeni indekslerin istatistiklerini güncelle
ANALYZE TABLE Attendance, Enrollment, Student, Section, Person;

-- ---------------------------------------------------------------------------
-- Geri alma (gerekirse):
--   CREATE INDEX idx_enroll_section ON Enrollment (section_id);
--   DROP INDEX idx_enroll_section_status ON Enrollment;
--   DROP INDEX idx_att_enroll_present   ON Attendance;
--   DROP INDEX idx_student_dept_status_gpa ON Student;   -- (FK indeksi otomatik geri gelir*)
--   DROP INDEX idx_section_instr_sem    ON Section;      -- (*)
--   DROP INDEX idx_person_name          ON Person;
-- (*) FK'yi karşılayan tek indeks düşürülemez; önce ALTER TABLE ... ADD INDEX (dept_id)
--     veya ADD INDEX (instructor_id) ile tek sütunlu indeksi geri ekleyin.
