#!/usr/bin/env python3
"""
UBS veritabanını tek komutla kurar.

Adımlar:
  1. ubs veritabanını siler ve yeniden oluşturur
  2. ubs_app uygulama hesabını oluşturur veya parolasını günceller
  3. schema.sql, views.sql ve security.sql dosyalarını çalıştırır
  4. Sentetik veriyi üretir, yükler ve doğrular
  5. optimization/indexes.sql dosyasını çalıştırır

Kullanım (depo kökünden):
  python setup_db.py                 # varsayılan ölçek (~1,6 milyon satır)
  python setup_db.py --scale 0.1     # hızlı deneme
  python setup_db.py --run           # kurulumdan sonra uygulamayı başlat

Parolalar sorulur. MYSQL_PWD (root) ve UBS_DB_PASSWORD (ubs_app) ortam değişkenleri
tanımlıysa onlar kullanılır. Parolalar komut satırına yazılmaz: mysql istemcisine geçici
bir seçenek dosyasıyla, Python betiklerine ortam değişkeniyle aktarılır.

Gerekenler: mysql komut satırı istemcisi ve
  pip install -r app/requirements.txt -r data/requirements.txt
Linux ve macOS'ta setup_db.sh bu önkoşulları denetler, .venv'i hazırlar ve bu betiği çalıştırır.
"""

import argparse
import getpass
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
SCHEMA_FILES = ("schemas/relational/schema.sql", "schemas/relational/views.sql",
                "schemas/relational/security.sql")


class SetupError(Exception):
    pass


def step(text):
    print(f"\n==> {text}", flush=True)


MYSQL_LOCATIONS = (
    r"C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe",  # Windows installer
    "/opt/homebrew/opt/mysql-client/bin/mysql",               # Homebrew (Apple silicon), keg-only
    "/usr/local/opt/mysql-client/bin/mysql",                  # Homebrew (Intel), keg-only
    "/usr/local/mysql/bin/mysql",                             # MySQL macOS/Linux generic package
)

PACKAGE_HINT = """
  Debian/Ubuntu: sudo apt-get install mysql-client
  Fedora/RHEL:   sudo dnf install mysql
  macOS:         brew install mysql-client"""


def find_mysql(explicit):
    if explicit:
        return explicit
    found = shutil.which("mysql")
    if found:
        return found
    for pattern in MYSQL_LOCATIONS:
        candidates = sorted(glob.glob(pattern), reverse=True)
        if candidates:
            return candidates[0]
    hint = "" if os.name == "nt" else PACKAGE_HINT
    raise SetupError(f"mysql istemcisi bulunamadı. PATH'e ekleyin veya --mysql ile yolunu verin.{hint}")


def connection_hint(message):
    """Adds the usual fix for login errors that are common on Linux installations."""
    if "1698" in message:
        return message + """

Ubuntu/Debian'ın mysql-server paketinde root hesabı parolayla değil, işletim sistemi
kullanıcısıyla (auth_socket) doğrulanır. Kurulum için parolalı bir yönetici hesabı açın:
  sudo mysql
  mysql> CREATE USER 'ubs_setup'@'127.0.0.1' IDENTIFIED BY 'güçlü-bir-parola';
  mysql> GRANT ALL PRIVILEGES ON *.* TO 'ubs_setup'@'127.0.0.1' WITH GRANT OPTION;
Ardından kurulumu bu hesapla çalıştırın:  --root-user ubs_setup"""
    if "2059" in message or "caching_sha2_password" in message:
        return message + """

Bu mysql istemcisi MySQL 8'in caching_sha2_password doğrulamasını desteklemiyor (çoğunlukla
MariaDB istemcisi). MySQL'in kendi istemcisini kurun:""" + PACKAGE_HINT
    if "2002" in message or "2003" in message:
        return message + "\n\nMySQL sunucusu çalışmıyor olabilir veya --host/--port yanlış."
    return message


def check_server(version):
    # Debian's default "mysql" packages install MariaDB, which lacks parts of security.sql
    # (REVOKE IF EXISTS, SET DEFAULT ROLE ... TO) and MySQL's CHECK/collation behaviour.
    if "mariadb" in version.lower():
        raise SetupError("Sunucu MariaDB. Proje MySQL 8.0.16 veya üstünü gerektirir "
                         "(rol ve CHECK davranışları farklı).")
    numbers = tuple(int(part) for part in re.findall(r"\d+", version)[:3])
    if numbers < (8, 0, 16):
        raise SetupError(f"MySQL {version} eski. CHECK kısıtları için MySQL 8.0.16 veya üstü gerekli.")


def sql_string(value):
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def option_value(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


class MySQL:
    """Runs SQL through the mysql client; the password stays in a private option file."""

    def __init__(self, binary, host, port, user, password):
        self.binary = binary
        handle, self.option_file = tempfile.mkstemp(prefix="ubs-", suffix=".cnf")
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            f.write(f"[client]\nuser={option_value(user)}\npassword={option_value(password)}\n"
                    f"host={host}\nport={port}\ndefault-character-set=utf8mb4\n")

    def close(self):
        if os.path.exists(self.option_file):
            os.remove(self.option_file)

    def run(self, sql, database=None, batch=False):
        args = [self.binary, f"--defaults-extra-file={self.option_file}"]
        if batch:
            args.append("--batch")
        if database:
            args.append(database)
        result = subprocess.run(args, input=sql.encode("utf-8"), capture_output=True)
        out = result.stdout.decode("utf-8", "replace")
        err = "\n".join(line for line in result.stderr.decode("utf-8", "replace").splitlines()
                        if "[Warning]" not in line and "character set" not in line)
        if result.returncode != 0:
            raise SetupError(err.strip() or f"mysql çıkış kodu {result.returncode}")
        return out

    def run_file(self, path, database):
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return self.run(f.read(), database, batch=True)


def run_python(script, args, env_extra):
    env = dict(os.environ, PYTHONUTF8="1", **env_extra)
    sys.stdout.flush()  # keep our messages ahead of the child's output when stdout is a pipe
    result = subprocess.run([sys.executable, os.path.join(ROOT, script), *args], env=env, cwd=ROOT)
    if result.returncode != 0:
        raise SetupError(f"{script} başarısız oldu (çıkış kodu {result.returncode}).")


def check_verify(output):
    checks, failed = 0, []
    for line in output.splitlines()[1:]:
        name, _, count = line.partition("\t")
        if not count.isdigit():
            break  # end of the first result set
        checks += 1
        if int(count):
            failed.append(f"{name}: {count}")
    if failed:
        raise SetupError("Doğrulama hataları:\n  " + "\n  ".join(failed))
    return checks


def secret(env_name, prompt):
    value = os.environ.get(env_name)
    return value if value is not None else getpass.getpass(prompt)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="UBS veritabanı kurulumu")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--root-user", default="root", help="yönetici hesabı (varsayılan: root)")
    ap.add_argument("--database", default="ubs")
    ap.add_argument("--app-host", default="127.0.0.1", help="ubs_app hesabının bağlanacağı adres")
    ap.add_argument("--scale", type=float, default=1.0, help="veri hacmi çarpanı (ör. 0.1)")
    ap.add_argument("--skip-data", action="store_true", help="yalnızca şema, görünüm ve yetkiler")
    ap.add_argument("--mysql", help="mysql istemcisinin yolu")
    ap.add_argument("--yes", action="store_true", help="mevcut veritabanını sormadan sil")
    ap.add_argument("--run", action="store_true", help="kurulumdan sonra uygulamayı başlat")
    a = ap.parse_args()
    if a.database != "ubs":
        sys.exit("security.sql ve uygulama 'ubs' adını kullanır; --database yalnızca 'ubs' olabilir.")

    started = time.perf_counter()
    mysql = None
    try:
        binary = find_mysql(a.mysql)
        root_password = secret("MYSQL_PWD", f"MySQL {a.root_user} parolası: ")
        mysql = MySQL(binary, a.host, a.port, a.root_user, root_password)
        print(f"mysql istemcisi: {mysql.binary}")
        try:
            version = mysql.run("SELECT VERSION();", batch=True).splitlines()[-1]
        except SetupError as error:
            raise SetupError(connection_hint(str(error))) from None
        print(f"Sunucu: MySQL {version} ({a.host}:{a.port})")
        check_server(version)

        exists = mysql.run(f"SHOW DATABASES LIKE '{a.database}';", batch=True).strip()
        if exists and not a.yes:
            answer = input(f"'{a.database}' veritabanı silinip yeniden kurulacak. İçindeki tüm veri gider. "
                           "Devam edilsin mi? [e/H] ").strip().lower()
            if answer not in ("e", "evet", "y", "yes"):
                print("İptal edildi.")
                return 1

        app_password = secret("UBS_DB_PASSWORD", "ubs_app parolası (yeni veya mevcut): ")
        if len(app_password) < 8:
            raise SetupError("ubs_app parolası en az 8 karakter olmalı.")

        step("Veritabanı ve uygulama hesabı")
        account = f"'ubs_app'@{sql_string(a.app_host)}"
        mysql.run(f"DROP DATABASE IF EXISTS {a.database};\n"
                  f"CREATE DATABASE {a.database} CHARACTER SET utf8mb4;\n"
                  f"CREATE USER IF NOT EXISTS {account} IDENTIFIED BY {sql_string(app_password)};\n"
                  f"ALTER USER {account} IDENTIFIED BY {sql_string(app_password)};\n")

        for path in SCHEMA_FILES:
            step(path)
            mysql.run_file(path, a.database)
        counts = mysql.run(
            "SELECT table_type, COUNT(*) FROM information_schema.tables "
            f"WHERE table_schema = '{a.database}' GROUP BY table_type ORDER BY table_type;", batch=True)
        print("  " + ", ".join(line.replace("\t", ": ") for line in counts.splitlines()[1:]))

        if not a.skip_data:
            step(f"Veri üretimi (ölçek {a.scale:g})")
            run_python("data/generate_data.py", ["--scale", str(a.scale)], {})

            local_infile = mysql.run("SELECT @@GLOBAL.local_infile;", batch=True).splitlines()[-1] == "1"
            method = "load-data" if local_infile else "executemany"
            step(f"Veri yükleme ({method})")
            if not local_infile:
                print("  Sunucuda local_infile kapalı; daha yavaş olan executemany kullanılıyor.")
            run_python("data/load_data.py",
                       ["--host", a.host, "--port", str(a.port), "--user", a.root_user,
                        "--database", a.database, "--method", method],
                       {"MYSQL_PWD": root_password})

            step("Doğrulama (data/verify_data.sql)")
            checks = check_verify(mysql.run_file("data/verify_data.sql", a.database))
            print(f"  {checks} kontrolün hepsi 0.")

            step("İndeksler (optimization/indexes.sql)")
            mysql.run_file("optimization/indexes.sql", a.database)

        print(f"\nKurulum tamamlandı ({time.perf_counter() - started:.0f} sn).")
    except SetupError as error:
        print(f"\nHATA: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nİptal edildi.", file=sys.stderr)
        return 1
    finally:
        if mysql:
            mysql.close()

    env_note = "$env:UBS_DB_PASSWORD" if os.name == "nt" else "export UBS_DB_PASSWORD"
    print("Demo kullanıcıları ve şifresi için README'deki Demo bölümüne bakın.")
    if not a.run:
        print("Uygulamayı başlatmak için önce aynı pencerede ubs_app parolasını tanımlayın "
              f"({env_note}), sonra:\n  python -m flask --app app.web run")
        return 0
    step("Uygulama başlatılıyor: http://127.0.0.1:5000 (durdurmak için Ctrl+C)")
    env = dict(os.environ, UBS_DB_PASSWORD=app_password, UBS_DB_HOST=a.host, UBS_DB_PORT=str(a.port))
    try:
        return subprocess.run([sys.executable, "-m", "flask", "--app", "app.web", "run"], env=env, cwd=ROOT).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
