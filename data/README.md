# Veri Üretimi ve Yükleme

Sorumlu: Mehmet Efe Saraç (Ara Rapor 3.9)

| Dosya | Görev |
|---|---|
| `generate_data.py` | Tüm tablolar için tutarlı sentetik veriyi CSV olarak üretir (`data/csv/`) |
| `load_data.sql` | CSV'leri `LOAD DATA LOCAL INFILE` ile yükler (en hızlı yöntem) |
| `load_data.py` | Aynı yüklemeyi `executemany()` ile yapar; `--compare` ile yöntemleri kıyaslar |
| `verify_data.sql` | Yükleme sonrası yetim kayıt, türetilmiş alan ve kısıt kontrolleri |
| `requirements.txt` | `mysql-connector-python`, `Faker` |

## Hızlı başlangıç

```bash
pip install -r data/requirements.txt

# 1) Tabloları DDL ile oluştur (şema betiği)
# 2) Veriyi üret (~6 sn). Hızlı deneme için: --scale 0.1
python3 data/generate_data.py

# 3a) LOAD DATA ile yükle (sunucuda bir kez: SET GLOBAL local_infile = 1;)
cd data && mysql --local-infile=1 -u root -p ubs < load_data.sql && cd ..
# 3b) veya executemany ile
python3 data/load_data.py --user root --password '...' --database ubs

# 4) Doğrula: ilk tablodaki tüm "hata" değerleri 0 olmalı
mysql -u root -p ubs < data/verify_data.sql

# 5) İndeksleri kur ve ölç
mysql -u root -p ubs < optimization/indexes.sql
python3 optimization/benchmark.py --user root --password '...'
```

## Üretilen hacim (varsayılan, `--seed 42`)

| Tablo | Satır |
|---|---:|
| Faculty / Department | 9 / 36 |
| Person (öğrenci + öğretim elemanı + 3 yönetici) | 21.003 |
| Student / Instructor | 20.000 / 1.000 |
| Course / Prerequisite | 3.000 / ~1.200 |
| Semester (2022 GÜZ – 2026 GÜZ) | 13 |
| Section / ScheduleSlot / Classroom | 5.000 / ~7.800 / 260 |
| Enrollment | ~321.000 |
| Attendance (son 5 dönem) | ~1.240.000 |
| AppUser | 21.003 |

Hacimler `--students`, `--sections`, `--attendance-semesters`, `--scale` gibi parametrelerle değiştirilebilir (`--help`).

## Verinin kuralları

Uygulama tarafındaki (transaction) mantıkla aynı kabullerin kullanılması gerekir:

- **Enrollment.status**: `PENDING`, `APPROVED`, `REJECTED` (güncel dönem); `COMPLETED`, `DROPPED`, `REJECTED` (geçmiş dönemler).
  Not alanları yalnızca `COMPLETED` kayıtlarda doludur. Onaylayan (`approved_by`) öğrencinin danışmanıdır.
- **Section.enrolled_count** = şubedeki `PENDING` + `APPROVED` + `COMPLETED` kayıt sayısı (her zaman ≤ quota).
- **Student.gpa** = `COMPLETED` derslerin kredi ağırlıklı ortalaması, 2 haneye yuvarlanmış (ROUND_HALF_UP, SQL `ROUND` ile aynı sonuç).
- **Harf notu**: puan = 0,4·vize + 0,6·final; AA ≥ 90, BA ≥ 85, BB ≥ 80, CB ≥ 75, CC ≥ 70, DC ≥ 65, DD ≥ 60, FD ≥ 50, FF < 50.
  Katsayılar AA=4,0 … FD=0,5, FF=0.
- **Student.status**: `ACTIVE`, `GRADUATED`, `SUSPENDED`, `WITHDRAWN`.
- **Kimlik numaraları** TC kimlik algoritmasına uygundur; e-postalar `ubs.edu.tr` alan adını kullanır (gerçek kişilere ait değildir).
- **Demo girişleri**: öğrenciler `student_no`, öğretim elemanları e-postanın `@` öncesi, yönetici `admin`.
  Tüm şifreler `Ubs.2026!` (`--password` ile değişir). Hash biçimi Flask/Werkzeug `check_password_hash` ile uyumlu
  `pbkdf2:sha256:600000$...`. Uygulama başka bir yöntem (ör. BCrypt) kullanacaksa `werkzeug_pbkdf2()` değiştirilmeli.
- Önkoşul ilişkileri yalnızca aynı bölümde alt seviyeden üst seviyeye kurulur (döngü yok). Geçmiş kayıtlar önkoşul
  kuralına uyacak şekilde üretilmez; önkoşul kontrolü yeni kayıtlarda uygulama tarafından yapılır.
- Ders programında aynı derslik aynı dönemde aynı saatte iki şubeye verilmez.

## Yükleme yöntemi karşılaştırması

`python3 data/load_data.py --compare` (Enrollment'ın 20.000 satırı; test: MariaDB 11.8, yerel SSD):

| Yöntem | Süre | Hızlanma |
|---|---:|---:|
| Tekli INSERT, her satırda COMMIT | 1,77 sn | ×1,0 |
| Tekli INSERT, tek transaction | 1,39 sn | ×1,3 |
| `executemany` (5.000'lik paketler) | 0,26 sn | ×6,9 |
| `LOAD DATA LOCAL INFILE` | 0,11 sn | ×16,4 |
| `LOAD DATA LOCAL INFILE` + FK/UNIQUE kontrolleri kapalı | 0,07 sn | ×25,0 |

Tüm veri (1,6M satır) `LOAD DATA` ile ~4 sn, `executemany` ile ~14 sn'de yüklenir. Final raporu için ölçümleri
MySQL 8.0 üzerinde tekrar alın.
