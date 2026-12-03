import re
from collections import defaultdict
from pathlib import Path

from .db import CURRENT_TERM, query

REPORTS = {
    "R1": "Bölüm bazlı öğrenci sayısı ve AGNO",
    "R2": "Dönem bazlı kontenjan doluluğu",
    "R3": "Başarısızlık oranı en yüksek dersler",
    "R4": "Öğretim elemanı ders yükü",
    "R5": "En çok devamsızlık yapılan dersler",
    "D1": "Bölümün harf notu dağılımı",
    "D2": "En az %90 dolan şubeler",
    "D3": "Bölüm ortalamasının üzerinde AGNO",
    "D4": "Ders bazında not sıralaması",
    "D5": "Öğrencinin dönemlik AGNO değişimi",
}


# Column aliases in queries.sql stay ASCII so the SQL runs unchanged in any client.
LABELS = {
    "agno": "AGNO", "basarisiz": "Başarısız", "basarisizlik_yuzde": "Başarısızlık (%)", "bolum": "Bölüm",
    "code": "Kod", "degisim": "Değişim", "devamsizlik_yuzde": "Devamsızlık (%)", "dno": "DNO",
    "doluluk_yuzde": "Doluluk (%)", "first_name": "Ad", "gpa": "AGNO", "kayit": "Kayıt", "kayitli": "Kayıtlı",
    "kontenjan": "Kontenjan", "kredi": "Kredi", "last_name": "Soyad", "letter_grade": "Harf notu",
    "name": "Ders", "ogrenci": "Öğrenci", "onceki_agno": "Önceki AGNO", "ort_agno": "Ortalama AGNO",
    "ort_puan": "Ortalama puan", "puan": "Puan", "quota": "Kontenjan", "section_no": "Şube", "sira": "Sıra",
    "student_no": "Öğrenci no", "sube": "Şube", "term": "Dönem", "title": "Unvan",
    "toplam_kredi": "Toplam kredi", "toplam_ogrenci": "Toplam öğrenci", "year": "Yıl", "yoklama": "Yoklama",
    "yuzde": "Yüzde",
}


def load_reports():
    source = Path(__file__).resolve().parents[1] / "optimization" / "queries.sql"
    sections = re.split(r"(?m)^-- ((?:D|R)\d+)\. [^\n]*\n", source.read_text(encoding="utf-8"))
    statements = defaultdict(list)
    for key, block in zip(sections[1::2], sections[2::2]):
        sql = re.sub(r"(?m)^--[^\n]*", "", block)
        statements[key] = [statement.strip() for statement in sql.split(";") if statement.strip()]
    return {key: statements[key][-1 if key == "D3" else 0] for key in REPORTS}


REPORT_SQL = load_reports()


def results(key, semester_id, department_id, student_no):
    semesters = query("SELECT semester_id, year, term, start_date FROM Semester ORDER BY start_date DESC")
    departments = query("SELECT dept_id, name FROM Department ORDER BY name")
    if key == "D5" and student_no:
        students = query("SELECT person_id FROM Student WHERE student_no = ?", (student_no,))
        student_id = students[0]["person_id"] if students else None
    elif key == "D5":
        students = query("""
            SELECT student_id AS person_id FROM Enrollment WHERE status = 'COMPLETED'
            GROUP BY student_id ORDER BY COUNT(*) DESC, student_id LIMIT 1
        """)
        student_id = students[0]["person_id"] if students else None
    else:
        student_id = None

    current = query(CURRENT_TERM)
    active_id = current[0]["semester_id"] if current else None
    recent = next((index for index, term in enumerate(semesters) if term["semester_id"] == active_id), 0)
    fallback = recent
    if key in ("R3", "D1", "D4"):
        # Graded reports default to the last regular term; summer terms are small and often empty per department.
        fallback = next((index for index in range(recent + 1, len(semesters))
                         if semesters[index]["term"] != "YAZ"), recent)
    default_semester = semesters[fallback]["semester_id"] if semesters else None
    semester_id = semester_id or default_semester
    department_id = department_id or (departments[0]["dept_id"] if departments else None)
    params = {"sem_id": semester_id, "prev_sem": semester_id, "dept_id": department_id, "student_id": student_id}
    pattern = r"@(sem_id|prev_sem|dept_id|student_id)\b"
    names = re.findall(pattern, REPORT_SQL[key])
    sql = re.sub(pattern, "?", REPORT_SQL[key])
    rows = [{LABELS.get(column, column): value for column, value in row.items()}
            for row in query(sql, [params[name] for name in names])]
    return rows, semesters, departments, semester_id, department_id
