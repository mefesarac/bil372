# İndeks ve Sorgu Optimizasyonu

Sorumlu: Mehmet Efe Saraç (Ara Rapor 3.5, 4.5, 5)

| Dosya | Görev |
|---|---|
| `indexes.sql` | Gözden geçirilmiş indeks seti (veri yüklendikten sonra çalıştırılır) |
| `queries.sql` | Demo sorguları (D1–D5: JOIN, GROUP BY/HAVING, alt sorgu, RANK, LAG) ve yönetici raporları (R1–R6) |
| `benchmark.py` | Her indeksin/yeniden yazımın etkisini EXPLAIN + süre ile ölçer, `RESULTS.md` üretir |
| `RESULTS.md` | Son ölçüm çıktısı (planlar ve EXPLAIN ANALYZE ayrıntılarıyla) |

## Bulgular: planlanan indeksler

InnoDB'de her `UNIQUE` kısıt bir indekstir, bileşik indeksin sol öneki tek başına kullanılabilir ve indeksi olmayan
her yabancı anahtar için otomatik indeks açılır. Ara Rapor 3.5'teki altı indeksin yarısı bu yüzden mevcut şemada
zaten vardır:

| Planlanan | Karar | Neden |
|---|---|---|
| `idx_enroll_student` | **Oluşturulmadı** | `UNIQUE(student_id, section_id)` sol öneki aynı işi görüyor |
| `idx_enroll_section` | **Değiştirildi**: `(section_id, status, letter_grade)` | Rapor sorguları tabloya dönmeden indeksten okunuyor |
| `idx_section_sem_course` | Korundu | Dönemlik şube listesi |
| `idx_student_dept` | **Değiştirildi**: `(dept_id, status, gpa)` | Bölüm raporu ve bölüm ortalaması alt sorgusunu kapsıyor |
| `idx_att_enroll_date` | **Oluşturulmadı** | `UNIQUE(enrollment_id, att_date)` ile aynı |
| `idx_course_code` | **Oluşturulmadı** | `UNIQUE(code)` ile aynı |

Ek olarak: `idx_att_enroll_present (enrollment_id, is_present)` devamsızlık hesabı için kapsayan indeks,
`idx_section_instr_sem (instructor_id, semester_id)` "Derslerim" ekranı için, `idx_person_name (last_name, first_name)`
kullanıcı arama için.

## Ölçüm özeti

Ölçüm ortamı:

- Veri hacmi: 323 bin Enrollment ve 1,24 milyon Attendance satırı (`generate_data.py` varsayılan ölçek, `--seed 42`).
- Sunucu: MySQL 8.4.11, varsayılan ayarlar.
- Donanım: Windows 11, Intel Core i7-14700HX, 16 GB RAM, NVMe SSD.
- Her süre, bir ısınma turundan sonra 5 tekrarın medyanıdır. Planlar ve `EXPLAIN ANALYZE` ağaçları `RESULTS.md` dosyasındadır.

| Senaryo | İndekssiz | İndeksli | Hızlanma |
|---|---:|---:|---:|
| S1 Transkript | 49,7 ms | 0,36 ms | ×137 |
| S2 Şube öğrenci listesi | 41,2 ms | 0,98 ms | ×42 |
| S5 Öğrencinin devamsızlığı (1,2M satır) | 237 ms | 0,21 ms | ×1150 |
| S6 Devamsızlık raporu (UNIQUE → kapsayan indeks) | 360 ms | 160 ms | ×2,3 |
| S7 Başarısızlık oranı raporu | 86,7 ms | 19,8 ms | ×4,4 |
| S8 Bölüm bazlı AGNO raporu | 11,8 ms | 5,2 ms | ×2,3 |
| S9 Derslerim (bileşik indeks) | 0,87 ms | 0,21 ms | ×4,2 |
| S10 Soyada göre kişi arama | 3,5 ms | 0,25 ms | ×14 |
| S11 Bölüm ortalaması: ilişkili alt sorgu (indekssiz → indeksli) | 12 988 ms | 516 ms | ×25 |
| S11 aynı sorgu türetilmiş tablo ile (JOIN) | 12 988 ms | 8,3 ms | ×1560 |
| S12 Doluluk: `COUNT(Enrollment)` → `enrolled_count` | 89,4 ms | 4,5 ms | ×20 |

Çıkarımlar:

- En büyük kazanç seçici aramalarda görülüyor (S1, S5). Tam tablo taraması yerine birkaç satırlık indeks erişimi yapılıyor.
- Kapsayan indekslerde (S6, S7, S8) gereken sütunlar indekste bulunuyor. Bu yüzden tabloya geri dönülmüyor (EXPLAIN'de `Using index`).
- S11'de `dept_id` indeksi ilişkili alt sorguyu 25 kat hızlandırıyor. Buna rağmen MySQL 8.4 alt sorguyu her öğrenci için yeniden çalıştırıyor. Aynı sonucu veren türetilmiş tablo (JOIN) yazımı ise bölüm ortalamalarını bir kez hesaplıyor ve 60 kat daha hızlı. Uygulamadaki D3 raporu bu nedenle `queries.sql` dosyasındaki türetilmiş tablo biçimini (b) çalıştırıyor.
- S12'de rapor sorgusu, `Section.enrolled_count` denormalizasyonu (Ara Rapor 3.4) sayesinde 20 kat hızlanıyor. Bedeli, kayıt transaction'ında bu alanın güncel tutulması.

## Görünümler

`schemas/relational/views.sql` içindeki görünümler aynı veride ölçüldü (`EXPLAIN ANALYZE`):

- `v_transcript` bir öğrenci için 0,13 ms sürüyor. MySQL bu görünümü ana sorguyla birleştiriyor (merge).
- `v_section_roster` bir şube için 11 ms sürüyor.
- `v_attendance_summary` `GROUP BY` içerdiği için ayrı bir tabloya yazılıyor (materialize). MySQL, `student_id` koşulunu bu tablonun içine taşıyor (derived condition pushdown). Bu sayede bir öğrenci için yalnızca 28 satır gruplanıyor ve sorgu 3,7 ms sürüyor.
- R4 raporunu üreten `v_instructor_load` 1,4 ms sürüyor.

## Ölçümü tekrarlama

```powershell
mysql -u root -p ubs -e "source optimization/indexes.sql"
python optimization/benchmark.py --user root --password ...   # RESULTS.md yeniden yazılır
```

Tek bir senaryo için `--only S5,S6` kullanılabilir.
