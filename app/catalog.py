from .academic import lock_section, require
from .db import RuleError, one, transaction

# Table and column identifiers come exclusively from this catalog.
CATALOG = {
    "faculty": ("Fakülteler", "Faculty", "faculty_id", (
        ("name", "Fakülte adı", "text", None),
    )),
    "department": ("Bölümler", "Department", "dept_id", (
        ("name", "Bölüm adı", "text", None),
        ("faculty_id", "Fakülte", "select", "SELECT faculty_id, name FROM Faculty ORDER BY name"),
    )),
    "course": ("Dersler", "Course", "course_id", (
        ("code", "Ders kodu", "text", None),
        ("name", "Ders adı", "text", None),
        ("credits", "Kredi", "number", None),
        ("ects", "AKTS", "number", None),
        ("dept_id", "Bölüm", "select", "SELECT dept_id, name FROM Department ORDER BY name"),
    )),
    "classroom": ("Derslikler", "Classroom", "room_id", (
        ("building", "Bina", "text", None),
        ("room_no", "Derslik numarası", "text", None),
        ("capacity", "Kapasite", "number", None),
    )),
    "semester": ("Dönemler", "Semester", "semester_id", (
        ("year", "Yıl", "number", None),
        ("term", "Dönem (GÜZ, BAHAR, YAZ)", "text", None),
        ("start_date", "Başlangıç", "date", None),
        ("end_date", "Bitiş", "date", None),
    )),
    "section": ("Şubeler", "Section", "section_id", (
        ("course_id", "Ders", "select", "SELECT course_id, CONCAT(code, ' · ', name) FROM Course ORDER BY code"),
        ("semester_id", "Dönem", "select",
         "SELECT semester_id, CONCAT(year, ' ', term) FROM Semester ORDER BY start_date DESC"),
        ("instructor_id", "Öğretim elemanı", "optional",
         "SELECT person_id, CONCAT(first_name, ' ', last_name) FROM Instructor JOIN Person USING (person_id) "
         "ORDER BY last_name, first_name"),
        ("section_no", "Şube numarası", "number", None),
        ("quota", "Kontenjan", "number", None),
    )),
}


def save_catalog(key, record_id, action, form):
    _, table, pk, fields = CATALOG[key]
    with transaction() as cursor:
        record = None
        if record_id is not None:
            record = (
                lock_section(cursor, record_id) if key == "section"
                else one(cursor, f"SELECT * FROM {table} WHERE {pk} = ? FOR UPDATE", (record_id,))
            )
            require(record, "Kayıt bulunamadı.")

        if action == "delete":
            require(record and key != "section", "Bu kayıt silinemez.")
            if key == "course":
                require(not one(cursor, "SELECT 1 FROM Section WHERE course_id = ? LIMIT 1", (record_id,)),
                        "Şubesi olan ders silinemez.")
            cursor.execute(f"DELETE FROM {table} WHERE {pk} = ?", (record_id,))
            return

        columns = [field[0] for field in fields]
        values = []
        for column, label, kind, _ in fields:
            value = form.get(column, "").strip()
            if column == "term":
                value = value.upper().replace("GUZ", "GÜZ")
            require(value or kind == "optional", f"{label} alanı zorunlu.")
            if kind in ("number", "select", "optional") and value:
                try:
                    value = int(value)
                except ValueError as error:
                    raise RuleError(f"{label} geçersiz.") from error
                require(value > 0, f"{label} pozitif olmalıdır.")
            values.append(value or None)

        if not record:
            placeholders = ", ".join(["?"] * len(columns))
            cursor.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", tuple(values))
            return

        changes = dict(zip(columns, values))
        if key == "course" and changes["credits"] != record["credits"]:
            require(not one(cursor, "SELECT 1 FROM Section WHERE course_id = ? LIMIT 1", (record_id,)),
                    "Şubesi olan dersin kredisi değiştirilemez.")
        if key == "section":
            require(changes["quota"] >= record["enrolled_count"], "Kontenjan mevcut kayıt sayısından az olamaz.")
            if any(changes[field] != record[field] for field in ("course_id", "semester_id")):
                require(not one(cursor, "SELECT 1 FROM Enrollment WHERE section_id = ? LIMIT 1", (record_id,)),
                        "Kaydı olan şubenin dersi veya dönemi değiştirilemez.")
                require(not one(cursor, "SELECT 1 FROM ScheduleSlot WHERE section_id = ? LIMIT 1", (record_id,)),
                        "Programı olan şubenin dersi veya dönemi değiştirilemez.")
        assignments = ", ".join(f"{column} = ?" for column in columns)
        cursor.execute(f"UPDATE {table} SET {assignments} WHERE {pk} = ?", (*values, record_id))
