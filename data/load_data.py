#!/usr/bin/env python3
"""
UBS CSV'lerini MySQL Connector/Python executemany() ile toplu yükler.

data/load_data.sql (LOAD DATA INFILE) ile aynı işi yapar; sunucuda local_infile
açılamadığında alternatif olarak ve yükleme yöntemlerini karşılaştırmak için kullanılır.

Kurulum:   pip install -r data/requirements.txt
Kullanım:
  python3 data/load_data.py --user root --password ... --database ubs
  python3 data/load_data.py ... --method load-data     # LOAD DATA LOCAL INFILE
  python3 data/load_data.py ... --compare               # yöntem karşılaştırması

--compare: Enrollment tablosunun ilk N satırını (varsayılan 20.000) üç yöntemle
yükleyip süreleri karşılaştırır: tekli INSERT + her satırda COMMIT, executemany,
LOAD DATA INFILE. Ölçüm ara tablo üzerinde yapılır; asıl tablolar değişmez.
"""

import argparse
import csv
import os
import sys
import time

try:
    import mysql.connector
except ImportError:
    sys.exit("mysql-connector-python gerekli:  pip install -r data/requirements.txt")

NULL = r"\N"

# Yükleme sırası: FK kapalı olsa da mantıksal sırayla yüklenir
TABLES = [
    ("Faculty", ["faculty_id", "name"]),
    ("Department", ["dept_id", "name", "faculty_id"]),
    ("Semester", ["semester_id", "year", "term", "start_date", "end_date"]),
    ("Classroom", ["room_id", "building", "room_no", "capacity"]),
    ("Person", ["person_id", "national_id", "first_name", "last_name", "email", "phone", "birth_date"]),
    ("Instructor", ["person_id", "dept_id", "title", "office", "hire_date"]),
    ("Student", ["person_id", "student_no", "dept_id", "enroll_year", "status", "gpa", "advisor_id"]),
    ("AppUser", ["user_id", "person_id", "username", "password_hash", "role"]),
    ("Course", ["course_id", "code", "name", "credits", "ects", "dept_id"]),
    ("Prerequisite", ["course_id", "prereq_course_id"]),
    ("Section", ["section_id", "course_id", "semester_id", "instructor_id", "section_no", "quota",
                 "enrolled_count"]),
    ("ScheduleSlot", ["slot_id", "section_id", "room_id", "day_of_week", "start_time", "end_time"]),
    ("Enrollment", ["enrollment_id", "student_id", "section_id", "enroll_date", "status", "approved_by",
                    "approved_at", "midterm", "final", "letter_grade"]),
    ("Attendance", ["attendance_id", "enrollment_id", "att_date", "is_present"]),
]


def read_rows(path, limit=None):
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.reader(f)):
            if limit is not None and i >= limit:
                break
            yield [None if v == NULL else v for v in row]


def batched(it, n):
    batch = []
    for x in it:
        batch.append(x)
        if len(batch) == n:
            yield batch
            batch = []
    if batch:
        yield batch


def insert_sql(table, cols):
    return f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"


def load_data_sql(table, cols, path):
    path = os.path.abspath(path).replace("\\", "/")
    return (f"LOAD DATA LOCAL INFILE '{path}' INTO TABLE {table} CHARACTER SET utf8mb4 "
            f"FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '\"' LINES TERMINATED BY '\\n' "
            f"({', '.join(cols)})")


def fast_mode(cur, on):
    if on:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0, UNIQUE_CHECKS = 0, AUTOCOMMIT = 0")
    else:
        cur.execute("SET FOREIGN_KEY_CHECKS = 1, UNIQUE_CHECKS = 1, AUTOCOMMIT = 1")


def load_all(conn, csv_dir, method, batch_size):
    cur = conn.cursor()
    fast_mode(cur, True)
    for table, _ in reversed(TABLES):
        cur.execute(f"DELETE FROM {table}")
    conn.commit()
    total_t = time.perf_counter()
    for table, cols in TABLES:
        path = os.path.join(csv_dir, f"{table}.csv")
        t = time.perf_counter()
        if method == "load-data":
            cur.execute(load_data_sql(table, cols, path))
            n = cur.rowcount
        else:
            n, sql = 0, insert_sql(table, cols)
            for batch in batched(read_rows(path), batch_size):
                cur.executemany(sql, batch)
                n += len(batch)
        conn.commit()
        dt = time.perf_counter() - t
        print(f"  {table:<13} {n:>10,} satır  {dt:7.2f} sn  ({n / dt if dt else 0:,.0f} satır/sn)")
    fast_mode(cur, False)
    print(f"Toplam: {time.perf_counter() - total_t:.1f} sn")
    print("İstatistikler güncelleniyor (ANALYZE TABLE)...")
    cur.execute("ANALYZE TABLE " + ", ".join(t for t, _ in TABLES))
    cur.fetchall()
    cur.close()


def compare(conn, csv_dir, n, batch_size):
    """Aynı N satırı üç yöntemle yükleyip süreleri karşılaştırır."""
    table, cols = next(t for t in TABLES if t[0] == "Enrollment")
    src = os.path.join(csv_dir, f"{table}.csv")
    rows = list(read_rows(src, n))
    tmp_csv = os.path.join(csv_dir, "_compare.csv")
    with open(tmp_csv, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([[NULL if v is None else v for v in r] for r in rows])

    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS _bench_enrollment")
    # Aynı yapı ve indeksler, FK'ler hariç (FK'ler LIKE ile kopyalanmaz)
    cur.execute("CREATE TABLE _bench_enrollment LIKE Enrollment")
    sql = insert_sql("_bench_enrollment", cols)
    results = []

    def run(label, fn, fast):
        cur.execute("TRUNCATE TABLE _bench_enrollment")
        if fast:
            fast_mode(cur, True)
        t = time.perf_counter()
        fn()
        conn.commit()
        dt = time.perf_counter() - t
        fast_mode(cur, False)
        results.append((label, dt))
        print(f"  {label:<48} {dt:8.2f} sn  ({len(rows) / dt:,.0f} satır/sn)")

    def single_autocommit():
        for r in rows:
            cur.execute(sql, r)
            conn.commit()

    def single_one_tx():
        for r in rows:
            cur.execute(sql, r)

    def many():
        for b in batched(rows, batch_size):
            cur.executemany(sql, b)

    def load():
        cur.execute(load_data_sql("_bench_enrollment", cols, tmp_csv))

    print(f"Enrollment'ın ilk {len(rows):,} satırı ile yükleme yöntemi karşılaştırması:")
    run("1) Tekli INSERT, her satırda COMMIT", single_autocommit, False)
    run("2) Tekli INSERT, tek transaction", single_one_tx, False)
    run(f"3) executemany (batch={batch_size})", many, False)
    run(f"4) executemany + FK/UNIQUE kontrolleri kapalı", many, True)
    run("5) LOAD DATA LOCAL INFILE", load, False)
    run("6) LOAD DATA LOCAL INFILE + kontroller kapalı", load, True)
    base = results[0][1]
    print("\nHızlanma (1. yönteme göre):")
    for label, dt in results:
        print(f"  {label:<48} x{base / dt:6.1f}")
    cur.execute("DROP TABLE _bench_enrollment")
    cur.close()
    os.remove(tmp_csv)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="UBS toplu veri yükleyici")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--socket", help="Unix socket yolu (host/port yerine)")
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", default=os.environ.get("MYSQL_PWD", ""),
                    help="varsayılan: MYSQL_PWD ortam değişkeni")
    ap.add_argument("--database", default="ubs")
    ap.add_argument("--csv", default=os.path.join(here, "csv"))
    ap.add_argument("--method", choices=["executemany", "load-data"], default="executemany")
    ap.add_argument("--batch-size", type=int, default=5000)
    ap.add_argument("--compare", action="store_true", help="yükleme yöntemlerini karşılaştır")
    ap.add_argument("--compare-rows", type=int, default=20000)
    a = ap.parse_args()

    # The C extension is faster, but not every platform's wheel ships it (e.g. Linux builds of 26.x).
    kw = dict(user=a.user, password=a.password, database=a.database,
              allow_local_infile=True, charset="utf8mb4", use_pure=not mysql.connector.HAVE_CEXT)
    if a.socket:
        kw["unix_socket"] = a.socket
    else:
        kw.update(host=a.host, port=a.port)
    if a.method == "load-data" or a.compare:
        kw["allow_local_infile_in_path"] = os.path.abspath(a.csv)
    conn = mysql.connector.connect(**kw)
    try:
        if a.compare:
            compare(conn, a.csv, a.compare_rows, a.batch_size)
        else:
            print(f"Yükleme yöntemi: {a.method}")
            load_all(conn, a.csv, a.method, a.batch_size)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
