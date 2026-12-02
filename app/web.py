import csv
import hmac
import io
import os
import secrets
from datetime import date
from functools import wraps

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash

from . import academic, reports
from .catalog import CATALOG, save_catalog
from .db import CURRENT_TERM, RuleError, close_connection, one, query, transaction


NAV = {
    "student": (
        ("register", "Ders Kaydı"), ("schedule", "Ders Programım"), ("transcript", "Transkript"),
        ("attendance", "Devamsızlık"), ("profile", "Profil"),
    ),
    "instructor": (("teaching", "Derslerim"), ("advising", "Danışmanlık")),
    "admin": (("definitions", "Tanım İşlemleri"), ("users", "Kullanıcı Yönetimi"), ("report_page", "Raporlar")),
}
HOME = {"student": "register", "instructor": "teaching", "admin": "definitions"}


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def mutate(operation, *args):
    try:
        operation(*args)
    except RuleError as error:
        flash(str(error), "error")
        return False
    except Error as error:
        messages = {
            1062: "Bu değerle bir kayıt zaten var.",
            1205: "İşlem zaman aşımına uğradı. Tekrar deneyin.",
            1213: "Eşzamanlı bir işlemle çakıştı. Tekrar deneyin.",
            1292: "Tarih veya sayı biçimi geçersiz.",
            1406: "Girilen değer izin verilen uzunluğu aşıyor.",
            1451: "Başka kayıtlar bu kayda bağlı olduğu için işlem yapılamadı.",
            1452: "Seçilen ilişkili kayıt bulunamadı.",
            1264: "Sayı izin verilen aralığın dışında.",
            3819: "Girilen değerler veritabanı kısıtlarını karşılamıyor.",
        }
        if error.errno not in messages:
            raise
        flash(messages[error.errno], "error")
        return False
    flash("İşlem kaydedildi.", "success")
    return True


def table(title, rows, **context):
    return render_template("table.html", title=title, rows=rows, **context)


def set_password(user_id, current, new):
    academic.require(8 <= len(new) <= 128, "Yeni şifre 8–128 karakter olmalıdır.")
    with transaction() as cursor:
        user = one(cursor, "SELECT password_hash FROM AppUser WHERE user_id = %s FOR UPDATE", (user_id,))
        academic.require(user and check_password_hash(user["password_hash"], current), "Mevcut şifre yanlış.")
        cursor.execute("UPDATE AppUser SET password_hash = %s WHERE user_id = %s",
                       (generate_password_hash(new), user_id))


def update_profile(person_id, form):
    first, last, email, phone = (form.get(key, "").strip() for key in ("first_name", "last_name", "email", "phone"))
    academic.require(first and last and "@" in email, "Ad, soyad ve geçerli e-posta gerekli.")
    with transaction() as cursor:
        cursor.execute("UPDATE Person SET first_name=%s, last_name=%s, email=%s, phone=%s WHERE person_id=%s",
                       (first, last, email, phone or None, person_id))


def create_user(form):
    person_id = form.get("person_id", type=int)
    username = form.get("username", "").strip()
    role = form.get("role")
    password = form.get("password", "")
    academic.require(person_id and 1 <= len(username) <= 50 and role in HOME, "Kişi, kullanıcı adı ve rol gerekli.")
    academic.require(8 <= len(password) <= 128, "Şifre 8–128 karakter olmalıdır.")
    with transaction() as cursor:
        if role in ("student", "instructor"):
            subtype = "Student" if role == "student" else "Instructor"
            academic.require(one(cursor, f"SELECT 1 FROM {subtype} WHERE person_id=%s", (person_id,)),
                             "Kişinin akademik kaydı seçilen role uygun değil.")
        cursor.execute("INSERT INTO AppUser (person_id, username, password_hash, role) VALUES (%s,%s,%s,%s)",
                       (person_id, username, generate_password_hash(password), role))


def create_app(test_config=None):
    app = Flask(__name__)
    database = {
        "host": os.getenv("UBS_DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("UBS_DB_PORT", "3306")),
        "user": os.getenv("UBS_DB_USER", "ubs_app"),
        "password": os.getenv("UBS_DB_PASSWORD", ""),
        "database": os.getenv("UBS_DB_NAME", "ubs"),
    }
    if os.getenv("UBS_DB_SOCKET"):
        database["unix_socket"] = os.environ["UBS_DB_SOCKET"]
    app.config.update(
        SECRET_KEY=os.getenv("UBS_SECRET_KEY") or secrets.token_hex(32), DATABASE=database,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("UBS_SECURE_COOKIE") == "1",
        MAX_CONTENT_LENGTH=64 * 1024, MAX_FORM_PARTS=1000,
    )
    if test_config:
        app.config.update(test_config)
    app.teardown_appcontext(close_connection)

    @app.before_request
    def prepare_request():
        if request.endpoint == "static":
            return
        token = session.setdefault("csrf", secrets.token_urlsafe(32))
        if request.method == "POST" and not hmac.compare_digest(
            request.form.get("csrf_token", "").encode(), token.encode()
        ):
            abort(400)
        user_id = session.get("user_id")
        g.user = None
        if user_id:
            users = query("""
                SELECT u.user_id, u.person_id, u.role, p.first_name, p.last_name
                FROM AppUser u JOIN Person p USING (person_id) WHERE u.user_id = %s
            """, (user_id,))
            g.user = users[0] if users else None

    @app.context_processor
    def navigation():
        user = g.get("user")
        return {"nav": NAV[user["role"]] if user else (), "csrf": session.get("csrf")}

    @app.errorhandler(Error)
    def database_error(error):
        app.logger.error("Veritabanı işlemi başarısız (%s / %s)", error.errno, error.sqlstate)
        return render_template("error.html", title="Veritabanına erişilemedi",
                               message="İşlem tamamlanamadı. Daha sonra tekrar deneyin."), 503

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def request_error(error):
        messages = {
            400: "İstek geçersiz. Sayfayı yenileyip tekrar deneyin.",
            403: "Bu işlem için yetkiniz yok.",
            404: "Aradığınız kayıt veya sayfa bulunamadı.",
        }
        return render_template("error.html", title="İşlem tamamlanamadı", message=messages[error.code]), error.code

    @app.get("/")
    def index():
        return redirect(url_for(HOME[g.user["role"]] if g.user else "login"))

    @app.route("/giris", methods=("GET", "POST"))
    def login():
        if g.user:
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            users = query("SELECT user_id, password_hash FROM AppUser WHERE username=%s", (username,))
            if users and check_password_hash(users[0]["password_hash"], password):
                session.clear()
                session["user_id"] = users[0]["user_id"]
                return redirect(url_for("index"))
            flash("Kullanıcı adı veya şifre yanlış.", "error")
        return render_template("account.html", title="Üniversite Bilgi Sistemi", mode="login")

    @app.post("/cikis")
    @role_required()
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/sifre", methods=("GET", "POST"))
    @role_required()
    def password():
        if request.method == "POST":
            if mutate(set_password, g.user["user_id"], request.form.get("current", ""), request.form.get("new", "")):
                session.clear()
                return redirect(url_for("login"))
        return render_template("account.html", title="Şifre Değiştir", mode="password")

    @app.get("/ogrenci/kayit")
    @role_required("student")
    def register():
        search = request.args.get("q", "").strip()[:120]
        rows = query(f"""
            SELECT s.section_id, c.code AS Kod, c.name AS Ders, s.section_no AS Şube,
                CONCAT(s.enrolled_count, '/', s.quota) AS Kontenjan,
                COALESCE(NULLIF(CONCAT_WS(' ', p.first_name, p.last_name), ''), '—') AS `Öğretim elemanı`,
                e.status, s.enrolled_count < s.quota AS available
            FROM Section s JOIN Course c USING (course_id)
            LEFT JOIN Person p ON p.person_id = s.instructor_id
            LEFT JOIN Enrollment e ON e.section_id = s.section_id AND e.student_id = %s
            WHERE s.semester_id = ({CURRENT_TERM}) AND (e.enrollment_id IS NOT NULL OR
                (c.code LIKE CONCAT('%%', %s, '%%') OR c.name LIKE CONCAT('%%', %s, '%%')))
            ORDER BY e.enrollment_id IS NULL, c.code, s.section_no LIMIT 150
        """, (g.user["person_id"], search, search))
        return table("Ders Kaydı", rows, mode="register", search=search)

    @app.post("/ogrenci/kayit/<int:section_id>/<action>")
    @role_required("student")
    def registration_change(section_id, action):
        operations = {"ekle": academic.enroll, "sil": academic.drop}
        if action not in operations:
            abort(404)
        mutate(operations[action], g.user["person_id"], section_id)
        return redirect(url_for("register"))

    @app.get("/ogrenci/program")
    @role_required("student")
    def schedule():
        rows = query(f"""
            SELECT ELT(x.day_of_week, 'Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar') AS Gün,
                   TIME_FORMAT(x.start_time, '%H:%i') AS Başlangıç, TIME_FORMAT(x.end_time, '%H:%i') AS Bitiş,
                   c.code AS Kod, c.name AS Ders, s.section_no AS Şube,
                   CONCAT(r.building, ' ', r.room_no) AS Derslik
            FROM Enrollment e JOIN Section s USING (section_id) JOIN Course c USING (course_id)
            JOIN ScheduleSlot x USING (section_id) JOIN Classroom r USING (room_id)
            WHERE e.student_id=%s AND s.semester_id=({CURRENT_TERM}) AND e.status IN ('APPROVED','COMPLETED')
            ORDER BY x.day_of_week, x.start_time, c.code
        """, (g.user["person_id"],))
        return table("Ders Programım", rows)

    @app.get("/ogrenci/transkript")
    @role_required("student")
    def transcript():
        student_id = g.user["person_id"]
        gpa = query("SELECT gpa FROM Student WHERE person_id=%s", (student_id,))
        rows = query("""
            SELECT CONCAT(m.year, ' ', m.term) AS Dönem, c.code AS Kod, c.name AS Ders,
                   c.credits AS Kredi, e.midterm AS Vize, e.final AS Final, e.letter_grade AS `Harf notu`
            FROM Enrollment e JOIN Section s USING (section_id) JOIN Course c USING (course_id)
            JOIN Semester m USING (semester_id)
            WHERE e.student_id=%s AND e.status='COMPLETED'
            ORDER BY m.start_date DESC, c.code
        """, (student_id,))
        return table("Transkript", rows, gpa=gpa[0]["gpa"] if gpa else None, mode="transcript")

    @app.get("/ogrenci/devamsizlik")
    @role_required("student")
    def attendance():
        rows = query(f"""
            SELECT c.code AS Kod, c.name AS Ders, COUNT(a.attendance_id) AS Yoklama,
                   COALESCE(SUM(a.is_present=0), 0) AS Devamsızlık,
                   ROUND(100*(1-AVG(a.is_present)), 1) AS `Devamsızlık (%)`,
                   CASE WHEN COUNT(a.attendance_id)=0 THEN 'Yoklama girilmedi'
                        WHEN AVG(a.is_present)<0.7 THEN 'Riskli' ELSE 'Normal' END AS Durum
            FROM Enrollment e JOIN Section s USING (section_id) JOIN Course c USING (course_id)
            LEFT JOIN Attendance a USING (enrollment_id)
            WHERE e.student_id=%s AND s.semester_id=({CURRENT_TERM}) AND e.status IN ('APPROVED','COMPLETED')
            GROUP BY c.course_id, c.code, c.name ORDER BY c.code
        """, (g.user["person_id"],))
        return table("Devamsızlık Durumu", rows)

    @app.route("/ogrenci/profil", methods=("GET", "POST"))
    @role_required("student")
    def profile():
        person_id = g.user["person_id"]
        if request.method == "POST":
            mutate(update_profile, person_id, request.form)
            return redirect(url_for("profile"))
        rows = query("""
            SELECT p.first_name, p.last_name, p.email, p.phone, p.birth_date, s.student_no, d.name AS department,
                   CONCAT(a.first_name, ' ', a.last_name) AS advisor
            FROM Person p JOIN Student s USING (person_id) JOIN Department d USING (dept_id)
            LEFT JOIN Person a ON a.person_id=s.advisor_id WHERE p.person_id=%s
        """, (person_id,))
        if not rows:
            abort(404)
        return render_template("account.html", title="Profil", mode="profile", profile=rows[0])

    @app.get("/ogretim/dersler")
    @role_required("instructor")
    def teaching():
        rows = query("""
            SELECT s.section_id, CONCAT(m.year, ' ', m.term) AS Dönem, c.code AS Kod, c.name AS Ders,
                   s.section_no AS Şube, s.enrolled_count AS Kayıtlı, s.quota AS Kontenjan
            FROM Section s JOIN Course c USING (course_id) JOIN Semester m USING (semester_id)
            WHERE s.instructor_id=%s ORDER BY m.start_date DESC, c.code, s.section_no
        """, (g.user["person_id"],))
        return table("Derslerim", rows, mode="teaching")

    @app.get("/ogretim/sube/<int:section_id>")
    @role_required("instructor")
    def roster(section_id):
        sections = query("""
            SELECT c.code, c.name, s.section_no, s.instructor_id, m.start_date, m.end_date, CURRENT_DATE AS today
            FROM Section s JOIN Course c USING (course_id) JOIN Semester m USING (semester_id)
            WHERE s.section_id=%s
        """, (section_id,))
        if not sections or sections[0]["instructor_id"] != g.user["person_id"]:
            abort(404)
        section = sections[0]
        try:
            day = date.fromisoformat(request.args["day"]) if request.args.get("day") else min(
                section["today"], section["end_date"])
        except ValueError:
            abort(400)
        rows = query("""
            SELECT e.enrollment_id, x.student_no, p.first_name, p.last_name, e.status,
                   e.midterm, e.final, e.letter_grade, a.is_present
            FROM Enrollment e JOIN Student x ON x.person_id=e.student_id JOIN Person p ON p.person_id=e.student_id
            JOIN Section s ON s.section_id=e.section_id
            LEFT JOIN Attendance a ON a.enrollment_id=e.enrollment_id AND a.att_date=%s
            WHERE e.section_id=%s AND s.instructor_id=%s AND e.status IN ('PENDING','APPROVED','COMPLETED')
            ORDER BY x.student_no
        """, (day, section_id, g.user["person_id"]))
        if request.args.get("format") == "csv":
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(("Öğrenci No", "Ad", "Soyad", "Durum", "Vize", "Final", "Harf Notu"))
            for row in rows:
                values = (row[key] for key in ("student_no", "first_name", "last_name", "status", "midterm", "final", "letter_grade"))
                writer.writerow("'" + value if isinstance(value, str) and value.lstrip().startswith(
                    ("=", "+", "-", "@", "\t", "\r", "\n")) else value for value in values)
            return app.response_class("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                                      headers={"Content-Disposition": f"attachment; filename=sube-{section_id}.csv"})
        title = f"{section['code']} · {section['name']} · Şube {section['section_no']}"
        return render_template("roster.html", title=title, section=section, section_id=section_id, rows=rows, day=day)

    @app.post("/ogretim/sube/<int:section_id>/yoklama")
    @role_required("instructor")
    def mark_attendance(section_id):
        try:
            day = date.fromisoformat(request.form.get("day", ""))
            marks = {int(key[5:]): int(value) for key, value in request.form.items()
                     if key.startswith("mark_") and value != ""}
            if not set(marks.values()) <= {0, 1}:
                abort(400)
        except ValueError:
            abort(400)
        mutate(academic.save_attendance, g.user["person_id"], section_id, day, marks)
        return redirect(url_for("roster", section_id=section_id, day=day.isoformat()))

    @app.post("/ogretim/sube/<int:section_id>/not/<int:entry_id>")
    @role_required("instructor")
    def grade(section_id, entry_id):
        mutate(academic.save_grade, g.user["person_id"], section_id, entry_id,
               request.form.get("midterm", ""), request.form.get("final", ""))
        return redirect(url_for("roster", section_id=section_id, day=request.form.get("day")))

    @app.get("/ogretim/danismanlik")
    @role_required("instructor")
    def advising():
        rows = query(f"""
            SELECT e.enrollment_id, x.student_no AS Numara, CONCAT(p.first_name, ' ', p.last_name) AS Öğrenci,
                   c.code AS Kod, c.name AS Ders, s.section_no AS Şube
            FROM Enrollment e JOIN Student x ON x.person_id=e.student_id JOIN Person p ON p.person_id=e.student_id
            JOIN Section s USING (section_id) JOIN Course c USING (course_id)
            WHERE x.advisor_id=%s AND e.status='PENDING' AND s.semester_id=({CURRENT_TERM})
            ORDER BY x.student_no, c.code
        """, (g.user["person_id"],))
        return table("Danışmanlık", rows, mode="advising")

    @app.post("/ogretim/danismanlik/<int:entry_id>/<action>")
    @role_required("instructor")
    def decision(entry_id, action):
        if action not in ("onayla", "reddet"):
            abort(404)
        mutate(academic.decide, g.user["person_id"], entry_id, action == "onayla")
        return redirect(url_for("advising"))

    @app.get("/yonetim")
    @role_required("admin")
    def definitions():
        return redirect(url_for("catalog", key="faculty"))

    @app.route("/yonetim/tanim/<key>", methods=("GET", "POST"))
    @role_required("admin")
    def catalog(key):
        if key not in CATALOG:
            abort(404)
        title, model, pk, fields = CATALOG[key]
        edit_id = request.args.get("edit", type=int)
        page = max(1, request.args.get("page", 1, type=int))
        if request.method == "POST":
            action = request.form.get("action")
            if action not in ("save", "delete"):
                abort(400)
            if mutate(save_catalog, key, edit_id, action, request.form):
                return redirect(url_for("catalog", key=key, page=page))
        rows = query(f"SELECT * FROM {model} ORDER BY {pk} LIMIT 51 OFFSET %s", ((page - 1) * 50,))
        edit = {}
        if edit_id is not None:
            records = query(f"SELECT * FROM {model} WHERE {pk}=%s", (edit_id,))
            if not records:
                abort(404)
            edit = records[0]
        options = {column: {tuple(row.values())[0]: tuple(row.values())[1] for row in query(sql)}
                   for column, _, _, sql in fields if sql}
        return render_template("catalog.html", title=title, key=key, rows=rows[:50], page=page,
                               more=len(rows) > 50, fields=fields, pk=pk, edit=edit, options=options,
                               catalogs=CATALOG)

    @app.route("/yonetim/kullanicilar", methods=("GET", "POST"))
    @role_required("admin")
    def users():
        if request.method == "POST" and mutate(create_user, request.form):
            return redirect(url_for("users"))
        search = request.args.get("q", "").strip()[:120]
        rows = query("""
            SELECT p.person_id AS `Kişi ID`, CONCAT(p.first_name, ' ', p.last_name) AS Ad,
                   p.email AS Eposta, u.username AS Kullanıcı, u.role AS Rol,
                   s.student_no AS `Öğrenci no`, i.title AS Unvan
            FROM Person p LEFT JOIN AppUser u USING (person_id)
            LEFT JOIN Student s USING (person_id) LEFT JOIN Instructor i USING (person_id)
            WHERE p.last_name LIKE CONCAT(%s, '%%') OR (p.person_id=%s AND %s <> '')
            ORDER BY p.last_name, p.first_name LIMIT 100
        """, (search, int(search) if search.isascii() and search.isdigit() and len(search) <= 10 else 0, search))
        return table("Kullanıcı Yönetimi", rows, mode="users", search=search)

    @app.get("/yonetim/raporlar")
    @role_required("admin")
    def report_page():
        key = request.args.get("report", "R1")
        if key not in reports.REPORTS:
            abort(404)
        student_no = request.args.get("student", "").strip()[:9]
        rows, semesters, departments, semester, department = reports.results(
            key, request.args.get("semester", type=int), request.args.get("department", type=int), student_no)
        return table(reports.REPORTS[key], rows, mode="reports", report=key, reports=reports.REPORTS,
                     semesters=semesters, departments=departments, semester=semester, department=department,
                     student_no=student_no)

    return app
