#!/usr/bin/env python3
"""
UBS indeks / sorgu optimizasyonu ölçümü.

Her senaryo aynı sorguyu iki (veya daha çok) varyantla çalıştırır:
  * "indekssiz": ilgili indeks(ler) IGNORE INDEX ipucu ile devre dışı
  * "indeksli" : optimizer'ın normal seçimi
veya aynı sonucu veren iki farklı sorgu yazımını (rewrite) karşılaştırır.

Her varyant için EXPLAIN planı (erişim tipi, kullanılan indeks, tahmini satır)
ve ısınma turu sonrası N tekrarın medyan süresi ölçülür. Sonuçlar ekrana ve
optimization/RESULTS.md dosyasına yazılır. MySQL 8.0.18+ üzerinde her varyantın
EXPLAIN ANALYZE çıktısı da rapora eklenir (MariaDB'de ANALYZE kullanılır).

İndeks adları information_schema'dan sütunlara göre bulunur; bu sayede DDL'de
UNIQUE / FK indekslerine hangi ad verilmiş olursa olsun betik çalışır.

Önkoşul: veri yüklenmiş ve optimization/indexes.sql çalıştırılmış olmalı.
  python3 optimization/benchmark.py --user root --password ... --database ubs
"""

import argparse
import os
import statistics
import sys
import time

try:
    import mysql.connector
except ImportError:
    sys.exit("mysql-connector-python gerekli:  pip install -r data/requirements.txt")


class Ctx:
    def __init__(self, conn, db):
        self.conn = conn
        self.cur = conn.cursor()
        self.db = db
        self.cur.execute("SELECT VERSION()")
        self.version = self.cur.fetchone()[0]
        self.mariadb = "mariadb" in self.version.lower()
        self.missing = []
        self.cur.execute(
            "SELECT table_name, index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) "
            "FROM information_schema.statistics WHERE table_schema = %s "
            "GROUP BY table_name, index_name", (db,))
        self.indexes = [(t.lower(), n, tuple(c.lower().split(","))) for t, n, c in self.cur.fetchall()]

    def q1(self, sql, args=()):
        self.cur.execute(sql, args)
        row = self.cur.fetchone()
        self.cur.fetchall()
        return row[0] if row else None

    def ix(self, table, *cols, exact=False):
        """Sütunları cols ile BAŞLAYAN tüm indekslerin adları (PRIMARY hariç)."""
        cols = tuple(c.lower() for c in cols)
        names = [n for t, n, c in self.indexes
                 if t == table.lower() and n != "PRIMARY"
                 and (c == cols if exact else c[:len(cols)] == cols)]
        if not names:
            self.missing.append(f"{table}({', '.join(cols)})")
        return names

    @staticmethod
    def ignore(*name_lists):
        names = sorted({n for lst in name_lists for n in lst})
        return f"IGNORE INDEX ({', '.join('`' + n + '`' for n in names)})" if names else ""


def scenarios(c):
    """(kimlik, başlık, açıklama, [(varyant, sql), ...])"""
    sem = c.q1("SELECT MAX(semester_id) FROM Semester")
    prev = c.q1("SELECT semester_id FROM Semester WHERE term <> 'YAZ' AND semester_id < %s "
                "ORDER BY semester_id DESC LIMIT 1", (sem,))
    student = c.q1("SELECT e.student_id FROM Enrollment e JOIN Student s ON s.person_id = e.student_id "
                   "WHERE s.status = 'ACTIVE' GROUP BY e.student_id ORDER BY COUNT(*) DESC, e.student_id LIMIT 1")
    section = c.q1("SELECT section_id FROM Section WHERE semester_id = %s "
                   "ORDER BY enrolled_count DESC, section_id LIMIT 1", (sem,))
    instr = c.q1("SELECT instructor_id FROM Section WHERE semester_id = %s AND instructor_id IS NOT NULL "
                 "GROUP BY instructor_id ORDER BY COUNT(*) DESC, instructor_id LIMIT 1", (sem,))
    code = c.q1("SELECT code FROM Course ORDER BY course_id LIMIT 1 OFFSET 371")
    dept = 1

    enr_student = c.ix("Enrollment", "student_id")
    enr_section = c.ix("Enrollment", "section_id")
    enr_cover = c.ix("Enrollment", "section_id", "status", "letter_grade")
    att_enr = c.ix("Attendance", "enrollment_id")
    att_cover = c.ix("Attendance", "enrollment_id", "is_present")
    sec_sem = c.ix("Section", "semester_id")
    sec_instr = c.ix("Section", "instructor_id")
    sec_instr_sem = c.ix("Section", "instructor_id", "semester_id")
    course_code = c.ix("Course", "code")
    stu_dept = c.ix("Student", "dept_id")
    stu_cover = c.ix("Student", "dept_id", "status", "gpa")
    person_name = c.ix("Person", "last_name")
    I = c.ignore

    out = []

    def transcript(h):
        return (f"SELECT c.code, c.name, c.credits, m.year, m.term, e.midterm, e.final, e.letter_grade "
                f"FROM Enrollment e {h} JOIN Section s ON s.section_id = e.section_id "
                f"JOIN Course c ON c.course_id = s.course_id JOIN Semester m ON m.semester_id = s.semester_id "
                f"WHERE e.student_id = {student} ORDER BY m.semester_id, c.code")
    out.append(("S1", "Transkript (Öğrenci menüsü)",
                "Enrollment(student_id,...) — UNIQUE(student_id, section_id) sol öneki",
                [("indekssiz", transcript(I(enr_student))), ("indeksli", transcript(""))]))

    def roster(h):
        return (f"SELECT x.student_no, p.first_name, p.last_name, e.status "
                f"FROM Enrollment e {h} JOIN Student x ON x.person_id = e.student_id "
                f"JOIN Person p ON p.person_id = x.person_id "
                f"WHERE e.section_id = {section} AND e.status IN ('PENDING','APPROVED') ORDER BY p.last_name")
    out.append(("S2", "Şube öğrenci listesi (Öğretim elemanı menüsü)",
                "Enrollment(section_id, status, letter_grade)",
                [("indekssiz", roster(I(enr_section))), ("indeksli", roster(""))]))

    def sem_search(h):
        return (f"SELECT c.code, c.name, s.section_no, s.quota, s.enrolled_count "
                f"FROM Section s {h} JOIN Course c ON c.course_id = s.course_id "
                f"WHERE s.semester_id = {sem} AND s.enrolled_count < s.quota ORDER BY c.code")
    out.append(("S3", "Açık şubeleri listeleme (Ders kayıt ekranı)",
                "Section(semester_id, course_id) — idx_section_sem_course",
                [("indekssiz", sem_search(I(sec_sem))), ("indeksli", sem_search(""))]))

    def by_code(h):
        return f"SELECT course_id, name, credits FROM Course {h} WHERE code = '{code}'"
    out.append(("S4", "Ders kodu ile arama", "Course(code) — UNIQUE(code)",
                [("indekssiz", by_code(I(course_code))), ("indeksli", by_code(""))]))

    def my_absence(ha):
        return (f"SELECT s.section_id, COUNT(*) AS ders, SUM(a.is_present = 0) AS gelmedi "
                f"FROM Enrollment e JOIN Section s ON s.section_id = e.section_id "
                f"JOIN Attendance a {ha} ON a.enrollment_id = e.enrollment_id "
                f"WHERE e.student_id = {student} AND s.semester_id = {sem} GROUP BY s.section_id")
    out.append(("S5", "Öğrencinin devamsızlık durumu",
                "Attendance(enrollment_id, ...) — 1,2M satırlık tabloda arama",
                [("indekssiz", my_absence(I(att_enr))),
                 ("UNIQUE(enrollment_id, att_date)", my_absence(I(att_cover))),
                 ("kapsayan (enrollment_id, is_present)", my_absence(""))]))

    def absence_report(ha):
        return (f"SELECT c.code, COUNT(*) AS yoklama, ROUND(100 * (1 - AVG(a.is_present)), 1) AS yuzde "
                f"FROM Section s JOIN Course c ON c.course_id = s.course_id "
                f"JOIN Enrollment e ON e.section_id = s.section_id "
                f"JOIN Attendance a {ha} ON a.enrollment_id = e.enrollment_id "
                f"WHERE s.semester_id = {sem} GROUP BY c.course_id, c.code ORDER BY yuzde DESC LIMIT 10")
    out.append(("S6", "En çok devamsızlık yapılan dersler (Rapor R5)",
                "Kapsayan indeks: tabloya dönmeden yalnızca indeksten okuma",
                [("UNIQUE(enrollment_id, att_date)", absence_report(I(att_cover))),
                 ("kapsayan (enrollment_id, is_present)", absence_report(""))]))

    def fail_rate(he):
        return (f"SELECT c.code, COUNT(*) AS n, ROUND(100 * AVG(e.letter_grade IN ('FD','FF')), 1) AS yuzde "
                f"FROM Section s JOIN Course c ON c.course_id = s.course_id "
                f"JOIN Enrollment e {he} ON e.section_id = s.section_id "
                f"WHERE s.semester_id = {prev} AND e.status = 'COMPLETED' "
                f"GROUP BY c.course_id, c.code HAVING COUNT(*) >= 20 ORDER BY yuzde DESC LIMIT 10")
    single_sec = [n for n in enr_section if n not in enr_cover]
    variants = [("indekssiz", fail_rate(I(enr_section)))]
    if single_sec:
        variants.append(("Enrollment(section_id)", fail_rate(I(enr_cover))))
    variants.append(("kapsayan (section_id, status, letter_grade)", fail_rate(I(single_sec))))
    out.append(("S7", "Başarısızlık oranı en yüksek dersler (Rapor R3)",
                "Enrollment(section_id, status, letter_grade)", variants))

    def dept_report(hs):
        return (f"SELECT d.name, COUNT(*) AS n, ROUND(AVG(s.gpa), 2) AS ort FROM Student s {hs} "
                f"JOIN Department d ON d.dept_id = s.dept_id WHERE s.status = 'ACTIVE' "
                f"GROUP BY d.dept_id, d.name ORDER BY n DESC")
    out.append(("S8", "Bölüm bazlı öğrenci sayısı ve ortalama AGNO (Rapor R1)",
                "Student(dept_id, status, gpa) kapsayan indeks",
                [("indekssiz", dept_report(I(stu_dept))), ("kapsayan", dept_report(""))]))

    def my_sections(hs):
        return (f"SELECT c.code, c.name, s.section_no, s.enrolled_count FROM Section s {hs} "
                f"JOIN Course c ON c.course_id = s.course_id "
                f"WHERE s.instructor_id = {instr} AND s.semester_id = {sem}")
    out.append(("S9", "Derslerim (Öğretim elemanı menüsü)",
                "Section(instructor_id, semester_id)",
                [("indekssiz", my_sections(I(sec_instr, sec_sem))),
                 ("yalnız FK indeksi (instructor_id)", my_sections(I(sec_instr_sem, sec_sem)))
                 if [n for n in sec_instr if n not in sec_instr_sem] else
                 ("yalnız (semester_id, course_id)", my_sections(I(sec_instr))),
                 ("bileşik (instructor_id, semester_id)", my_sections(""))]))

    def person_search(hp):
        return (f"SELECT person_id, first_name, last_name, email FROM Person {hp} "
                f"WHERE last_name LIKE 'Yıl%' ORDER BY last_name, first_name LIMIT 50")
    out.append(("S10", "Kullanıcı arama (Yönetici menüsü)", "Person(last_name, first_name)",
                [("indekssiz", person_search(I(person_name))), ("indeksli", person_search(""))]))

    # --- Sorgu yeniden yazımı (rewrite) karşılaştırmaları ---
    correlated = ("SELECT s.student_no, s.gpa FROM Student s "
                  "WHERE s.status = 'ACTIVE' "
                  "AND s.gpa > (SELECT AVG(s2.gpa) FROM Student s2 WHERE s2.dept_id = s.dept_id)")
    derived = ("SELECT s.student_no, s.gpa FROM Student s "
               "JOIN (SELECT dept_id, AVG(gpa) AS ort FROM Student GROUP BY dept_id) da "
               "ON da.dept_id = s.dept_id WHERE s.status = 'ACTIVE' AND s.gpa > da.ort")
    out.append(("S11", "Bölüm ortalamasının üzerindeki öğrenciler (Demo D3)",
                "İlişkili alt sorgu ve türetilmiş tablo (aynı sonuç)",
                [("ilişkili alt sorgu, indekssiz", correlated.replace("Student s2", f"Student s2 {I(stu_dept)}")),
                 ("ilişkili alt sorgu", correlated),
                 ("türetilmiş tablo (JOIN)", derived)]))

    live = ("SELECT m.year, m.term, COUNT(DISTINCT s.section_id) AS sube, COUNT(e.enrollment_id) AS kayit "
            "FROM Section s JOIN Semester m ON m.semester_id = s.semester_id "
            "LEFT JOIN Enrollment e ON e.section_id = s.section_id "
            "AND e.status IN ('PENDING','APPROVED','COMPLETED') "
            "GROUP BY m.semester_id, m.year, m.term")
    denorm = ("SELECT m.year, m.term, COUNT(*) AS sube, SUM(s.enrolled_count) AS kayit "
              "FROM Section s JOIN Semester m ON m.semester_id = s.semester_id "
              "GROUP BY m.semester_id, m.year, m.term")
    out.append(("S12", "Dönem bazlı doluluk (Rapor R2)",
                "Kasıtlı denormalizasyon: Section.enrolled_count ve COUNT(Enrollment)",
                [("Enrollment'tan say", live), ("enrolled_count kullan", denorm)]))
    return out


def explain(c, sql):
    c.cur.execute("EXPLAIN " + sql)
    cols = [d[0] for d in c.cur.description]
    rows = c.cur.fetchall()
    return [dict(zip(cols, r)) for r in rows]


def explain_analyze(c, sql):
    try:
        if c.mariadb:
            c.cur.execute("ANALYZE " + sql)
            cols = [d[0] for d in c.cur.description]
            rows = c.cur.fetchall()
            keep = ["table", "type", "key", "rows", "r_rows", "filtered", "r_filtered", "Extra"]
            lines = [" | ".join(f"{k}={r[cols.index(k)]}" for k in keep if k in cols) for r in rows]
            return "\n".join(lines)
        c.cur.execute("EXPLAIN ANALYZE " + sql)
        return "\n".join(r[0] for r in c.cur.fetchall())
    except mysql.connector.Error as e:
        return f"(EXPLAIN ANALYZE desteklenmiyor: {e.msg})"


def timed(c, sql, repeat):
    c.cur.execute(sql)
    rows = c.cur.fetchall()  # ısınma
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        c.cur.execute(sql)
        c.cur.fetchall()
        times.append((time.perf_counter() - t) * 1000)
    return statistics.median(times), len(rows)


def plan_summary(plan):
    parts = []
    for p in plan:
        tbl = p.get("table")
        key = p.get("key") or "-"
        parts.append(f"{tbl}:{p.get('type')}/{key}/~{p.get('rows')}")
    return ", ".join(parts)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="UBS indeks performans ölçümü")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--socket")
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", default=os.environ.get("MYSQL_PWD", ""))
    ap.add_argument("--database", default="ubs")
    ap.add_argument("--repeat", type=int, default=5)
    ap.add_argument("--only", help="yalnızca bu senaryolar, ör. S5,S6")
    ap.add_argument("--out", default=os.path.join(here, "RESULTS.md"))
    a = ap.parse_args()

    kw = dict(user=a.user, password=a.password, database=a.database, charset="utf8mb4")
    kw.update(unix_socket=a.socket) if a.socket else kw.update(host=a.host, port=a.port)
    conn = mysql.connector.connect(**kw)
    c = Ctx(conn, a.database)
    # Sorgu önbelleği yok (MySQL 8); MariaDB'de varsa oturum için kapat
    if c.mariadb:
        try:
            c.cur.execute("SET SESSION query_cache_type = OFF")
        except mysql.connector.Error:
            pass

    counts = {}
    for t in ("Student", "Section", "Enrollment", "Attendance"):
        counts[t] = c.q1(f"SELECT COUNT(*) FROM {t}")

    scs = scenarios(c)
    if a.only:
        wanted = {x.strip().upper() for x in a.only.split(",")}
        scs = [s for s in scs if s[0] in wanted]

    md = ["# İndeks ve Sorgu Optimizasyonu Ölçümleri", "",
          f"Sunucu: `{c.version}` — her süre, 1 ısınma turundan sonra {a.repeat} tekrarın medyanıdır.",
          "Tablo boyutları: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()), "",
          "| # | Senaryo | Varyant | Plan (tablo:erişim/indeks/~satır) | Süre (ms) | Hızlanma |",
          "|---|---|---|---|---:|---:|"]
    details = ["", "## Ayrıntılı planlar", ""]
    if c.missing:
        print("UYARI: şu indeksler bulunamadı (indexes.sql çalıştırıldı mı?):", ", ".join(sorted(set(c.missing))))

    for sid, title, desc, variants in scs:
        print(f"\n{sid}. {title}\n    {desc}")
        details += [f"### {sid}. {title}", "", desc, ""]
        base = None
        for label, sql in variants:
            plan = explain(c, sql)
            ms, n = timed(c, sql, a.repeat)
            base = base or ms
            speed = base / ms if ms else float("inf")
            ps = plan_summary(plan)
            print(f"    {label:<40} {ms:9.2f} ms  x{speed:6.1f}  {n} satır  [{ps}]")
            md.append(f"| {sid} | {title} | {label} | `{ps}` | {ms:.2f} | ×{speed:.1f} |")
            details += [f"**{label}** — {ms:.2f} ms, {n} sonuç satırı", "", "```sql", sql, "```", "",
                        "```", explain_analyze(c, sql), "```", ""]
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(md + details) + "\n")
    print(f"\nRapor yazıldı: {a.out}")
    conn.close()


if __name__ == "__main__":
    main()
