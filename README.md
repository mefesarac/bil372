# BİL372 · Üniversite Bilgi Sistemi

## Yerel kurulum

Gerekenler:

- Python 3.10+
- MySQL 8.0.16+ (MySQL 8.4.11 ile test edildi)
- [MySQL Connector/ODBC](https://dev.mysql.com/downloads/connector/odbc/) 8.0+ Unicode sürücüsü (26.10 ile test edildi)

Uygulama veritabanına ODBC (`pyodbc`) ile bağlanır. Kurulu sürücü adını görmek için `python -c "import pyodbc; print(pyodbc.drivers())"` çalıştırın. Adı `MySQL ODBC … Unicode Driver` olan sürücü otomatik seçilir; başka bir ad için `UBS_ODBC_DRIVER` ayarlanır. Veri üretme, yükleme ve ölçüm betikleri `mysql-connector-python` kullanır.

Komutlar Windows PowerShell içindir ve depo kökünden çalıştırılır.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r app/requirements.txt -r data/requirements.txt
```

### Tek komutla kurulum

```powershell
python setup_db.py --run
```

Betik root parolasını ve `ubs_app` parolasını sorar. `ubs_app` hesabı yoksa oluşturulur, varsa parolası güncellenir. Ardından aşağıdaki 1. ve 2. adımları sırasıyla yapar ve her adımı denetler. `ubs` veritabanı zaten varsa silmeden önce onay ister. Varsayılan ölçekte kurulum yaklaşık 30 saniye sürer.

`--run` seçeneği, kurulumdan sonra uygulamayı aynı pencerede başlatır. Diğer seçenekler:

| Seçenek | Anlamı |
|---|---|
| `--scale 0.1` | Hızlı deneme için verinin onda biri |
| `--skip-data` | Yalnızca şema, görünümler ve yetkiler |
| `--port`, `--host`, `--root-user` | Varsayılan dışı sunucu veya yönetici hesabı |
| `--yes` | Mevcut veritabanını sormadan sil |

`mysql` istemcisi PATH'te yoksa `C:\Program Files\MySQL\MySQL Server *\bin` klasöründe aranır. `MYSQL_PWD` ve `UBS_DB_PASSWORD` ortam değişkenleri tanımlıysa parolalar sorulmaz.

### Linux ve macOS'ta tek komutla kurulum

```bash
bash setup_db.sh --run
```

`setup_db.sh` önce Python 3.10+, unixODBC ve MySQL Connector/ODBC sürücüsünü denetler. Ardından `.venv` sanal ortamını oluşturup paketleri kurar ve `setup_db.py`'yi aynı seçeneklerle çalıştırır (yukarıdaki tablo geçerlidir). Eksik bir şey varsa, kurulum komutunu dağıtıma göre (apt, dnf, brew) yazar. ODBC sürücüsü eksikse veritabanı yine kurulur, yalnızca `--run` reddedilir.

Ubuntu 24.04 (WSL), MySQL 8.0.46 ve Connector/ODBC 26.10 ile test edildi. Gerekenler, Ubuntu/Debian örneğiyle:

- MySQL 8.0.16+ sunucusu ve MySQL'in kendi istemcisi: `sudo apt-get install mysql-server mysql-client`. Debian'ın varsayılan `default-mysql-*` paketleri MariaDB kurar; MariaDB desteklenmez ve betik bunu algılayıp durur.
- unixODBC: `sudo apt-get install unixodbc`
- [MySQL Connector/ODBC](https://dev.mysql.com/downloads/connector/odbc/): MySQL APT deposundan `sudo apt-get install mysql-connector-odbc` veya indirilen paket. Sürücü `odbcinst -q -d` listesinde adı `MySQL ODBC … Unicode Driver` olarak görünmelidir. Başka bir adla kaydedildiyse `UBS_ODBC_DRIVER` ile verilir.

Ubuntu/Debian'ın `mysql-server` paketinde `root` hesabı parolayla değil işletim sistemi kullanıcısıyla (`auth_socket`) doğrulanır. Bu durumda kurulum `ERROR 1698` verir. Bir kez parolalı bir yönetici hesabı açıp kurulumu onunla çalıştırın:

```bash
sudo mysql
```

```sql
CREATE USER 'ubs_setup'@'127.0.0.1' IDENTIFIED BY 'güçlü-bir-parola';
GRANT ALL PRIVILEGES ON *.* TO 'ubs_setup'@'127.0.0.1' WITH GRANT OPTION;
```

```bash
bash setup_db.sh --root-user ubs_setup --run
```

Linux'ta MySQL tablo adlarında büyük-küçük harf ayrımı yapar (`lower_case_table_names=0`). Şema, betikler ve uygulama tablo adlarını her yerde aynı yazımla (`Enrollment`, `AppUser` …) kullanır. Aynı klasör WSL içinden kullanılıyorsa ve `.venv` Windows'a aitse, betik Linux için `.venv-linux` oluşturur.

Elle kurmak isterseniz aşağıdaki adımları izleyin. `mysql` PATH'te yoksa önce şunu çalıştırın:

```powershell
$env:PATH += ";C:\Program Files\MySQL\MySQL Server 8.4\bin"
```

### 1. Veritabanı, şema ve yetkiler

`mysql -u root -p` ile yönetici oturumu açın. Örnekteki parolanın yerine kendi parolanızı yazın.

```sql
CREATE DATABASE ubs CHARACTER SET utf8mb4;
CREATE USER 'ubs_app'@'127.0.0.1' IDENTIFIED BY 'kendi-parolaniz';
USE ubs;
source schemas/relational/schema.sql
source schemas/relational/views.sql
source schemas/relational/security.sql
SHOW FULL TABLES;
```

`SHOW FULL TABLES` 14 tablo (`BASE TABLE`) ve 4 görünüm (`VIEW`) listelemelidir.

`security.sql` dosyası `ubs_app` hesabının var olmasını bekler. Bu hesap doğrudan yalnızca giriş ekranının okuduğu sütunları görür. Diğer yetkiler `ubs_student`, `ubs_instructor` ve `ubs_admin` rollerindedir. Uygulama her istekte oturumdaki kullanıcının rolünü `SET ROLE` ile etkinleştirir.

### 2. Veri üretimi, yükleme ve doğrulama

Yükleme ve doğrulama root ile yapılır. `ubs_app` hesabının tablolara toplu yazma yetkisi yoktur.

```powershell
python data/generate_data.py
$env:MYSQL_PWD = [Net.NetworkCredential]::new('', (Read-Host 'MySQL root parolası' -AsSecureString)).Password
python data/load_data.py --user root --method load-data
mysql -u root -p ubs -e "source data/verify_data.sql"
mysql -u root -p ubs -e "source optimization/indexes.sql"
Remove-Item Env:MYSQL_PWD
```

- Varsayılan ölçek, final raporundaki ölçümlerin hacmidir (~321 bin Enrollment, ~1,24 milyon Attendance, ~1,6 milyon satır). Hızlı deneme için `--scale 0.1` kullanılabilir.
- `--method load-data`, sunucuda `local_infile` açık olmalıdır (`SET GLOBAL local_infile = 1;`). Kapalıysa bu seçeneği kaldırın; `executemany` kullanılır.
- `verify_data.sql` çıktısındaki ilk tablonun tüm `hata` değerleri 0 olmalıdır.

### 3. Uygulama

```powershell
$env:UBS_DB_PASSWORD = [Net.NetworkCredential]::new('', (Read-Host 'ubs_app parolası' -AsSecureString)).Password
python -m flask --app app.web run
```

Arayüz [http://127.0.0.1:5000](http://127.0.0.1:5000) adresinde açılır. Varsayılan bağlantı ayarları `ubs_app@127.0.0.1:3306/ubs`. Gerekirse `UBS_DB_HOST`, `UBS_DB_PORT`, `UBS_DB_USER`, `UBS_DB_NAME`, `UBS_DB_SOCKET` ve `UBS_ODBC_DRIVER` ile değiştirilebilir. Birden çok uygulama sürecinde aynı güçlü `UBS_SECRET_KEY` değerini kullanın. HTTPS üzerinde `UBS_SECURE_COOKIE=1` ayarlayın.

Elle kurulumda macOS ve Linux'ta da aynı adımlar geçerlidir. Ortam değişkenleri `export` ile tanımlanır (ör. `read -rs UBS_DB_PASSWORD && export UBS_DB_PASSWORD`). unixODBC ile MySQL Connector/ODBC kurulmalıdır.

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

- Öğrenci açık şubeye başvurur. Başvuru bir kontenjan ayırır. Şu başvurular engellenir:
  - aynı dönemde aynı derse ikinci başvuru,
  - geçilmemiş önkoşul,
  - bekleyen veya onaylı bir dersle saat çakışması.

  Öğrenci yoklama alınmadan önce bekleyen veya onaylı kaydını silebilir.
- Danışman bekleyen kaydı onaylar veya reddeder. Ret kontenjanı serbest bırakır.
- Şubenin öğretim elemanı sınıf listesini CSV olarak alır, yoklama ve not girer. Not kaydı ve kredi ağırlıklı AGNO hesabı tek transaction içinde güncellenir.
- Yönetici tanımları düzenler, şube açar ve kişi kayıtlarına kullanıcı hesabı tanımlar. Ayrıca beş yönetim raporu ile beş demo sorgusunu çalıştırır.
- Ders kaydı ve danışmanlık yalnızca güncel dönem için açıktır. Güncel dönem, tarih aralığı bugünü (İstanbul saati) kapsayan en yeni dönemdir. Sentetik verinin son dönemi varsayılan olarak 2026 GÜZ'dür. Demoyu daha sonra kurarken üreticinin `--last-year` seçeneğini ve dönem tarihlerini kontrol edin.
- SQL optimizasyon komutları ve büyük veriyle ölçüm için [optimizasyon rehberine](optimization/README.md) bakın.

## Şema uyumu

- `schema.sql`, uygulama ve veri yükleyicisi için çalıştırılabilir InnoDB şemasıdır.
- `views.sql` dört görünüm tanımlar:
  - `v_transcript`: transkript,
  - `v_section_roster`: sınıf listesi,
  - `v_instructor_load`: öğretim elemanı yükü, rapor R4,
  - `v_attendance_summary`: devamsızlık özeti.
- `security.sql` rolleri ve sütun düzeyindeki yetkileri tanımlar. Örneğin öğrenci rolü `Student.gpa` ve `Enrollment.letter_grade` alanlarını değiştiremez. `Person.national_id` alanını da okuyamaz.
- Kayıt sahipliğini (bir öğrencinin yalnızca kendi kayıtları) uygulama oturum üzerinden denetler. Bunun nedeni, MySQL'de satır düzeyinde güvenlik olmamasıdır.
- Katalogda bağlı şubesi olan dersin silinmesi ve kredisinin değiştirilmesi engellenir. Böylece geçmiş transkript ve AGNO korunur.
