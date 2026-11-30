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

320 bin Enrollment ve 1,24 milyon Attendance satırıyla, 5 tekrarın medyanı (MariaDB 11.8 test sunucusu;
ayrıntılar `RESULTS.md`'de):

| Senaryo | İndekssiz | İndeksli | Hızlanma |
|---|---:|---:|---:|
| S1 Transkript | 199 ms | 0,38 ms | ×520 |
| S2 Şube öğrenci listesi | 13,8 ms | 0,65 ms | ×21 |
| S5 Öğrencinin devamsızlığı (1,2M satır) | 209 ms | 0,16 ms | ×1300 |
| S6 Devamsızlık raporu (UNIQUE → kapsayan indeks) | 272 ms | 134 ms | ×2,0 |
| S7 Başarısızlık oranı raporu | 68 ms | 15 ms | ×4,4 |
| S8 Bölüm bazlı AGNO raporu | 11,5 ms | 6,0 ms | ×1,9 |
| S9 Derslerim (bileşik indeks) | 0,59 ms | 0,13 ms | ×4,4 |
| S10 Soyada göre kişi arama | 3,0 ms | 0,20 ms | ×15 |
| S11 Bölüm ortalaması alt sorgusu | 74 ms | 9,6 ms | ×7,7 |
| S12 Doluluk: `COUNT(Enrollment)` → `enrolled_count` | 71 ms | 3,7 ms | ×19 |

Çıkarımlar:

- En büyük kazanç seçici aramalarda (S1, S5): tam tablo taraması yerine birkaç satırlık indeks erişimi.
- Kapsayan indeksler (S6, S7, S8) gereken sütunlar indekste olduğu için tabloya geri dönmeyi ortadan kaldırıyor
  (EXPLAIN'de `Using index`).
- S11'de ilişkili alt sorgu ile türetilmiş tablo yaklaşık aynı sürede çalışıyor. Asıl fark `dept_id` indeksinden geliyor.
- S12, `Section.enrolled_count` denormalizasyonunun (Ara Rapor 3.4) rapor sorgusunu 19 kat hızlandırdığını gösteriyor.
  Bedeli, kayıt transaction'ında bu alanın güncel tutulması.

## Final raporu için

Proje MySQL 8.0 hedefliyor. Ölçümleri MySQL 8.0'da tekrar alın:

```bash
mysql -u root -p ubs < optimization/indexes.sql
python3 optimization/benchmark.py --user root --password '...'   # RESULTS.md yeniden yazılır
```

MySQL 8.0.18+ sürümünde `RESULTS.md`'ye her varyantın `EXPLAIN ANALYZE` ağacı eklenir. Tek bir senaryo için
`--only S5,S6` kullanılabilir.
