# BİL372 · Üniversite Bilgi Sistemi

## Yerel kurulum

Python 3.10+ ve MySQL 8.0.16+ gerekir. Komutları depo kökünden çalıştırın.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r app/requirements.txt -r data/requirements.txt
```

MySQL yönetici oturumunda boş bir veritabanı ve uygulama hesabı oluşturun. Örnekteki parolanın yerine kendi parolanızı yazın.

```sql
CREATE DATABASE ubs CHARACTER SET utf8mb4;
CREATE USER 'ubs_app'@'127.0.0.1' IDENTIFIED BY 'kendi-parolaniz';
GRANT SELECT, INSERT, UPDATE, DELETE ON ubs.* TO 'ubs_app'@'127.0.0.1';
```

```bash
mysql -u root -p ubs < schemas/relational/schema.sql
python data/generate_data.py --scale 0.1
read -rs -p 'MySQL uygulama hesabı parolası: ' UBS_DB_PASSWORD
export UBS_DB_PASSWORD
printf '\n'
MYSQL_PWD="$UBS_DB_PASSWORD" python data/load_data.py --host 127.0.0.1 --user ubs_app --database ubs
mysql -h 127.0.0.1 -u ubs_app -p ubs < data/verify_data.sql
python -m flask --app app.web run
```

Arayüz [http://127.0.0.1:5000](http://127.0.0.1:5000) adresinde açılır. Varsayılan veritabanı ayarları `ubs_app@127.0.0.1:3306/ubs`. İhtiyaç halinde `UBS_DB_HOST`, `UBS_DB_PORT`, `UBS_DB_USER`, `UBS_DB_NAME` veya `UBS_DB_SOCKET` ile değiştirilebilir. Birden çok uygulama sürecinde aynı güçlü `UBS_SECRET_KEY` değerini kullanın. HTTPS üzerinde `UBS_SECURE_COOKIE=1` ayarlayın.

## Demo

Sentetik veride varsayılan demo şifresi `Ubs.2026!`. Yönetici kullanıcı adı `admin`. Kullanıcı adı seçmek için şu sorguları çalıştırın.

```sql
SELECT u.username AS ogrenci
FROM AppUser u JOIN Student s USING (person_id)
WHERE u.role = 'student' AND s.status = 'ACTIVE' ORDER BY s.student_no LIMIT 5;

SELECT u.username AS ogretim_elemani, COUNT(*) AS bekleyen_kayit
FROM AppUser u JOIN Student s ON s.advisor_id = u.person_id
JOIN Enrollment e ON e.student_id = s.person_id AND e.status = 'PENDING'
WHERE u.role = 'instructor' GROUP BY u.username ORDER BY bekleyen_kayit DESC LIMIT 5;
```

- Öğrenci açık şubeye başvurur. Başvuru bir kontenjan ayırır. Aynı dönemde aynı derse ikinci başvuru ve geçilmemiş önkoşul engellenir. Öğrenci yoklama alınmadan önce bekleyen veya onaylı kaydını silebilir.
- Danışman bekleyen kaydı onaylar veya reddeder. Ret kontenjanı serbest bırakır. Şubenin öğretim elemanı sınıf listesini CSV olarak alır, yoklama ve not girer. Not kaydı ve kredi ağırlıklı AGNO hesabı tek transaction içinde güncellenir.
- Yönetici tanımları düzenler, şube açar, kişi kayıtlarına kullanıcı hesabı tanımlar ve beş yönetim raporu ile beş demo sorgusunu çalıştırır.
- Ders kaydı ve danışmanlık, İstanbul saatine göre tarih aralığı bugünle kesişen en yeni dönem için açıktır. Sentetik verinin son dönemi varsayılan olarak 2026 GÜZ'dür. Demoyu daha sonra kurarken üreticinin `--last-year` seçeneğini ve dönem tarihlerini kontrol edin.
- SQL optimizasyon komutları ve büyük veriyle ölçüm için [optimizasyon rehberine](optimization/README.md) bakın.

## Şema uyumu

`schema.sql`, uygulama ve veri yükleyicisi için çalıştırılabilir InnoDB şemasıdır. Uygulama rollerini oturum ve kayıt sahipliği üzerinden denetler. Katalogda bağlı şubesi olan dersin silinmesi ve kredisinin değiştirilmesi, geçmiş transkripti ve AGNO'yu korumak için engellenir.
