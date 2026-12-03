# İndeks ve Sorgu Optimizasyonu Ölçümleri

Sunucu: `8.4.11` — her süre, 1 ısınma turundan sonra 5 tekrarın medyanıdır.
Tablo boyutları: Student 20,000, Section 5,000, Enrollment 323,097, Attendance 1,239,362

| # | Senaryo | Varyant | Plan (tablo:erişim/indeks/~satır) | Süre (ms) | Hızlanma |
|---|---|---|---|---:|---:|
| S1 | Transkript (Öğrenci menüsü) | indekssiz | `e:ALL/-/~319333, s:eq_ref/PRIMARY/~1, m:eq_ref/PRIMARY/~1, c:eq_ref/PRIMARY/~1` | 49.69 | ×1.0 |
| S1 | Transkript (Öğrenci menüsü) | indeksli | `e:ref/student_id/~40, s:eq_ref/PRIMARY/~1, m:eq_ref/PRIMARY/~1, c:eq_ref/PRIMARY/~1` | 0.36 | ×136.6 |
| S2 | Şube öğrenci listesi (Öğretim elemanı menüsü) | indekssiz | `p:index/idx_person_name/~19820, x:eq_ref/PRIMARY/~1, e:eq_ref/student_id/~1` | 41.18 | ×1.0 |
| S2 | Şube öğrenci listesi (Öğretim elemanı menüsü) | indeksli | `e:range/idx_enroll_section_status/~142, x:eq_ref/PRIMARY/~1, p:eq_ref/PRIMARY/~1` | 0.98 | ×42.1 |
| S3 | Açık şubeleri listeleme (Ders kayıt ekranı) | indekssiz | `s:ALL/-/~5000, c:eq_ref/PRIMARY/~1` | 1.97 | ×1.0 |
| S3 | Açık şubeleri listeleme (Ders kayıt ekranı) | indeksli | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1` | 1.70 | ×1.2 |
| S4 | Ders kodu ile arama | indekssiz | `Course:ALL/-/~3000` | 0.46 | ×1.0 |
| S4 | Ders kodu ile arama | indeksli | `Course:const/code/~1` | 0.07 | ×6.6 |
| S5 | Öğrencinin devamsızlık durumu | indekssiz | `e:ref/student_id/~40, s:eq_ref/PRIMARY/~1, a:ALL/-/~1236840` | 237.48 | ×1.0 |
| S5 | Öğrencinin devamsızlık durumu | UNIQUE(enrollment_id, att_date) | `e:ref/student_id/~40, s:eq_ref/PRIMARY/~1, a:ref/enrollment_id/~11` | 0.33 | ×711.2 |
| S5 | Öğrencinin devamsızlık durumu | kapsayan (enrollment_id, is_present) | `e:ref/student_id/~40, s:eq_ref/PRIMARY/~1, a:ref/idx_att_enroll_present/~12` | 0.21 | ×1152.2 |
| S6 | En çok devamsızlık yapılan dersler (Rapor R5) | UNIQUE(enrollment_id, att_date) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~70, a:ref/enrollment_id/~11` | 360.48 | ×1.0 |
| S6 | En çok devamsızlık yapılan dersler (Rapor R5) | kapsayan (enrollment_id, is_present) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~70, a:ref/idx_att_enroll_present/~12` | 159.88 | ×2.3 |
| S7 | Başarısızlık oranı en yüksek dersler (Rapor R3) | indekssiz | `e:ALL/-/~319333, s:eq_ref/PRIMARY/~1, c:eq_ref/PRIMARY/~1` | 86.65 | ×1.0 |
| S7 | Başarısızlık oranı en yüksek dersler (Rapor R3) | kapsayan (section_id, status, letter_grade) | `s:ref/idx_section_sem_course/~490, c:eq_ref/PRIMARY/~1, e:ref/idx_enroll_section_status/~26` | 19.84 | ×4.4 |
| S8 | Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1) | indekssiz | `s:ALL/-/~19634, d:eq_ref/PRIMARY/~1` | 11.75 | ×1.0 |
| S8 | Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1) | kapsayan | `d:index/name/~36, s:ref/idx_student_dept_status_gpa/~136` | 5.15 | ×2.3 |
| S9 | Derslerim (Öğretim elemanı menüsü) | indekssiz | `s:ALL/-/~5000, c:eq_ref/PRIMARY/~1` | 0.87 | ×1.0 |
| S9 | Derslerim (Öğretim elemanı menüsü) | yalnız (semester_id, course_id) | `s:ref/idx_section_sem_course/~491, c:eq_ref/PRIMARY/~1` | 0.49 | ×1.8 |
| S9 | Derslerim (Öğretim elemanı menüsü) | bileşik (instructor_id, semester_id) | `s:ref/idx_section_instr_sem/~6, c:eq_ref/PRIMARY/~1` | 0.21 | ×4.2 |
| S10 | Kullanıcı arama (Yönetici menüsü) | indekssiz | `Person:ALL/-/~19820` | 3.49 | ×1.0 |
| S10 | Kullanıcı arama (Yönetici menüsü) | indeksli | `Person:range/idx_person_name/~704` | 0.25 | ×14.0 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | ilişkili alt sorgu, indekssiz | `s:ALL/-/~19634, s2:ALL/-/~19634` | 12987.77 | ×1.0 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | ilişkili alt sorgu | `s:ALL/-/~19634, s2:ref/idx_student_dept_status_gpa/~545` | 516.44 | ×25.1 |
| S11 | Bölüm ortalamasının üzerindeki öğrenciler (Demo D3) | türetilmiş tablo (JOIN) | `s:ALL/-/~19634, <derived2>:ref/<auto_key0>/~196, Student:index/idx_student_dept_status_gpa/~19634` | 8.33 | ×1560.0 |
| S12 | Dönem bazlı doluluk (Rapor R2) | Enrollment'tan say | `m:index/year/~13, s:ref/idx_section_sem_course/~384, e:ref/idx_enroll_section_status/~70` | 89.38 | ×1.0 |
| S12 | Dönem bazlı doluluk (Rapor R2) | enrolled_count kullan | `m:index/year/~13, s:ref/idx_section_sem_course/~384` | 4.46 | ×20.1 |

## Ayrıntılı planlar

### S1. Transkript (Öğrenci menüsü)

Enrollment(student_id,...) — UNIQUE(student_id, section_id) sol öneki

**indekssiz** — 49.69 ms, 40 sonuç satırı

```sql
SELECT c.code, c.name, c.credits, m.year, m.term, e.midterm, e.final, e.letter_grade FROM Enrollment e IGNORE INDEX (`student_id`) JOIN Section s ON s.section_id = e.section_id JOIN Course c ON c.course_id = s.course_id JOIN Semester m ON m.semester_id = s.semester_id WHERE e.student_id = 1692 ORDER BY m.semester_id, c.code
```

```
-> Sort: m.semester_id, c.`code`  (actual time=59.5..59.5 rows=40 loops=1)
    -> Stream results  (cost=32295 rows=15.7) (actual time=15.3..59.5 rows=40 loops=1)
        -> Nested loop inner join  (cost=32295 rows=15.7) (actual time=15.3..59.5 rows=40 loops=1)
            -> Nested loop inner join  (cost=32289 rows=15.7) (actual time=15.3..59.4 rows=40 loops=1)
                -> Nested loop inner join  (cost=32284 rows=15.7) (actual time=15.3..59.4 rows=40 loops=1)
                    -> Filter: (e.student_id = 1692)  (cost=32278 rows=15.7) (actual time=15.3..59.3 rows=40 loops=1)
                        -> Table scan on e  (cost=32278 rows=319333) (actual time=0.173..50.9 rows=323097 loops=1)
                    -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.256 rows=1) (actual time=0.00199..0.00201 rows=1 loops=40)
                -> Single-row index lookup on m using PRIMARY (semester_id=s.semester_id)  (cost=0.256 rows=1) (actual time=440e-6..455e-6 rows=1 loops=40)
            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.256 rows=1) (actual time=0.0013..0.00131 rows=1 loops=40)

```

**indeksli** — 0.36 ms, 40 sonuç satırı

```sql
SELECT c.code, c.name, c.credits, m.year, m.term, e.midterm, e.final, e.letter_grade FROM Enrollment e  JOIN Section s ON s.section_id = e.section_id JOIN Course c ON c.course_id = s.course_id JOIN Semester m ON m.semester_id = s.semester_id WHERE e.student_id = 1692 ORDER BY m.semester_id, c.code
```

```
-> Sort: m.semester_id, c.`code`  (actual time=0.148..0.151 rows=40 loops=1)
    -> Stream results  (cost=56 rows=40) (actual time=0.0443..0.136 rows=40 loops=1)
        -> Nested loop inner join  (cost=56 rows=40) (actual time=0.0428..0.123 rows=40 loops=1)
            -> Nested loop inner join  (cost=42 rows=40) (actual time=0.0414..0.0892 rows=40 loops=1)
                -> Nested loop inner join  (cost=28 rows=40) (actual time=0.04..0.0777 rows=40 loops=1)
                    -> Index lookup on e using student_id (student_id=1692)  (cost=14 rows=40) (actual time=0.038..0.0425 rows=40 loops=1)
                    -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.253 rows=1) (actual time=758e-6..780e-6 rows=1 loops=40)
                -> Single-row index lookup on m using PRIMARY (semester_id=s.semester_id)  (cost=0.253 rows=1) (actual time=185e-6..195e-6 rows=1 loops=40)
            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.253 rows=1) (actual time=718e-6..738e-6 rows=1 loops=40)

```

### S2. Şube öğrenci listesi (Öğretim elemanı menüsü)

Enrollment(section_id, status, letter_grade)

**indekssiz** — 41.18 ms, 142 sonuç satırı

```sql
SELECT x.student_no, p.first_name, p.last_name, e.status FROM Enrollment e IGNORE INDEX (`idx_enroll_section_status`) JOIN Student x ON x.person_id = e.student_id JOIN Person p ON p.person_id = x.person_id WHERE e.section_id = 4670 AND e.status IN ('PENDING','APPROVED') ORDER BY p.last_name
```

```
-> Nested loop inner join  (cost=15907 rows=3964) (actual time=0.278..40.4 rows=142 loops=1)
    -> Nested loop inner join  (cost=8970 rows=19820) (actual time=0.0343..20.2 rows=20000 loops=1)
        -> Covering index scan on p using idx_person_name  (cost=2033 rows=19820) (actual time=0.0288..3.06 rows=21003 loops=1)
        -> Single-row index lookup on x using PRIMARY (person_id=p.person_id)  (cost=0.25 rows=1) (actual time=716e-6..736e-6 rows=0.952 loops=21003)
    -> Filter: (e.`status` in ('PENDING','APPROVED'))  (cost=0.25 rows=0.2) (actual time=956e-6..956e-6 rows=0.0071 loops=20000)
        -> Single-row index lookup on e using student_id (student_id=p.person_id, section_id=4670)  (cost=0.25 rows=1) (actual time=895e-6..895e-6 rows=0.0072 loops=20000)

```

**indeksli** — 0.98 ms, 142 sonuç satırı

```sql
SELECT x.student_no, p.first_name, p.last_name, e.status FROM Enrollment e  JOIN Student x ON x.person_id = e.student_id JOIN Person p ON p.person_id = x.person_id WHERE e.section_id = 4670 AND e.status IN ('PENDING','APPROVED') ORDER BY p.last_name
```

```
-> Sort: p.last_name  (actual time=0.665..0.672 rows=142 loops=1)
    -> Stream results  (cost=173 rows=142) (actual time=0.0863..0.612 rows=142 loops=1)
        -> Nested loop inner join  (cost=173 rows=142) (actual time=0.0851..0.577 rows=142 loops=1)
            -> Nested loop inner join  (cost=114 rows=142) (actual time=0.0832..0.391 rows=142 loops=1)
                -> Index range scan on e using idx_enroll_section_status over (section_id = 4670 AND status = 'APPROVED') OR (section_id = 4670 AND status = 'PENDING'), with index condition: ((e.section_id = 4670) and (e.`status` in ('PENDING','APPROVED')))  (cost=64.4 rows=142) (actual time=0.0805..0.227 rows=142 loops=1)
                -> Single-row index lookup on x using PRIMARY (person_id=e.student_id)  (cost=0.251 rows=1) (actual time=0.00101..0.00102 rows=1 loops=142)
            -> Single-row index lookup on p using PRIMARY (person_id=e.student_id)  (cost=0.315 rows=1) (actual time=0.00119..0.00121 rows=1 loops=142)

```

### S3. Açık şubeleri listeleme (Ders kayıt ekranı)

Section(semester_id, course_id) — idx_section_sem_course

**indekssiz** — 1.97 ms, 491 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.quota, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_sem_course`) JOIN Course c ON c.course_id = s.course_id WHERE s.semester_id = 13 AND s.enrolled_count < s.quota ORDER BY c.code
```

```
-> Sort: c.`code`  (actual time=1.35..1.36 rows=491 loops=1)
    -> Stream results  (cost=549 rows=128) (actual time=0.679..1.23 rows=491 loops=1)
        -> Nested loop inner join  (cost=549 rows=128) (actual time=0.677..1.14 rows=491 loops=1)
            -> Filter: ((s.semester_id = 13) and (s.enrolled_count < s.quota))  (cost=504 rows=128) (actual time=0.673..0.765 rows=491 loops=1)
                -> Table scan on s  (cost=504 rows=5000) (actual time=0.0384..0.603 rows=5000 loops=1)
            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.251 rows=1) (actual time=674e-6..687e-6 rows=1 loops=491)

```

**indeksli** — 1.70 ms, 491 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.quota, s.enrolled_count FROM Section s  JOIN Course c ON c.course_id = s.course_id WHERE s.semester_id = 13 AND s.enrolled_count < s.quota ORDER BY c.code
```

```
-> Sort: c.`code`  (actual time=1.04..1.05 rows=491 loops=1)
    -> Stream results  (cost=84.9 rows=164) (actual time=0.236..0.929 rows=491 loops=1)
        -> Nested loop inner join  (cost=84.9 rows=164) (actual time=0.235..0.842 rows=491 loops=1)
            -> Filter: (s.enrolled_count < s.quota)  (cost=27.6 rows=164) (actual time=0.231..0.477 rows=491 loops=1)
                -> Index lookup on s using idx_section_sem_course (semester_id=13)  (cost=27.6 rows=491) (actual time=0.231..0.454 rows=491 loops=1)
            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.251 rows=1) (actual time=641e-6..657e-6 rows=1 loops=491)

```

### S4. Ders kodu ile arama

Course(code) — UNIQUE(code)

**indekssiz** — 0.46 ms, 1 sonuç satırı

```sql
SELECT course_id, name, credits FROM Course IGNORE INDEX (`code`) WHERE code = 'INS485'
```

```
-> Filter: (course.`code` = 'INS485')  (cost=304 rows=1) (actual time=0.0676..0.422 rows=1 loops=1)
    -> Table scan on Course  (cost=304 rows=3000) (actual time=0.0197..0.323 rows=3000 loops=1)

```

**indeksli** — 0.07 ms, 1 sonuç satırı

```sql
SELECT course_id, name, credits FROM Course  WHERE code = 'INS485'
```

```
-> Rows fetched before execution  (cost=0..0 rows=1) (actual time=100e-6..200e-6 rows=1 loops=1)

```

### S5. Öğrencinin devamsızlık durumu

Attendance(enrollment_id, ...) — 1,2M satırlık tabloda arama

**indekssiz** — 237.48 ms, 6 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a IGNORE INDEX (`enrollment_id`, `idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 1692 AND s.semester_id = 13 GROUP BY s.section_id
```

```
-> Table scan on <temporary>  (actual time=167..167 rows=6 loops=1)
    -> Aggregate using temporary table  (actual time=167..167 rows=6 loops=1)
        -> Inner hash join (a.enrollment_id = e.enrollment_id)  (cost=486562 rows=46.7) (actual time=137..166 rows=60 loops=1)
            -> Table scan on a  (cost=182 rows=1.24e+6) (actual time=0.656..111 rows=1.24e+6 loops=1)
            -> Hash
                -> Nested loop inner join  (cost=18.3 rows=3.93) (actual time=0.417..0.434 rows=7 loops=1)
                    -> Covering index lookup on e using student_id (student_id=1692)  (cost=4.26 rows=40) (actual time=0.28..0.291 rows=40 loops=1)
                    -> Filter: (s.semester_id = 13)  (cost=0.25 rows=0.0982) (actual time=0.00326..0.00328 rows=0.175 loops=40)
                        -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.25 rows=1) (actual time=0.00293..0.00299 rows=1 loops=40)

```

**UNIQUE(enrollment_id, att_date)** — 0.33 ms, 6 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a IGNORE INDEX (`idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 1692 AND s.semester_id = 13 GROUP BY s.section_id
```

```
-> Table scan on <temporary>  (actual time=0.131..0.131 rows=6 loops=1)
    -> Aggregate using temporary table  (actual time=0.13..0.13 rows=6 loops=1)
        -> Nested loop inner join  (cost=34.6 rows=46.7) (actual time=0.0555..0.116 rows=60 loops=1)
            -> Nested loop inner join  (cost=18.3 rows=3.93) (actual time=0.0355..0.0425 rows=7 loops=1)
                -> Covering index lookup on e using student_id (student_id=1692)  (cost=4.26 rows=40) (actual time=0.0044..0.0077 rows=40 loops=1)
                -> Filter: (s.semester_id = 13)  (cost=0.25 rows=0.0982) (actual time=777e-6..785e-6 rows=0.175 loops=40)
                    -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.25 rows=1) (actual time=658e-6..682e-6 rows=1 loops=40)
            -> Index lookup on a using enrollment_id (enrollment_id=e.enrollment_id)  (cost=3.27 rows=11.9) (actual time=0.00827..0.00884 rows=8.57 loops=7)

```

**kapsayan (enrollment_id, is_present)** — 0.21 ms, 6 sonuç satırı

```sql
SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi FROM Enrollment e JOIN Section s ON s.section_id = e.section_id JOIN Attendance a  ON a.enrollment_id = e.enrollment_id WHERE e.student_id = 1692 AND s.semester_id = 13 GROUP BY s.section_id
```

```
-> Table scan on <temporary>  (actual time=0.0777..0.0781 rows=6 loops=1)
    -> Aggregate using temporary table  (actual time=0.0773..0.0773 rows=6 loops=1)
        -> Nested loop inner join  (cost=27.2 rows=49.8) (actual time=0.0407..0.0632 rows=60 loops=1)
            -> Nested loop inner join  (cost=18.3 rows=3.93) (actual time=0.0359..0.0437 rows=7 loops=1)
                -> Covering index lookup on e using student_id (student_id=1692)  (cost=4.26 rows=40) (actual time=0.0044..0.0081 rows=40 loops=1)
                -> Filter: (s.semester_id = 13)  (cost=0.25 rows=0.0982) (actual time=805e-6..815e-6 rows=0.175 loops=40)
                    -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.25 rows=1) (actual time=692e-6..700e-6 rows=1 loops=40)
            -> Covering index lookup on a using idx_att_enroll_present (enrollment_id=e.enrollment_id)  (cost=1.34 rows=12.7) (actual time=0.00176..0.00234 rows=8.57 loops=7)

```

### S6. En çok devamsızlık yapılan dersler (Rapor R5)

Kapsayan indeks: tabloya dönmeden yalnızca indeksten okuma

**UNIQUE(enrollment_id, att_date)** — 360.48 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS yoklama, ROUND(100 * (1 - AVG(a.is_present)), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e ON e.section_id = s.section_id JOIN Attendance a IGNORE INDEX (`idx_att_enroll_present`) ON a.enrollment_id = e.enrollment_id WHERE s.semester_id = 13 GROUP BY c.course_id, c.code ORDER BY yuzde DESC LIMIT 10
```

```
-> Limit: 10 row(s)  (actual time=382..382 rows=10 loops=1)
    -> Sort: yuzde DESC, limit input to 10 row(s) per chunk  (actual time=382..382 rows=10 loops=1)
        -> Table scan on <temporary>  (actual time=382..382 rows=452 loops=1)
            -> Aggregate using temporary table  (actual time=382..382 rows=452 loops=1)
                -> Nested loop inner join  (cost=148625 rows=411990) (actual time=0.047..286 rows=283470 loops=1)
                    -> Nested loop inner join  (cost=4428 rows=34689) (actual time=0.0331..8.07 rows=34623 loops=1)
                        -> Nested loop inner join  (cost=222 rows=491) (actual time=0.028..0.891 rows=491 loops=1)
                            -> Covering index lookup on s using idx_section_sem_course (semester_id=13)  (cost=50.6 rows=491) (actual time=0.0237..0.102 rows=491 loops=1)
                            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.25 rows=1) (actual time=0.00146..0.00148 rows=1 loops=491)
                        -> Covering index lookup on e using idx_enroll_section_status (section_id=s.section_id)  (cost=1.52 rows=70.6) (actual time=0.00479..0.012 rows=70.5 loops=491)
                    -> Index lookup on a using enrollment_id (enrollment_id=e.enrollment_id)  (cost=2.97 rows=11.9) (actual time=0.0071..0.00768 rows=8.19 loops=34623)

```

**kapsayan (enrollment_id, is_present)** — 159.88 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS yoklama, ROUND(100 * (1 - AVG(a.is_present)), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e ON e.section_id = s.section_id JOIN Attendance a  ON a.enrollment_id = e.enrollment_id WHERE s.semester_id = 13 GROUP BY c.course_id, c.code ORDER BY yuzde DESC LIMIT 10
```

```
-> Limit: 10 row(s)  (actual time=178..178 rows=10 loops=1)
    -> Sort: yuzde DESC, limit input to 10 row(s) per chunk  (actual time=178..178 rows=10 loops=1)
        -> Table scan on <temporary>  (actual time=178..178 rows=452 loops=1)
            -> Aggregate using temporary table  (actual time=178..178 rows=452 loops=1)
                -> Nested loop inner join  (cost=83765 rows=440053) (actual time=0.072..85.1 rows=283470 loops=1)
                    -> Nested loop inner join  (cost=4428 rows=34689) (actual time=0.0648..7.28 rows=34623 loops=1)
                        -> Nested loop inner join  (cost=222 rows=491) (actual time=0.0541..0.648 rows=491 loops=1)
                            -> Covering index lookup on s using idx_section_sem_course (semester_id=13)  (cost=50.6 rows=491) (actual time=0.0474..0.117 rows=491 loops=1)
                            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.25 rows=1) (actual time=933e-6..953e-6 rows=1 loops=491)
                        -> Covering index lookup on e using idx_enroll_section_status (section_id=s.section_id)  (cost=1.52 rows=70.6) (actual time=0.00465..0.0109 rows=70.5 loops=491)
                    -> Covering index lookup on a using idx_att_enroll_present (enrollment_id=e.enrollment_id)  (cost=1.02 rows=12.7) (actual time=0.00133..0.0019 rows=8.19 loops=34623)

```

### S7. Başarısızlık oranı en yüksek dersler (Rapor R3)

Enrollment(section_id, status, letter_grade)

**indekssiz** — 86.65 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS n, ROUND(100 * AVG(e.letter_grade IN ('FD','FF')), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e IGNORE INDEX (`idx_enroll_section_status`) ON e.section_id = s.section_id WHERE s.semester_id = 11 AND e.status = 'COMPLETED' GROUP BY c.course_id, c.code HAVING COUNT(*) >= 20 ORDER BY yuzde DESC LIMIT 10
```

```
-> Limit: 10 row(s)  (actual time=161..161 rows=10 loops=1)
    -> Sort: yuzde DESC  (actual time=161..161 rows=10 loops=1)
        -> Filter: (`count(0)` >= 20)  (actual time=161..161 rows=456 loops=1)
            -> Table scan on <temporary>  (actual time=161..161 rows=456 loops=1)
                -> Aggregate using temporary table  (actual time=161..161 rows=456 loops=1)
                    -> Nested loop inner join  (cost=44550 rows=3129) (actual time=117..148 rows=31762 loops=1)
                        -> Nested loop inner join  (cost=43455 rows=3129) (actual time=117..142 rows=31762 loops=1)
                            -> Filter: (e.`status` = 'COMPLETED')  (cost=32278 rows=31933) (actual time=0.117..75.6 rows=274020 loops=1)
                                -> Table scan on e  (cost=32278 rows=319333) (actual time=0.117..50.9 rows=323097 loops=1)
                            -> Filter: (s.semester_id = 11)  (cost=0.25 rows=0.098) (actual time=177e-6..182e-6 rows=0.116 loops=274020)
                                -> Single-row index lookup on s using PRIMARY (section_id=e.section_id)  (cost=0.25 rows=1) (actual time=70.3e-6..86.8e-6 rows=1 loops=274020)
                        -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.25 rows=1) (actual time=69.6e-6..86.1e-6 rows=1 loops=31762)

```

**kapsayan (section_id, status, letter_grade)** — 19.84 ms, 10 sonuç satırı

```sql
SELECT c.code, COUNT(*) AS n, ROUND(100 * AVG(e.letter_grade IN ('FD','FF')), 1) AS yuzde FROM Section s JOIN Course c ON c.course_id = s.course_id JOIN Enrollment e  ON e.section_id = s.section_id WHERE s.semester_id = 11 AND e.status = 'COMPLETED' GROUP BY c.course_id, c.code HAVING COUNT(*) >= 20 ORDER BY yuzde DESC LIMIT 10
```

```
-> Limit: 10 row(s)  (actual time=20.7..20.7 rows=10 loops=1)
    -> Sort: yuzde DESC  (actual time=20.7..20.7 rows=10 loops=1)
        -> Filter: (`count(0)` >= 20)  (actual time=20.5..20.6 rows=456 loops=1)
            -> Table scan on <temporary>  (actual time=20.5..20.5 rows=456 loops=1)
                -> Aggregate using temporary table  (actual time=20.5..20.5 rows=456 loops=1)
                    -> Nested loop inner join  (cost=2089 rows=12885) (actual time=0.0352..8.75 rows=31762 loops=1)
                        -> Nested loop inner join  (cost=222 rows=490) (actual time=0.0267..0.505 rows=490 loops=1)
                            -> Covering index lookup on s using idx_section_sem_course (semester_id=11)  (cost=50.3 rows=490) (actual time=0.0232..0.0732 rows=490 loops=1)
                            -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.25 rows=1) (actual time=771e-6..788e-6 rows=1 loops=490)
                        -> Covering index lookup on e using idx_enroll_section_status (section_id=s.section_id, status='COMPLETED')  (cost=1.19 rows=26.3) (actual time=0.00526..0.0144 rows=64.8 loops=490)

```

### S8. Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1)

Student(dept_id, status, gpa) kapsayan indeks

**indekssiz** — 11.75 ms, 36 sonuç satırı

```sql
SELECT d.name, COUNT(*) AS n, ROUND(AVG(s.gpa), 2) AS ort FROM Student s IGNORE INDEX (`idx_student_dept_status_gpa`) JOIN Department d ON d.dept_id = s.dept_id WHERE s.status = 'ACTIVE' GROUP BY d.dept_id, d.name ORDER BY n DESC
```

```
-> Sort: n DESC  (actual time=13.3..13.3 rows=36 loops=1)
    -> Table scan on <temporary>  (actual time=13.2..13.2 rows=36 loops=1)
        -> Aggregate using temporary table  (actual time=13.2..13.2 rows=36 loops=1)
            -> Nested loop inner join  (cost=2675 rows=1963) (actual time=0.103..9.57 rows=9565 loops=1)
                -> Filter: (s.`status` = 'ACTIVE')  (cost=1988 rows=1963) (actual time=0.0996..4.18 rows=9565 loops=1)
                    -> Table scan on s  (cost=1988 rows=19634) (actual time=0.0988..2.95 rows=20000 loops=1)
                -> Single-row index lookup on d using PRIMARY (dept_id=s.dept_id)  (cost=0.25 rows=1) (actual time=463e-6..478e-6 rows=1 loops=9565)

```

**kapsayan** — 5.15 ms, 36 sonuç satırı

```sql
SELECT d.name, COUNT(*) AS n, ROUND(AVG(s.gpa), 2) AS ort FROM Student s  JOIN Department d ON d.dept_id = s.dept_id WHERE s.status = 'ACTIVE' GROUP BY d.dept_id, d.name ORDER BY n DESC
```

```
-> Sort: n DESC  (actual time=4.95..4.95 rows=36 loops=1)
    -> Table scan on <temporary>  (actual time=4.93..4.94 rows=36 loops=1)
        -> Aggregate using temporary table  (actual time=4.93..4.93 rows=36 loops=1)
            -> Nested loop inner join  (cost=572 rows=4909) (actual time=0.0133..2.01 rows=9565 loops=1)
                -> Covering index scan on d using name  (cost=3.85 rows=36) (actual time=0.0043..0.0117 rows=36 loops=1)
                -> Covering index lookup on s using idx_student_dept_status_gpa (dept_id=d.dept_id, status='ACTIVE')  (cost=2.52 rows=136) (actual time=0.00502..0.0476 rows=266 loops=36)

```

### S9. Derslerim (Öğretim elemanı menüsü)

Section(instructor_id, semester_id)

**indekssiz** — 0.87 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_instr_sem`, `idx_section_sem_course`) JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
-> Nested loop inner join  (cost=504 rows=1) (actual time=0.788..0.843 rows=6 loops=1)
    -> Filter: ((s.semester_id = 13) and (s.instructor_id = 26))  (cost=504 rows=1) (actual time=0.783..0.832 rows=6 loops=1)
        -> Table scan on s  (cost=504 rows=5000) (actual time=0.037..0.661 rows=5000 loops=1)
    -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.35 rows=1) (actual time=0.0015..0.0015 rows=1 loops=6)

```

**yalnız (semester_id, course_id)** — 0.49 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s IGNORE INDEX (`idx_section_instr_sem`) JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
-> Nested loop inner join  (cost=11.5 rows=0.504) (actual time=0.29..0.38 rows=6 loops=1)
    -> Filter: (s.instructor_id = 26)  (cost=11.3 rows=0.504) (actual time=0.283..0.369 rows=6 loops=1)
        -> Index lookup on s using idx_section_sem_course (semester_id=13)  (cost=11.3 rows=491) (actual time=0.125..0.355 rows=491 loops=1)
    -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.448 rows=1) (actual time=0.00162..0.00167 rows=1 loops=6)

```

**bileşik (instructor_id, semester_id)** — 0.21 ms, 6 sonuç satırı

```sql
SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s  JOIN Course c ON c.course_id = s.course_id WHERE s.instructor_id = 26 AND s.semester_id = 13
```

```
-> Nested loop inner join  (cost=4.2 rows=6) (actual time=0.008..0.0131 rows=6 loops=1)
    -> Index lookup on s using idx_section_instr_sem (instructor_id=26, semester_id=13)  (cost=2.1 rows=6) (actual time=0.0062..0.007 rows=6 loops=1)
    -> Single-row index lookup on c using PRIMARY (course_id=s.course_id)  (cost=0.267 rows=1) (actual time=750e-6..767e-6 rows=1 loops=6)

```

### S10. Kullanıcı arama (Yönetici menüsü)

Person(last_name, first_name)

**indekssiz** — 3.49 ms, 50 sonuç satırı

```sql
SELECT person_id, first_name, last_name, email FROM Person IGNORE INDEX (`idx_person_name`) WHERE last_name LIKE 'Yıl%' ORDER BY last_name, first_name LIMIT 50
```

```
-> Limit: 50 row(s)  (cost=2022 rows=50) (actual time=4.46..4.47 rows=50 loops=1)
    -> Sort: person.last_name, person.first_name, limit input to 50 row(s) per chunk  (cost=2022 rows=19820) (actual time=4.46..4.47 rows=50 loops=1)
        -> Filter: (person.last_name like 'Yıl%')  (cost=2022 rows=19820) (actual time=0.0175..4.21 rows=704 loops=1)
            -> Table scan on Person  (cost=2022 rows=19820) (actual time=0.0156..3.37 rows=21003 loops=1)

```

**indeksli** — 0.25 ms, 50 sonuç satırı

```sql
SELECT person_id, first_name, last_name, email FROM Person  WHERE last_name LIKE 'Yıl%' ORDER BY last_name, first_name LIMIT 50
```

```
-> Limit: 50 row(s)  (cost=317 rows=50) (actual time=0.0592..0.0645 rows=50 loops=1)
    -> Index range scan on Person using idx_person_name over ('Yıl' <= last_name <= 'Yıl????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????'), with index condition: (person.last_name like 'Yıl%')  (cost=317 rows=704) (actual time=0.0589..0.0627 rows=50 loops=1)

```

### S11. Bölüm ortalamasının üzerindeki öğrenciler (Demo D3)

İlişkili alt sorgu ve türetilmiş tablo (aynı sonuç)

**ilişkili alt sorgu, indekssiz** — 12987.77 ms, 3671 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s WHERE s.status = 'ACTIVE' AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 IGNORE INDEX (`idx_student_dept_status_gpa`) WHERE s2.dept_id = s.dept_id)
```

```
-> Filter: ((s.`status` = 'ACTIVE') and (s.gpa > (select #2)))  (cost=1988 rows=1963) (actual time=5.25..16681 rows=3671 loops=1)
    -> Table scan on s  (cost=1988 rows=19634) (actual time=0.391..3.21 rows=20000 loops=1)
    -> Select #2 (subquery in condition; dependent)
        -> Aggregate: avg(s2.gpa)  (cost=417 rows=1) (actual time=2.31..2.31 rows=1 loops=7205)
            -> Filter: (s2.dept_id = s.dept_id)  (cost=221 rows=1963) (actual time=0.0561..2.28 rows=625 loops=7205)
                -> Table scan on s2  (cost=221 rows=19634) (actual time=0.0535..1.71 rows=20000 loops=7205)

```

**ilişkili alt sorgu** — 516.44 ms, 3671 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s WHERE s.status = 'ACTIVE' AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 WHERE s2.dept_id = s.dept_id)
```

```
-> Filter: ((s.`status` = 'ACTIVE') and (s.gpa > (select #2)))  (cost=1988 rows=1963) (actual time=0.252..631 rows=3671 loops=1)
    -> Table scan on s  (cost=1988 rows=19634) (actual time=0.084..2.43 rows=20000 loops=1)
    -> Select #2 (subquery in condition; dependent)
        -> Aggregate: avg(s2.gpa)  (cost=115 rows=1) (actual time=0.0868..0.0868 rows=1 loops=7205)
            -> Covering index lookup on s2 using idx_student_dept_status_gpa (dept_id=s.dept_id)  (cost=60.2 rows=545) (actual time=0.00349..0.0579 rows=625 loops=7205)

```

**türetilmiş tablo (JOIN)** — 8.33 ms, 3671 sonuç satırı

```sql
SELECT s.student_no, s.gpa FROM Student s JOIN (SELECT dept_id, AVG(gpa) AS ort FROM Student GROUP BY dept_id) da ON da.dept_id = s.dept_id WHERE s.status = 'ACTIVE' AND s.gpa > da.ort
```

```
-> Nested loop inner join  (cost=136677 rows=128263) (actual time=2.77..10.9 rows=3671 loops=1)
    -> Filter: (s.`status` = 'ACTIVE')  (cost=1988 rows=1963) (actual time=0.0771..3.65 rows=9565 loops=1)
        -> Table scan on s  (cost=1988 rows=19634) (actual time=0.0763..2.6 rows=20000 loops=1)
    -> Filter: (s.gpa > da.ort)  (cost=3895..49 rows=65.3) (actual time=643e-6..686e-6 rows=0.384 loops=9565)
        -> Covering index lookup on da using <auto_key0> (dept_id=s.dept_id)  (cost=3955..4004 rows=196) (actual time=497e-6..574e-6 rows=1 loops=9565)
            -> Materialize  (cost=3955..3955 rows=36) (actual time=2.69..2.69 rows=36 loops=1)
                -> Group aggregate: avg(student.gpa)  (cost=3951 rows=36) (actual time=0.0817..2.66 rows=36 loops=1)
                    -> Covering index scan on Student using idx_student_dept_status_gpa  (cost=1988 rows=19634) (actual time=0.0516..1.65 rows=20000 loops=1)

```

### S12. Dönem bazlı doluluk (Rapor R2)

Kasıtlı denormalizasyon: Section.enrolled_count ve COUNT(Enrollment)

**Enrollment'tan say** — 89.38 ms, 13 sonuç satırı

```sql
SELECT m.year, m.term, COUNT(DISTINCT s.section_id) AS sube, COUNT(e.enrollment_id) AS kayit FROM Section s JOIN Semester m ON m.semester_id = s.semester_id LEFT JOIN Enrollment e ON e.section_id = s.section_id AND e.status IN ('PENDING','APPROVED','COMPLETED') GROUP BY m.semester_id, m.year, m.term
```

```
-> Group aggregate: count(distinct s.section_id), count(e.enrollment_id)  (cost=78651 rows=72.5) (actual time=11.3..118 rows=13 loops=1)
    -> Nested loop left join  (cost=43327 rows=353244) (actual time=0.0435..86 rows=306904 loops=1)
        -> Nested loop inner join  (cost=507 rows=5000) (actual time=0.0366..0.838 rows=5000 loops=1)
            -> Sort: m.semester_id, m.`year`, m.term  (cost=2.3 rows=13) (actual time=0.0151..0.0177 rows=13 loops=1)
                -> Covering index scan on m using year  (cost=2.3 rows=13) (actual time=0.006..0.0075 rows=13 loops=1)
            -> Covering index lookup on s using idx_section_sem_course (semester_id=m.semester_id)  (cost=3.35 rows=385) (actual time=0.0134..0.0511 rows=385 loops=13)
        -> Filter: (e.`status` in ('PENDING','APPROVED','COMPLETED'))  (cost=1.5 rows=70.6) (actual time=0.00428..0.0151 rows=61.4 loops=5000)
            -> Covering index lookup on e using idx_enroll_section_status (section_id=s.section_id)  (cost=1.5 rows=70.6) (actual time=0.0041..0.00763 rows=64.6 loops=5000)

```

**enrolled_count kullan** — 4.46 ms, 13 sonuç satırı

```sql
SELECT m.year, m.term, COUNT(*) AS sube, SUM(s.enrolled_count) AS kayit FROM Section s JOIN Semester m ON m.semester_id = s.semester_id GROUP BY m.semester_id, m.year, m.term
```

```
-> Table scan on <temporary>  (actual time=4.5..4.5 rows=13 loops=1)
    -> Aggregate using temporary table  (actual time=4.5..4.5 rows=13 loops=1)
        -> Nested loop inner join  (cost=649 rows=5000) (actual time=0.0991..2.9 rows=5000 loops=1)
            -> Covering index scan on m using year  (cost=2.3 rows=13) (actual time=0.0044..0.0069 rows=13 loops=1)
            -> Index lookup on s using idx_section_sem_course (semester_id=m.semester_id)  (cost=14.2 rows=385) (actual time=0.0916..0.212 rows=385 loops=13)

```

