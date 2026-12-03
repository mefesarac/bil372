#!/usr/bin/env bash
# UBS veritabanını Linux ve macOS'ta tek komutla kurar.
#
# Önkoşulları (Python 3.10+, unixODBC, MySQL Connector/ODBC) denetler, .venv sanal
# ortamını oluşturup paketleri kurar ve setup_db.py'yi aynı seçeneklerle çalıştırır.
#
#   ./setup_db.sh --run            # kur ve uygulamayı başlat
#   ./setup_db.sh --scale 0.1      # hızlı deneme
#   ./setup_db.sh --help           # tüm seçenekler
#
# Parolalar sorulur; MYSQL_PWD ve UBS_DB_PASSWORD tanımlıysa onlar kullanılır.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

fail() {
    printf '\nHATA: %s\n' "$1" >&2
    exit 1
}

warn() {
    printf '\nUYARI: %s\n' "$1" >&2
}

hint() {  # hint <apt paketleri> <dnf paketleri> <brew paketleri>
    if command -v apt-get >/dev/null 2>&1; then
        printf '  sudo apt-get install %s\n' "$1"
    elif command -v dnf >/dev/null 2>&1; then
        printf '  sudo dnf install %s\n' "$2"
    elif command -v brew >/dev/null 2>&1; then
        printf '  brew install %s\n' "$3"
    fi
}

run_app=false
for arg in "$@"; do
    if [[ $arg == --run ]]; then
        run_app=true
    fi
done

# 1) Python 3.10+
PYTHON=${PYTHON:-python3}
command -v "$PYTHON" >/dev/null 2>&1 ||
    fail "python3 bulunamadı. Kurmak için:
$(hint python3 python3 python)"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' ||
    fail "Python 3.10 veya üstü gerekli (bulunan: $("$PYTHON" --version 2>&1))."

# 2) Sanal ortam ve Python paketleri
VENV=${UBS_VENV:-.venv}
if [[ -z ${UBS_VENV:-} && -d .venv/Scripts && ! -d .venv/bin ]]; then
    # Aynı klasör Windows'tan da kullanılıyor (ör. WSL içinden /mnt/c/...): .venv Windows'a ait.
    VENV=.venv-linux
fi
VENV_PY=$VENV/bin/python
if [[ ! -x $VENV_PY ]]; then
    echo "==> Sanal ortam oluşturuluyor ($VENV)"
    "$PYTHON" -m venv "$VENV" ||
        fail "Sanal ortam oluşturulamadı. Debian/Ubuntu'da python3-venv paketi gerekir:
$(hint python3-venv python3 python)"
fi

stamp=$VENV/.ubs-requirements
if [[ ! -f $stamp || app/requirements.txt -nt $stamp || data/requirements.txt -nt $stamp ]]; then
    echo "==> Python paketleri kuruluyor"
    "$VENV_PY" -m pip install --quiet --disable-pip-version-check -r app/requirements.txt -r data/requirements.txt ||
        fail "Paketler kurulamadı. pyodbc derlenmesi gerekiyorsa unixODBC geliştirme paketi kurulmalı:
$(hint 'unixodbc-dev' 'unixODBC-devel' 'unixodbc')"
    touch "$stamp"
fi

# 3) ODBC: uygulama veritabanına MySQL Connector/ODBC ile bağlanır (kurulumun kendisi ODBC kullanmaz).
odbc_problem=""
if ! driver=$("$VENV_PY" - <<'EOF' 2>/dev/null
import os
import pyodbc
wanted = os.environ.get("UBS_ODBC_DRIVER")
drivers = pyodbc.drivers()
if wanted:
    print(wanted if wanted in drivers else "")
else:
    print(next((d for d in drivers if d.startswith("MySQL ODBC") and "Unicode" in d), ""))
EOF
); then
    odbc_problem="unixODBC kitaplığı (libodbc.so.2) bulunamadı. Kurmak için:
$(hint unixodbc unixODBC unixodbc)"
elif [[ -z $driver ]]; then
    odbc_problem="MySQL Connector/ODBC Unicode sürücüsü kayıtlı değil (odbcinst -q -d listesinde yok).
  1. https://dev.mysql.com/downloads/connector/odbc/ adresinden sisteminize uygun paketi kurun
     (Ubuntu/Debian için MySQL APT deposu: sudo apt-get install mysql-connector-odbc).
  2. Paket sürücüyü kaydetmediyse kendiniz kaydedin, örneğin:
     sudo myodbc-installer -a -d -n \"MySQL ODBC 9.4 Unicode Driver\" -t \"Driver=/usr/lib/x86_64-linux-gnu/odbc/libmyodbc9w.so\"
  Farklı bir ad kullandıysanız UBS_ODBC_DRIVER değişkenine o adı yazın."
else
    echo "ODBC sürücüsü: $driver"
fi

if [[ -n $odbc_problem ]]; then
    if $run_app; then
        fail "$odbc_problem"
    fi
    warn "$odbc_problem
Veritabanı kurulumu sürüyor; uygulamayı başlatmadan önce sürücüyü kurun."
fi

# 4) Asıl kurulum: şema, görünümler, yetkiler, veri, doğrulama, indeksler (ve istenirse uygulama)
exec "$VENV_PY" setup_db.py "$@"
