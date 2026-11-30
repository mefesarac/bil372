# İndeks ve Sorgu Optimizasyonu Ölçümleri

Sunucu: `11.8.8-MariaDB` — her süre, 1 ısınma turundan sonra 5 tekrarın medyanıdır.
Tablo boyutları: Student 20,000, Section 5,000, Enrollment 321,390, Attendance 1,239,889

| # | Senaryo | Varyant | Plan (tablo:erişim/indeks/~satır) | Süre (ms) | Hızlanma |
|---|---|---|---|---:|---:|
| S1 | Transkript (Öğrenci menüsü) | indekssiz | `m:index/year/~13, s:ref/idx_section_sem_course/~384, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~71` | 199.38 | ×1.0 |
| S1 | Transkript (Öğrenci menüsü) | indeksli | `e:ref/student_id/~42, s:eq_ref/PRIMARY/~1, c:eq_ref/PRIMARY/~1, m:eq_ref/PRIMARY/~1` | 0.38 | ×519.5 |
| S2 | Şube öğrenci listesi (Öğretim elemanı menüsü) | indekssiz | `x:index/student_no/~20304, e:eq_ref/student_id/~1, p:eq_ref/PRIMARY/~1` | 13.75 | ×1.0 |
| S2 | Şube öğrenci listesi (Öğretim elemanı menüsü) | indeksli | `e:range/idx_enroll_section_status/~145, x:eq_ref/PRIMARY/~1, p:eq_ref/PRIMARY/~1` | 0.65 | ×21.2 |
| S3 | Açık şubeleri listeleme (Ders kayıt ekranı) | indekssiz | `c:ALL/-/~3000, s:ref/course_id/~1` | 2.74 | ×1.0 |
| S3 | Açık şubeleri listeleme (Ders kayıt ekranı) | indeksli | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1` | 1.25 | ×2.2 |
| S4 | Ders kodu ile arama | indekssiz | `Course:ALL/-/~3000` | 0.39 | ×1.0 |
| S4 | Ders kodu ile arama | indeksli | `Course:const/code/~1` | 0.06 | ×6.8 |
| S5 | Öğrencinin devamsızlık durumu | indekssiz | `a:ALL/-/~1237280, e:eq_ref/PRIMARY/~1, s:eq_ref/PRIMARY/~1` | 209.21 | ×1.0 |
| S5 | Öğrencinin devamsızlık durumu | UNIQUE(enrollment_id, att_date) | `e:ref/student_id/~42, s:eq_ref/PRIMARY/~1, a:ref/enrollment_id/~12` | 0.24 | ×867.6 |
| S5 | Öğrencinin devamsızlık durumu | kapsayan (enrollment_id, is_present) | `e:ref/student_id/~42, s:eq_ref/PRIMARY/~1, a:ref/idx_att_enroll_present/~12` | 0.16 | ×1314.7 |
| S6 | En çok devamsızlık yapılan dersler (Rapor R5) | UNIQUE(enrollment_id, att_date) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~71, a:ref/enrollment_id/~12` | 271.97 | ×1.0 |
| S6 | En çok devamsızlık yapılan dersler (Rapor R5) | kapsayan (enrollment_id, is_present) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~71, a:ref/idx_att_enroll_present/~12` | 134.43 | ×2.0 |
| S7 | Başarısızlık oranı en yüksek dersler (Rapor R3) | indekssiz | `e:ALL/-/~321641, s:eq_ref/PRIMARY/~1, c:eq_ref/PRIMARY/~1` | 68.10 | ×1.0 |
| S7 | Başarısızlık oranı en yüksek dersler (Rapor R3) | kapsayan (section_id, status, letter_grade) | `s:ref/idx_section_sem_course/~490, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~23` | 15.40 | ×4.4 |
| S8 | Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1) | indekssiz | `s:ALL/-/~20304, d:eq_ref/PRIMARY/~1` | 11.52 | ×1.0 |
| S8 | Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1) | kapsayan | `d:index/name/~36, s:ref/idx_student_dept_status_gpa/~141` | 5.98 | ×1.9 |
| S9 | Derslerim (Öğretim elemanı menüsü) | indekssiz | `s:ALL/-/~5000, c:eq_ref/PRIMARY/~1` | 0.59 | ×1.0 |
| S9 | Derslerim (Öğretim elemanı menüsü) | yalnız (semester_id, course_id) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1` | 0.35 | ×1.7 |
| S9 | Derslerim (Öğretim elemanı menüsü) | bileşik (instructor_id, semester_id) | `s:ref/idx_section_instr_sem/~6, c:eq_ref/PRIMARY/~1` | 0.13 | ×4.4 |
| S10 | Kullanıcı arama (Yönetici menüsü) | indekssiz | `Person:ALL/-/~21085` | 3.03 | ×1.0 |
| S10 | Kullanıcı arama (Yönetici menüsü) | indeksli | `Person:range/idx_person_name/~704` | 0.20 | ×14.9 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | ilişkili alt sorgu, indekssiz | `s:ALL/-/~20304, s2:ALL/-/~20304` | 73.61 | ×1.0 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | ilişkili alt sorgu | `s:ALL/-/~20304, s2:ref/idx_student_dept_status_gpa/~564` | 9.60 | ×7.7 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | türetilmiş tablo (JOIN) | `s:ALL/-/~20304, <derived2>:ref/key0/~3, Student:index/idx_student_dept_status_gpa/~20304` | 10.30 | ×7.1 |
| S12 | Dönem bazlı doluluk (Rapor R2) | Enrollment'tan say | `m:index/year/~13, s:ref/idx_section_sem_course/~384, e:ref/idx_enroll_section_status/~71` | 70.98 | ×1.0 |
| S12 | Dönem bazlı doluluk (Rapor R2) | enrolled_count kullan | `m:index/year/~13, s:ref/idx_section_sem_course/~384` | 3.66 | ×19.4 |

## Ayrıntılı planlar

### S1. Transkript (Öğrenci menüsü)

Enrollment(student_id,...) — UNIQUE(student_id, section_id) sol öneki

**indekssiz** — 199.38 ms, 42 sonuç satırı

```sql
SELECT c.code, c.name, c.credits, m.year, m.term, e.midterm, e.final, e.letter_grade FROM Enrollment e IGNORE INDEX (`student_id`) JOIN Section s ON s.section_id = e.section_id JOIN Course c ON c.course_id = s.course_id JOIN Semester m ON m.semester_id = s.semester_id WHERE e.student_id = 5041 ORDER BY m.semester_id, c.code
```

```
table=m | type=index | key=year | rows=13 | r_rows=13.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=s | type=ref | key=idx_section_sem_course | rows=384 | r_rows=384.62 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=e | type=ref | key=idx_enroll_section_status | rows=71 | r_rows=64.28 | filtered=100.0 | r_filtered=0.01 | Extra=Using where
```

**indeksli** — 0.38 ms, 42 sonuç satırı

```sql
SELECT c.code, c.name, c.credits, m.year, m.term, e.midterm, e.final, e.letter_grade FROM Enrollment e  JOIN Section s ON s.section_id = e.section_id JOIN Course c ON c.course_id = s.course_id JOIN Semester m ON m.semester_id = s.semester_id WHERE e.student_id = 5041 ORDER BY m.semester_id, c.code
```

```
table=e | type=ref | key=student_id | rows=42 | r_rows=42.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using temporary; Using filesort
table=s | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=m | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

### S2. Şube öğrenci listesi (Öğretim elemanı menüsü)

Enrollment(section_id, status, letter_grade)

**indekssiz** — 13.75 ms, 145 sonuç satırı

```sql
SELECT x.student_no, p.first_name, p.last_name, e.status FROM Enrollment e IGNORE INDEX (`idx_enroll_section_status`) JOIN Student x ON x.person_id = e.student_id JOIN Person p ON p.person_id = x.person_id WHERE e.section_id = 4939 AND e.status IN ('PENDING','APPROVED') ORDER BY p.last_name
```

```
table=x | type=index | key=student_no | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=e | type=eq_ref | key=student_id | rows=1 | r_rows=0.01 | filtered=100.0 | r_filtered=98.64 | Extra=Using where
table=p | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**indeksli** — 0.65 ms, 145 sonuç satırı

```sql
SELECT x.student_no, p.first_name, p.last_name, e.status FROM Enrollment e  JOIN Student x ON x.person_id = e.student_id JOIN Person p ON p.person_id = x.person_id WHERE e.section_id = 4939 AND e.status IN ('PENDING','APPROVED') ORDER BY p.last_name
```

```
table=e | type=range | key=idx_enroll_section_status | rows=145 | r_rows=145.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index condition; Using temporary; Using filesort
table=x | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=p | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

### S3. Açık şubeleri listeleme (Ders kayıt ekranı)

Section(semester_id, course_id) — idx_section_sem_course

**indekssiz** — 2.74 ms, 491 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.quota, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_sem_course`) JOIN Course c ON c.course_id = s.course_id WHERE s.semester_id = 13 AND s.enrolled_count < s.quota ORDER BY c.code
```

```
table=c | type=ALL | key=None | rows=3000 | r_rows=3000.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using filesort
table=s | type=ref | key=course_id | rows=1 | r_rows=0.16 | filtered=100.0 | r_filtered=100.0 | Extra=Using where
```

**indeksli** — 1.25 ms, 491 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.quota, s.enrolled_count FROM Section s  JOIN Course c ON c.course_id = s.course_id WHERE s.semester_id = 13 AND s.enrolled_count < s.quota ORDER BY c.code
```

```
table=s | type=ref | key=idx_section_sem_course | rows=491 | r_rows=491.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using temporary; Using filesort
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

### S4. Ders kodu ile arama

Course(code) — UNIQUE(code)

**indekssiz** — 0.39 ms, 1 sonuç satırı

```sql
SELECT course_id, name, credits FROM Course IGNORE INDEX (`code`) WHERE code = 'INS485'
```

```
table=Course | type=ALL | key=None | rows=3000 | r_rows=3000.00 | filtered=100.0 | r_filtered=0.03 | Extra=Using where
```

**indeksli** — 0.06 ms, 1 sonuç satırı

```sql
SELECT course_id, name, credits FROM Course  WHERE code = 'INS485'
```

```
table=Course | type=const | key=code | rows=1 | r_rows=None | filtered=100.0 | r_filtered=None | Extra=
```

### S5. Öğrencinin devamsızlık durumu

Attendance(enrollment_id, ...) — 1,2M satırlık tabloda arama

**indekssiz** — 209.21 ms, 5 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a IGNORE INDEX (`enrollment_id`, `idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 5041 AND s.semester_id = 13 GROUP BY s.section_id
```

```
table=a | type=ALL | key=None | rows=1237280 | r_rows=1239889.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using temporary; Using filesort
table=e | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=0.01 | r_filtered=0.02 | Extra=Using where
table=s | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=9.82 | r_filtered=22.22 | Extra=Using where
```

**UNIQUE(enrollment_id, att_date)** — 0.24 ms, 5 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a IGNORE INDEX (`idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 5041 AND s.semester_id = 13 GROUP BY s.section_id
```

```
table=e | type=ref | key=student_id | rows=42 | r_rows=42.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using index
table=s | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=9.82 | r_filtered=14.29 | Extra=Using where
table=a | type=ref | key=enrollment_id | rows=12 | r_rows=8.33 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**kapsayan (enrollment_id, is_present)** — 0.16 ms, 5 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a  ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 5041 AND s.semester_id = 13 GROUP BY s.section_id
```

```
table=e | type=ref | key=student_id | rows=42 | r_rows=42.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using index
table=s | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=9.82 | r_filtered=14.29 | Extra=Using where
table=a | type=ref | key=idx_att_enroll_present | rows=12 | r_rows=8.33 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
```

### S6. En çok devamsızlık yapılan dersler (Rapor R5)

Kapsayan indeks: tabloya dönmeden yalnızca indeksten okuma

**UNIQUE(enrollment_id, att_date)** — 271.97 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS yoklama, ROUND(100 * (1 - AVG(a.is_present)), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e ON e.section_id = s.section_id JOIN Attendance a IGNORE INDEX (`idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE s.semester_id = 13 GROUP BY c.course_id, c.code ORDER BY yuzde DESC LIMIT 10
```

```
table=s | type=ref | key=idx_section_sem_course | rows=491 | r_rows=491.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=e | type=ref | key=idx_enroll_section_status | rows=71 | r_rows=69.86 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
table=a | type=ref | key=enrollment_id | rows=12 | r_rows=8.22 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**kapsayan (enrollment_id, is_present)** — 134.43 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS yoklama, ROUND(100 * (1 - AVG(a.is_present)), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e ON e.section_id = s.section_id JOIN Attendance a  ON a.enrollment_id = e.enrollment_id WHERE s.semester_id = 13 GROUP BY c.course_id, c.code ORDER BY yuzde DESC LIMIT 10
```

```
table=s | type=ref | key=idx_section_sem_course | rows=491 | r_rows=491.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=e | type=ref | key=idx_enroll_section_status | rows=71 | r_rows=69.86 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
table=a | type=ref | key=idx_att_enroll_present | rows=12 | r_rows=8.22 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
```

### S7. Başarısızlık oranı en yüksek dersler (Rapor R3)

Enrollment(section_id, status, letter_grade)

**indekssiz** — 68.10 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS n, ROUND(100 * AVG(e.letter_grade IN ('FD','FF')), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e IGNORE INDEX (`idx_enroll_section_status`) ON e.section_id = s.section_id WHERE s.semester_id = 11 AND e.status = 'COMPLETED' GROUP BY c.course_id, c.code HAVING COUNT(*) >= 20 ORDER BY yuzde DESC LIMIT 10
```

```
table=e | type=ALL | key=None | rows=321641 | r_rows=321390.00 | filtered=100.0 | r_filtered=84.84 | Extra=Using where; Using temporary; Using filesort
table=s | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=9.8 | r_filtered=11.73 | Extra=Using where
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**kapsayan (section_id, status, letter_grade)** — 15.40 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS n, ROUND(100 * AVG(e.letter_grade IN ('FD','FF')), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e  ON e.section_id = s.section_id WHERE s.semester_id = 11 AND e.status = 'COMPLETED' GROUP BY c.course_id, c.code HAVING COUNT(*) >= 20 ORDER BY yuzde DESC LIMIT 10
```

```
table=s | type=ref | key=idx_section_sem_course | rows=490 | r_rows=490.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=e | type=ref | key=idx_enroll_section_status | rows=23 | r_rows=65.30 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using index
```

### S8. Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1)

Student(dept_id, status, gpa) kapsayan indeks

**indekssiz** — 11.52 ms, 36 sonuç satırı

```sql
SELECT d.name, COUNT(*) AS n, ROUND(AVG(s.gpa), 2) AS ort FROM Student s IGNORE INDEX (`idx_student_dept_status_gpa`) JOIN Department d ON d.dept_id = s.dept_id WHERE s.status = 'ACTIVE' GROUP BY d.dept_id, d.name ORDER BY n DESC
```

```
table=s | type=ALL | key=None | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=47.83 | Extra=Using where; Using temporary; Using filesort
table=d | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**kapsayan** — 5.98 ms, 36 sonuç satırı

```sql
SELECT d.name, COUNT(*) AS n, ROUND(AVG(s.gpa), 2) AS ort FROM Student s  JOIN Department d ON d.dept_id = s.dept_id WHERE s.status = 'ACTIVE' GROUP BY d.dept_id, d.name ORDER BY n DESC
```

```
table=d | type=index | key=name | rows=36 | r_rows=36.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=s | type=ref | key=idx_student_dept_status_gpa | rows=141 | r_rows=265.69 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using index
```

### S9. Derslerim (Öğretim elemanı menüsü)

Section(instructor_id, semester_id)

**indekssiz** — 0.59 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_instr_sem`, `idx_section_sem_course`) JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
table=s | type=ALL | key=None | rows=5000 | r_rows=5000.00 | filtered=100.0 | r_filtered=0.12 | Extra=Using where
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**yalnız (semester_id, course_id)** — 0.35 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_instr_sem`) JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
table=s | type=ref | key=idx_section_sem_course | rows=491 | r_rows=491.00 | filtered=100.0 | r_filtered=1.22 | Extra=Using where
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

**bileşik (instructor_id, semester_id)** — 0.13 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s  JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
table=s | type=ref | key=idx_section_instr_sem | rows=6 | r_rows=6.00 | filtered=100.0 | r_filtered=100.0 | Extra=
table=c | type=eq_ref | key=PRIMARY | rows=1 | r_rows=1.00 | filtered=100.0 | r_filtered=100.0 | Extra=
```

### S10. Kullanıcı arama (Yönetici menüsü)

Person(last_name, first_name)

**indekssiz** — 3.03 ms, 50 sonuç satırı

```sql
SELECT person_id, first_name, last_name, email FROM Person IGNORE INDEX (`idx_person_name`) WHERE last_name LIKE 'Yıl%' ORDER BY last_name, first_name LIMIT 50
```

```
table=Person | type=ALL | key=None | rows=21085 | r_rows=50.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using where; Using filesort
```

**indeksli** — 0.20 ms, 50 sonuç satırı

```sql
SELECT person_id, first_name, last_name, email FROM Person  WHERE last_name LIKE 'Yıl%' ORDER BY last_name, first_name LIMIT 50
```

```
table=Person | type=range | key=idx_person_name | rows=704 | r_rows=50.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index condition
```

### S11. Bölüm ortalamasının üzerindeki öğrenciler (Demo D3)

İlişkili alt sorgu ve türetilmiş tablo (aynı sonuç)

**ilişkili alt sorgu, indekssiz** — 73.61 ms, 3643 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s WHERE s.status = 'ACTIVE' AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 IGNORE INDEX (`idx_student_dept_status_gpa`) WHERE s2.dept_id = s.dept_id)
```

```
table=s | type=ALL | key=None | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=18.21 | Extra=Using where
table=s2 | type=ALL | key=None | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=2.78 | Extra=Using where
```

**ilişkili alt sorgu** — 9.60 ms, 3643 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s WHERE s.status = 'ACTIVE' AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 WHERE s2.dept_id = s.dept_id)
```

```
table=s | type=ALL | key=None | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=18.21 | Extra=Using where
table=s2 | type=ref | key=idx_student_dept_status_gpa | rows=564 | r_rows=555.56 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
```

**türetilmiş tablo (JOIN)** — 10.30 ms, 3643 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s JOIN (SELECT dept_id, AVG(gpa) AS ort FROM Student GROUP BY dept_id) da ON da.dept_id = s.dept_id WHERE s.status = 'ACTIVE' AND s.gpa > da.ort
```

```
table=s | type=ALL | key=None | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=47.83 | Extra=Using where
table=<derived2> | type=ref | key=key0 | rows=3 | r_rows=1.00 | filtered=100.0 | r_filtered=38.09 | Extra=Using where
table=Student | type=index | key=idx_student_dept_status_gpa | rows=20304 | r_rows=20000.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
```

### S12. Dönem bazlı doluluk (Rapor R2)

Kasıtlı denormalizasyon: Section.enrolled_count ve COUNT(Enrollment)

**Enrollment'tan say** — 70.98 ms, 13 sonuç satırı

```sql
SELECT m.year, m.term, COUNT(DISTINCT s.section_id) AS sube, COUNT(e.enrollment_id) AS kayit FROM Section s JOIN Semester m ON m.semester_id = s.semester_id LEFT JOIN Enrollment e ON e.section_id = s.section_id AND e.status IN ('PENDING','APPROVED','COMPLETED') GROUP BY m.semester_id, m.year, m.term
```

```
table=m | type=index | key=year | rows=13 | r_rows=13.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using filesort
table=s | type=ref | key=idx_section_sem_course | rows=384 | r_rows=384.62 | filtered=100.0 | r_filtered=100.0 | Extra=Using index
table=e | type=ref | key=idx_enroll_section_status | rows=71 | r_rows=64.28 | filtered=100.0 | r_filtered=94.99 | Extra=Using where; Using index
```

**enrolled_count kullan** — 3.66 ms, 13 sonuç satırı

```sql
SELECT m.year, m.term, COUNT(*) AS sube, SUM(s.enrolled_count) AS kayit FROM Section s JOIN Semester m ON m.semester_id = s.semester_id GROUP BY m.semester_id, m.year, m.term
```

```
table=m | type=index | key=year | rows=13 | r_rows=13.00 | filtered=100.0 | r_filtered=100.0 | Extra=Using index; Using temporary; Using filesort
table=s | type=ref | key=idx_section_sem_course | rows=384 | r_rows=384.62 | filtered=100.0 | r_filtered=100.0 | Extra=
```

