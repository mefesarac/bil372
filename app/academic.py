from decimal import Decimal, InvalidOperation

from .db import CURRENT_TERM, GRADE_POINTS, RuleError, one, transaction


def require(condition, message):
    if not condition:
        raise RuleError(message)


def lock_student(cursor, student_id):
    student = one(cursor, "SELECT * FROM Student WHERE person_id = ? FOR UPDATE", (student_id,))
    require(student, "Öğrenci bulunamadı.")
    return student


def lock_section(cursor, section_id):
    section = one(cursor, "SELECT * FROM Section WHERE section_id = ? FOR UPDATE", (section_id,))
    require(section, "Şube bulunamadı.")
    return section


def current_section(cursor, section):
    current = one(cursor, CURRENT_TERM, ())
    require(current and section["semester_id"] == current["semester_id"], "Şube kayıt döneminde değil.")


def enroll(student_id, section_id):
    # Enrollment and grade transactions always lock Student before Section.
    with transaction() as cursor:
        student = lock_student(cursor, student_id)
        section = lock_section(cursor, section_id)
        current_section(cursor, section)
        require(student["status"] == "ACTIVE", "Ders kaydı için aktif öğrenci olmalısınız.")
        require(section["enrolled_count"] < section["quota"], "Şubenin kontenjanı dolu.")
        duplicate = one(cursor, """
            SELECT e.enrollment_id FROM Enrollment e JOIN Section s USING (section_id)
            WHERE e.student_id = ? AND s.course_id = ? AND s.semester_id = ? LIMIT 1
        """, (student_id, section["course_id"], section["semester_id"]))
        require(not duplicate, "Bu ders için bu dönemde zaten bir kaydınız var.")
        missing = one(cursor, """
            SELECT c.code FROM Prerequisite p JOIN Course c ON c.course_id = p.prereq_course_id
            WHERE p.course_id = ? AND NOT EXISTS (
                SELECT 1 FROM Enrollment e JOIN Section s USING (section_id)
                JOIN Semester previous ON previous.semester_id = s.semester_id
                JOIN Semester target ON target.semester_id = ?
                WHERE e.student_id = ? AND s.course_id = p.prereq_course_id
                  AND previous.start_date < target.start_date
                  AND e.status = 'COMPLETED' AND e.letter_grade NOT IN ('FD','FF')
            )
            ORDER BY c.code LIMIT 1
        """, (section["course_id"], section["semester_id"], student_id))
        require(not missing, f"Geçilmesi gereken önkoşul: {missing['code']}." if missing else "")
        clash = one(cursor, """
            SELECT c.code FROM Enrollment e JOIN Section s USING (section_id) JOIN Course c USING (course_id)
            JOIN ScheduleSlot mine ON mine.section_id = e.section_id
            JOIN ScheduleSlot target ON target.section_id = ? AND target.day_of_week = mine.day_of_week
             AND target.start_time < mine.end_time AND mine.start_time < target.end_time
            WHERE e.student_id = ? AND s.semester_id = ? AND e.status IN ('PENDING', 'APPROVED')
            ORDER BY c.code LIMIT 1
        """, (section_id, student_id, section["semester_id"]))
        require(not clash, f"Ders saati çakışıyor: {clash['code']}." if clash else "")
        cursor.execute("""
            INSERT INTO Enrollment (student_id, section_id, enroll_date, status)
            VALUES (?, ?, NOW(), 'PENDING')
        """, (student_id, section_id))
        cursor.execute("UPDATE Section SET enrolled_count = enrolled_count + 1 WHERE section_id = ?", (section_id,))


def drop(student_id, section_id):
    with transaction() as cursor:
        lock_student(cursor, student_id)
        section = lock_section(cursor, section_id)
        current_section(cursor, section)
        entry = one(cursor, """
            SELECT enrollment_id, status FROM Enrollment
            WHERE student_id = ? AND section_id = ? FOR UPDATE
        """, (student_id, section_id))
        require(entry and entry["status"] in ("PENDING", "APPROVED"), "Silinebilecek kayıt bulunamadı.")
        attendance = one(cursor, "SELECT 1 FROM Attendance WHERE enrollment_id = ? LIMIT 1", (entry["enrollment_id"],))
        require(not attendance, "Yoklaması alınmış bir kayıt silinemez.")
        cursor.execute("DELETE FROM Enrollment WHERE enrollment_id = ?", (entry["enrollment_id"],))
        cursor.execute("UPDATE Section SET enrolled_count = enrolled_count - 1 WHERE section_id = ?", (section_id,))


def lock_enrollment(cursor, enrollment_id):
    entry = one(cursor, """
        SELECT student_id, section_id FROM Enrollment WHERE enrollment_id = ?
    """, (enrollment_id,))
    require(entry, "Ders kaydı bulunamadı.")
    student = lock_student(cursor, entry["student_id"])
    section = lock_section(cursor, entry["section_id"])
    entry = one(cursor, "SELECT * FROM Enrollment WHERE enrollment_id = ? FOR UPDATE", (enrollment_id,))
    require(entry, "Ders kaydı bulunamadı.")
    return student, section, entry


def decide(instructor_id, enrollment_id, approve):
    with transaction() as cursor:
        student, section, entry = lock_enrollment(cursor, enrollment_id)
        require(student["advisor_id"] == instructor_id, "Bu öğrencinin danışmanı değilsiniz.")
        current_section(cursor, section)
        require(entry["status"] == "PENDING", "Bu kayıt için daha önce karar verildi.")
        cursor.execute("""
            UPDATE Enrollment SET status = ?, approved_by = ?, approved_at = NOW()
            WHERE enrollment_id = ?
        """, ("APPROVED" if approve else "REJECTED", instructor_id, enrollment_id))
        if not approve:
            cursor.execute("UPDATE Section SET enrolled_count = enrolled_count - 1 WHERE section_id = ?",
                           (section["section_id"],))


def parse_grade(value):
    try:
        grade = Decimal(value)
        if grade.is_finite() and 0 <= grade <= 100 and grade == grade.quantize(Decimal("0.01")):
            return grade.quantize(Decimal("0.01"))
    except InvalidOperation:
        pass
    raise RuleError("Notlar 0–100 arasında ve en fazla iki ondalık basamaklı olmalıdır.")


def save_grade(instructor_id, section_id, enrollment_id, midterm, final):
    midterm, final = parse_grade(midterm), parse_grade(final)
    score = midterm * Decimal("0.4") + final * Decimal("0.6")
    thresholds = ((90, "AA"), (85, "BA"), (80, "BB"), (75, "CB"), (70, "CC"),
                  (65, "DC"), (60, "DD"), (50, "FD"), (0, "FF"))
    letter = next(grade for minimum, grade in thresholds if score >= minimum)
    with transaction() as cursor:
        student, section, entry = lock_enrollment(cursor, enrollment_id)
        require(section["section_id"] == section_id and section["instructor_id"] == instructor_id,
                "Bu kayıt size atanmış şubede değil.")
        require(entry["status"] in ("APPROVED", "COMPLETED"), "Yalnızca onaylı kayıtlar notlandırılabilir.")
        cursor.execute("""
            UPDATE Enrollment SET midterm = ?, final = ?, letter_grade = ?, status = 'COMPLETED'
            WHERE enrollment_id = ?
        """, (midterm, final, letter, enrollment_id))
        cursor.execute(f"""
            UPDATE Student SET gpa = (
                SELECT ROUND(SUM(c.credits * ({GRADE_POINTS})) / SUM(c.credits), 2)
                FROM Enrollment e JOIN Section s USING (section_id) JOIN Course c USING (course_id)
                WHERE e.student_id = ? AND e.status = 'COMPLETED'
            ) WHERE person_id = ?
        """, (student["person_id"], student["person_id"]))


def save_attendance(instructor_id, section_id, day, marks):
    with transaction() as cursor:
        section = lock_section(cursor, section_id)
        require(section["instructor_id"] == instructor_id, "Bu şubeye atanmamışsınız.")
        term = one(cursor, "SELECT start_date, end_date, CURRENT_DATE AS today FROM Semester WHERE semester_id = ?",
                   (section["semester_id"],))
        require(term["start_date"] <= day <= min(term["end_date"], term["today"]),
                "Yoklama tarihi dönem içinde ve bugün veya daha önce olmalıdır.")
        cursor.execute("""
            SELECT enrollment_id FROM Enrollment
            WHERE section_id = ? AND status IN ('APPROVED','COMPLETED')
        """, (section_id,))
        eligible = {row["enrollment_id"] for row in cursor}
        require(marks and marks.keys() <= eligible, "Yoklama listesi değişti veya geçersiz.")
        cursor.executemany("""
            INSERT INTO Attendance (enrollment_id, att_date, is_present) VALUES (?, ?, ?)
            ON DUPLICATE KEY UPDATE is_present = ?
        """, [(entry, day, present, present) for entry, present in marks.items()])
