#!/usr/bin/env python3
"""
UBS (Üniversite Bilgi Sistemi) sentetik veri üreticisi.

Şemadaki (schemas/relational/db_relational.dbml) her tablo için bir CSV dosyası
üretir. CSV'ler data/load_data.sql (LOAD DATA INFILE) veya data/load_data.py
(executemany) ile MySQL'e yüklenir.

Varsayılan hacim (Ara Rapor 2.5):
  ~20.000 öğrenci, 1.000 öğretim elemanı, 3.000 ders, 5.000 şube,
  ~250.000+ Enrollment, ~1.000.000+ Attendance satırı.

Kullanım:
  python3 data/generate_data.py                  # varsayılan hacim, data/csv/
  python3 data/generate_data.py --scale 0.1      # hızlı deneme için %10 hacim
  python3 data/generate_data.py --seed 7 --out /tmp/ubs_csv

Faker (tr_TR) kuruluysa isimler Faker'dan, değilse yerleşik listelerden üretilir.
Aynı --seed ile her çalıştırma aynı veriyi üretir.

Üretilen verinin tutarlılık garantileri:
  * Tüm UNIQUE ve CHECK kısıtları sağlanır (national_id geçerli TC kimlik
    algoritmasıyla üretilir; enrolled_count <= quota; not 0-100 vb.).
  * Section.enrolled_count = o şubedeki PENDING/APPROVED/COMPLETED kayıt sayısı.
  * Student.gpa = COMPLETED kayıtların kredi ağırlıklı not ortalaması.
  * Bir öğrenci aynı dersi yalnızca bir kez alır; dönemlik ders yükü sınırlıdır.
  * Önkoşul ilişkisi yalnızca alt seviyeden üst seviyeye kurulur (döngü yok).
"""

import argparse
import csv
import hashlib
import math
import os
import random
import time
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

NULL = r"\N"  # LOAD DATA INFILE için NULL gösterimi

# --------------------------------------------------------------------------
# Sabit tanımlar
# --------------------------------------------------------------------------

FACULTIES = {
    "Mühendislik Fakültesi": [
        ("Bilgisayar Mühendisliği", "BIL"), ("Elektrik-Elektronik Mühendisliği", "ELE"),
        ("Makine Mühendisliği", "MAK"), ("Endüstri Mühendisliği", "END"),
        ("İnşaat Mühendisliği", "INS"), ("Kimya Mühendisliği", "KMM"),
        ("Biyomedikal Mühendisliği", "BME"), ("Malzeme Bilimi ve Nanoteknoloji Mühendisliği", "MBN"),
    ],
    "Fen-Edebiyat Fakültesi": [
        ("Matematik", "MAT"), ("Fizik", "FIZ"), ("Kimya", "KIM"), ("Biyoloji", "BIO"),
        ("Tarih", "TAR"), ("Türk Dili ve Edebiyatı", "TDE"), ("Psikoloji", "PSI"),
    ],
    "İktisadi ve İdari Bilimler Fakültesi": [
        ("İktisat", "IKT"), ("İşletme", "ISL"), ("Uluslararası İlişkiler", "ULI"),
        ("Siyaset Bilimi ve Kamu Yönetimi", "SBY"), ("Maliye", "MLY"),
    ],
    "Hukuk Fakültesi": [("Hukuk", "HUK")],
    "Tıp Fakültesi": [("Tıp", "TIP")],
    "Mimarlık ve Tasarım Fakültesi": [
        ("Mimarlık", "MIM"), ("İç Mimarlık", "ICM"), ("Endüstriyel Tasarım", "ETS"),
        ("Görsel İletişim Tasarımı", "GIT"),
    ],
    "İletişim Fakültesi": [
        ("Gazetecilik", "GAZ"), ("Halkla İlişkiler ve Tanıtım", "HIT"), ("Radyo, Televizyon ve Sinema", "RTS"),
    ],
    "Eğitim Fakültesi": [
        ("Matematik Öğretmenliği", "MOG"), ("İngilizce Öğretmenliği", "IOG"),
        ("Rehberlik ve Psikolojik Danışmanlık", "RPD"), ("Okul Öncesi Öğretmenliği", "OOG"),
    ],
    "Sağlık Bilimleri Fakültesi": [
        ("Hemşirelik", "HEM"), ("Beslenme ve Diyetetik", "BES"), ("Fizyoterapi ve Rehabilitasyon", "FZT"),
    ],
}

COURSE_PHRASES = {
    1: ["Temelleri", "Giriş", "Genel Kavramlar", "Akademik Yazım", "Matematiksel Yöntemler",
        "Bilime Giriş", "Temel Uygulamalar", "Laboratuvarı"],
    2: ["Kuramı", "Yöntemleri", "Uygulamaları", "Analizi", "Laboratuvarı", "Modelleme",
        "Veri Analizi", "İstatistiksel Yöntemler"],
    3: ["Tasarımı", "İleri Yöntemler", "Sistemleri", "Proje Yönetimi", "Araştırma Yöntemleri",
        "Etiği", "Seminer", "Endüstriyel Uygulamalar"],
    4: ["Bitirme Projesi", "Özel Konular", "İleri Konular", "Staj", "Güncel Gelişmeler",
        "Araştırma Projesi", "Mesleki Uygulama", "Uzmanlık Semineri"],
}
ROMAN = ["", " I", " II", " III"]

TITLES = [("Prof. Dr.", 0.18), ("Doç. Dr.", 0.17), ("Dr. Öğr. Üyesi", 0.30),
          ("Öğr. Gör.", 0.15), ("Arş. Gör.", 0.20)]

BUILDINGS = ["A", "B", "C", "D", "E", "F", "M", "Z"]
ROOM_CAPACITIES = [30, 40, 40, 50, 60, 60, 80, 100, 120, 150, 200]
QUOTAS = [40, 50, 60, 60, 80, 80, 100, 100, 120, 150]

START_HOURS = list(range(8, 17))  # 08:30 ... 16:30 başlangıç
GRADE_POINTS = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0,
                "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0}

MALE_NAMES = ["Ahmet", "Mehmet", "Mustafa", "Ali", "Hüseyin", "Hasan", "İbrahim", "Murat", "Emre",
              "Burak", "Can", "Cem", "Deniz", "Efe", "Emir", "Eren", "Furkan", "Kaan", "Kerem",
              "Mert", "Onur", "Oğuz", "Ozan", "Serkan", "Sinan", "Tolga", "Umut", "Yusuf",
              "Barış", "Berk", "Çağan", "Çınar", "Doruk", "Arda", "Batuhan", "Alper", "Volkan",
              "Selim", "Tuna", "Yiğit", "Mahmut", "Ömer", "Halil", "Serdar", "Taner", "Koray"]
FEMALE_NAMES = ["Ayşe", "Fatma", "Emine", "Zeynep", "Elif", "Merve", "Esra", "Büşra", "Ceren",
                "Derya", "Ebru", "Gizem", "Gamze", "İrem", "Melis", "Selin", "Sena", "Tuğba",
                "Yasemin", "Zehra", "Buse", "Defne", "Ecrin", "Eylül", "Nehir", "Ada", "Asya",
                "Damla", "Duygu", "Hande", "Pınar", "Seda", "Şule", "Özge", "Nazlı", "Ilgın",
                "Begüm", "Cansu", "Dilara", "Ezgi", "Hazal", "Kübra", "Melike", "Rabia"]
LAST_NAMES = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Yıldırım", "Öztürk", "Aydın",
              "Özdemir", "Arslan", "Doğan", "Kılıç", "Aslan", "Çetin", "Kara", "Koç", "Kurt",
              "Özkan", "Şimşek", "Polat", "Özcan", "Korkmaz", "Çakır", "Erdoğan", "Yavuz", "Can",
              "Acar", "Şen", "Aktaş", "Güler", "Yalçın", "Güneş", "Bozkurt", "Bulut", "Keskin",
              "Ünal", "Turan", "Gül", "Özer", "Işık", "Kaplan", "Avcı", "Sarı", "Tekin", "Taş",
              "Köse", "Yüksel", "Ateş", "Aksoy", "Saraç", "Tosun", "Eren", "Uçar", "Karaca"]

TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def ascii_slug(s):
    return "".join(ch for ch in s.translate(TR_ASCII).lower() if ch.isalnum())


# --------------------------------------------------------------------------
# Yardımcılar
# --------------------------------------------------------------------------

class NameSource:
    """Faker (tr_TR) varsa onu, yoksa yerleşik listeleri kullanır."""

    def __init__(self, rng, seed, use_faker=True):
        self.rng = rng
        self.fake = None
        if use_faker:
            try:
                from faker import Faker
                self.fake = Faker("tr_TR")
                self.fake.seed_instance(seed)
            except ImportError:
                pass

    def person(self):
        if self.fake is not None:
            if self.rng.random() < 0.5:
                first = self.fake.first_name_male()
            else:
                first = self.fake.first_name_female()
            return first, self.fake.last_name()
        first = self.rng.choice(MALE_NAMES if self.rng.random() < 0.5 else FEMALE_NAMES)
        if self.rng.random() < 0.08:  # çift isim
            second = self.rng.choice(MALE_NAMES + FEMALE_NAMES)
            if second != first:
                first = f"{first} {second}"
        return first, self.rng.choice(LAST_NAMES)


def tc_kimlik(rng, used):
    """Geçerli algoritmaya uyan, tekil 11 haneli TC kimlik numarası."""
    while True:
        d = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(8)]
        d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
        d11 = (sum(d) + d10) % 10
        s = "".join(map(str, d)) + str(d10) + str(d11)
        if s not in used:
            used.add(s)
            return s


def phone(rng):
    return f"05{rng.randint(30, 59)} {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}"


def rand_date(rng, start, end):
    return start + timedelta(days=rng.randint(0, (end - start).days))


def weighted_choice(rng, items):
    r, acc = rng.random(), 0.0
    for val, w in items:
        acc += w
        if r <= acc:
            return val
    return items[-1][0]


def clip(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))


def letter_grade(score):
    for limit, letter in ((90, "AA"), (85, "BA"), (80, "BB"), (75, "CB"), (70, "CC"),
                          (65, "DC"), (60, "DD"), (50, "FD")):
        if score >= limit:
            return letter
    return "FF"


def werkzeug_pbkdf2(password, salt, iterations=600000):
    """Flask/Werkzeug check_password_hash ile uyumlu hash."""
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations)
    return f"pbkdf2:sha256:{iterations}${salt}${dk.hex()}"


def semesters_list(first_year, last_year):
    """first_year GÜZ'den last_year GÜZ'e kadar dönemler (akademik sıra ile)."""
    sems = []
    for y in range(first_year, last_year + 1):
        if y > first_year:
            sems.append((y, "BAHAR", date(y, 2, 9), date(y, 6, 12)))
            sems.append((y, "YAZ", date(y, 7, 6), date(y, 8, 21)))
        sems.append((y, "GÜZ", date(y, 9, 21), date(y + 1, 1, 15)))
    return sems


def academic_year(year, term):
    return year if term == "GÜZ" else year - 1


# --------------------------------------------------------------------------
# Üretici
# --------------------------------------------------------------------------

class Generator:
    def __init__(self, args):
        self.a = args
        self.rng = random.Random(args.seed)
        self.names = NameSource(self.rng, args.seed, use_faker=not args.no_faker)
        self.used_tc = set()
        self.used_email = set()
        self.tables = {}

    def sc(self, n, minimum=1):
        return max(minimum, int(round(n * self.a.scale)))

    def unique_email(self, local, domain):
        base, i = local, 1
        while f"{local}@{domain}" in self.used_email:
            i += 1
            local = f"{base}{i}"
        self.used_email.add(f"{local}@{domain}")
        return f"{local}@{domain}", local

    # ---------------------------------------------------------------- tanımlar
    def gen_faculties_departments(self):
        fac_rows, dept_rows = [], []
        self.depts = []  # (dept_id, name, code)
        fid = did = 0
        for fname, depts in FACULTIES.items():
            fid += 1
            fac_rows.append((fid, fname))
            for dname, code in depts:
                did += 1
                dept_rows.append((did, dname, fid))
                self.depts.append((did, dname, code))
        self.tables["Faculty"] = (["faculty_id", "name"], fac_rows)
        self.tables["Department"] = (["dept_id", "name", "faculty_id"], dept_rows)

    def gen_semesters(self):
        self.semesters = []
        rows = []
        for i, (y, term, sd, ed) in enumerate(semesters_list(self.a.first_year, self.a.last_year), 1):
            self.semesters.append({"id": i, "year": y, "term": term, "start": sd, "end": ed,
                                   "acad": academic_year(y, term)})
            rows.append((i, y, term, sd, ed))
        self.current_sem = self.semesters[-1]
        self.tables["Semester"] = (["semester_id", "year", "term", "start_date", "end_date"], rows)

    def gen_classrooms(self):
        n = self.sc(self.a.classrooms, 10)
        rows, self.rooms = [], []
        per_building = math.ceil(n / len(BUILDINGS))
        rid = 0
        for b in BUILDINGS:
            for k in range(per_building):
                if rid >= n:
                    break
                rid += 1
                floor = k // 12 + 1
                room_no = f"{b}-{floor}{k % 12 + 1:02d}"
                cap = self.rng.choice(ROOM_CAPACITIES)
                rows.append((rid, b, room_no, cap))
                self.rooms.append((rid, cap))
        self.tables["Classroom"] = (["room_id", "building", "room_no", "capacity"], rows)

    # ---------------------------------------------------------------- kişiler
    def gen_people(self):
        rng = self.rng
        person_rows, instr_rows, stud_rows, user_rows = [], [], [], []
        pid = 0
        n_instr = self.sc(self.a.instructors, len(self.depts))
        n_stud = self.sc(self.a.students, len(self.depts))
        pw_hash = werkzeug_pbkdf2(self.a.password, "ubsdemo2026")

        def add_person(first, last, birth, email):
            nonlocal pid
            pid += 1
            person_rows.append((pid, tc_kimlik(rng, self.used_tc), first, last, email,
                                phone(rng) if rng.random() < 0.9 else NULL, birth))
            return pid

        # Öğretim elemanları: her bölüme en az 1, kalanlar orantısız dağıtılır
        self.instr_by_dept = {d[0]: [] for d in self.depts}
        self.advisors_by_dept = {d[0]: [] for d in self.depts}
        dept_weights = [rng.uniform(0.5, 2.0) for _ in self.depts]
        for i in range(n_instr):
            dept_id = self.depts[i][0] if i < len(self.depts) else \
                rng.choices(self.depts, weights=dept_weights)[0][0]
            first, last = self.names.person()
            email, local = self.unique_email(f"{ascii_slug(first)}.{ascii_slug(last)}", "ubs.edu.tr")
            title = weighted_choice(rng, TITLES)
            birth = rand_date(rng, date(1958, 1, 1), date(1995, 12, 31))
            hire = rand_date(rng, max(date(birth.year + 26, 1, 1), date(1990, 1, 1)), date(2026, 9, 1))
            p = add_person(first, last, birth, email)
            office = f"{rng.choice(BUILDINGS)}-{rng.randint(1, 5)}{rng.randint(1, 40):02d}"
            instr_rows.append((p, dept_id, title, office if rng.random() < 0.95 else NULL, hire))
            user_rows.append((p, local, pw_hash, "instructor"))
            self.instr_by_dept[dept_id].append(p)
            if title != "Arş. Gör.":
                self.advisors_by_dept[dept_id].append(p)
        for d in self.depts:  # her bölümde en az bir danışman olsun
            if not self.advisors_by_dept[d[0]]:
                self.advisors_by_dept[d[0]] = list(self.instr_by_dept[d[0]])

        # Öğrenciler
        self.students = {}  # pid -> dict
        self.stud_by_dept_year = {}
        years = list(range(self.a.last_year - 7, self.a.last_year + 1))
        seq = {}
        stud_dept_weights = [rng.uniform(0.5, 2.0) for _ in self.depts]
        for _ in range(n_stud):
            di = rng.choices(range(len(self.depts)), weights=stud_dept_weights)[0]
            dept_id = self.depts[di][0]
            ey = rng.choice(years)
            seq[(dept_id, ey)] = seq.get((dept_id, ey), 0) + 1
            student_no = f"{ey}{di + 1:02d}{seq[(dept_id, ey)]:03d}"
            first, last = self.names.person()
            email, _ = self.unique_email(student_no, "ogr.ubs.edu.tr")
            birth = rand_date(rng, date(ey - 20, 1, 1), date(ey - 17, 9, 1))
            p = add_person(first, last, birth, email)
            # mezuniyet: 4 yıllık süre bitmişse mezun / ayrılmış
            if ey + 4 <= self.current_sem["acad"]:
                status = "GRADUATED" if rng.random() < 0.88 else "WITHDRAWN"
            else:
                status = "ACTIVE" if rng.random() < 0.96 else rng.choice(["SUSPENDED", "WITHDRAWN"])
            advisor = rng.choice(self.advisors_by_dept[dept_id]) if rng.random() < 0.97 else None
            self.students[p] = {"no": student_no, "dept": dept_id, "ey": ey, "status": status,
                                "advisor": advisor, "gpa": None,
                                "ability": rng.gauss(78, 11),
                                "absence": rng.betavariate(1.4, 11)}
            self.stud_by_dept_year.setdefault((dept_id, ey), []).append(p)
            user_rows.append((p, student_no, pw_hash, "student"))
        self.stud_rows = stud_rows  # gpa hesaplandıktan sonra doldurulur

        # Yöneticiler
        for i in range(self.a.admins):
            first, last = self.names.person()
            email, _ = self.unique_email(f"admin{i + 1}", "ubs.edu.tr")
            p = add_person(first, last, rand_date(rng, date(1970, 1, 1), date(1995, 1, 1)), email)
            user_rows.append((p, "admin" if i == 0 else f"admin{i + 1}", pw_hash, "admin"))

        self.tables["Person"] = (["person_id", "national_id", "first_name", "last_name", "email",
                                  "phone", "birth_date"], person_rows)
        self.tables["Instructor"] = (["person_id", "dept_id", "title", "office", "hire_date"], instr_rows)
        self.tables["AppUser"] = (["user_id", "person_id", "username", "password_hash", "role"],
                                  [(i, *r) for i, r in enumerate(user_rows, 1)])

    # ---------------------------------------------------------------- dersler
    def gen_courses(self):
        rng = self.rng
        n = self.sc(self.a.courses, len(self.depts) * 4)
        per_dept = [n // len(self.depts)] * len(self.depts)
        for i in range(n - sum(per_dept)):
            per_dept[i] += 1
        rows, prereq_rows = [], []
        self.courses = {}  # cid -> dict
        self.courses_by_dept_level = {}
        cid = 0
        for (dept_id, dname, code), cnt in zip(self.depts, per_dept):
            base = dname.replace(" Mühendisliği", "").replace(" Öğretmenliği", "")
            numbers = {lvl: rng.sample(range(1, 100), min(99, cnt // 4 + 1)) for lvl in range(1, 5)}
            for k in range(cnt):
                lvl = k % 4 + 1
                num = numbers[lvl].pop()
                cid += 1
                ccode = f"{code}{lvl}{num:02d}"
                name = f"{base} {rng.choice(COURSE_PHRASES[lvl])}{rng.choice(ROMAN)}"
                credits = rng.choice([2, 3, 3, 3, 4, 4, 5, 6])
                ects = min(10, credits + rng.randint(0, 3))
                rows.append((cid, ccode, name[:120], credits, ects, dept_id))
                self.courses[cid] = {"dept": dept_id, "level": lvl, "credits": credits,
                                     "difficulty": rng.gauss(0, 6)}
                self.courses_by_dept_level.setdefault((dept_id, lvl), []).append(cid)
        # Önkoşullar: yalnızca bir alt seviyeden, aynı bölümden
        for c, info in self.courses.items():
            lower = self.courses_by_dept_level.get((info["dept"], info["level"] - 1), [])
            if info["level"] >= 2 and lower and rng.random() < 0.4:
                for p in rng.sample(lower, min(len(lower), rng.choice([1, 1, 2]))):
                    prereq_rows.append((c, p))
        self.tables["Course"] = (["course_id", "code", "name", "credits", "ects", "dept_id"], rows)
        self.tables["Prerequisite"] = (["course_id", "prereq_course_id"], prereq_rows)

    # ---------------------------------------------------------------- şubeler
    def gen_sections(self):
        rng = self.rng
        n = self.sc(self.a.sections, len(self.semesters))
        weights = [0.3 if s["term"] == "YAZ" else 1.0 for s in self.semesters]
        tot = sum(weights)
        counts = [int(n * w / tot) for w in weights]
        for i in range(n - sum(counts)):
            counts[-1 - (i % len(counts))] += 1

        sec_rows, slot_rows = [], []
        self.sections = {}
        used_starts = set()       # (room, day, start_hour): şemadaki global UNIQUE
        occupied = set()          # (semester, room, day, hour): dönem içi çakışma
        rooms_sorted = sorted(self.rooms, key=lambda r: r[1])
        sid = slot_id = 0
        course_ids = list(self.courses)
        for sem, cnt in zip(self.semesters, counts):
            sec_no = {}
            for _ in range(cnt):
                # Bir ders en fazla 3 şube açar
                while True:
                    c = rng.choice(course_ids)
                    if sec_no.get(c, 0) < 3:
                        break
                sec_no[c] = sec_no.get(c, 0) + 1
                sid += 1
                quota = rng.choice(QUOTAS)
                if sem["term"] == "YAZ":
                    quota = min(quota, 60)
                instrs = self.instr_by_dept[self.courses[c]["dept"]]
                instr = rng.choice(instrs) if rng.random() < 0.98 else None
                self.sections[sid] = {"course": c, "sem": sem, "quota": quota, "instr": instr,
                                      "days": [], "cells": set()}
                sec_rows.append([sid, c, sem["id"], instr if instr else NULL, sec_no[c], quota, 0])

                # Haftalık program: 1 veya 2 oturum, her biri 1-3 saat
                n_slots = 2 if rng.random() < 0.55 else 1
                days = rng.sample(range(1, 6), n_slots)
                for day in days:
                    dur = rng.choice([1, 2, 2, 3])
                    big_enough = [r for r in rooms_sorted if r[1] >= quota] or rooms_sorted
                    placed = False
                    for _ in range(60):
                        room = rng.choice(big_enough)[0]
                        h = rng.choice(START_HOURS[: len(START_HOURS) - dur + 1])
                        cells = [(sem["id"], room, day, h + k) for k in range(dur)]
                        if (room, day, h) not in used_starts and not any(x in occupied for x in cells):
                            placed = True
                            break
                    if not placed:  # sıradan tara
                        for room, _cap in rooms_sorted:
                            for h in START_HOURS[: len(START_HOURS) - dur + 1]:
                                cells = [(sem["id"], room, day, h + k) for k in range(dur)]
                                if (room, day, h) not in used_starts and not any(x in occupied for x in cells):
                                    placed = True
                                    break
                            if placed:
                                break
                    if not placed:
                        continue  # bu gün için boş derslik yok
                    used_starts.add((room, day, h))
                    occupied.update(cells)
                    slot_id += 1
                    slot_rows.append((slot_id, sid, room, day, f"{h:02d}:30:00",
                                      f"{h + dur:02d}:20:00"))
                    self.sections[sid]["days"].append(day)
                    self.sections[sid]["cells"].update((day, h + k) for k in range(dur))
        self.sec_rows = sec_rows
        self.tables["ScheduleSlot"] = (["slot_id", "section_id", "room_id", "day_of_week",
                                        "start_time", "end_time"], slot_rows)

    # ---------------------------------------------------------------- kayıtlar
    def gen_enrollments(self):
        rng = self.rng
        cur = self.current_sem
        enr_rows, att_rows = [], []
        self.taken = {p: set() for p in self.students}       # alınan dersler
        load = {}                                              # (pid, sem) -> ders sayısı
        busy = {}                                              # (pid, sem) -> dolu (gün, saat)
        completed = {p: [] for p in self.students}            # (credits, point)
        att_sem_ids = {s["id"] for s in self.semesters[-self.a.attendance_semesters:]} \
            if self.a.attendance_semesters > 0 else set()

        # dönem -> o dönem aktif öğrenciler (dept, sınıf) bazında
        def active_pool(sem):
            pools, all_active = {}, []
            for (dept, ey), studs in self.stud_by_dept_year.items():
                lvl = sem["acad"] - ey + 1
                if 1 <= lvl <= 4:
                    act = [p for p in studs if not (sem is cur and self.students[p]["status"] != "ACTIVE")]
                    pools[(dept, lvl)] = act
                    all_active.extend(act)
            return pools, all_active

        eid = 0
        att_id = 0
        enrolled_count = {}
        sections_by_sem = {}
        for s_id, s in self.sections.items():
            sections_by_sem.setdefault(s["sem"]["id"], []).append(s_id)

        for sem in self.semesters:
            pools, all_active = active_pool(sem)
            if not all_active:
                continue
            cap = 3 if sem["term"] == "YAZ" else 7
            is_current = sem is cur
            sec_ids = sections_by_sem.get(sem["id"], [])
            rng.shuffle(sec_ids)
            for s_id in sec_ids:
                s = self.sections[s_id]
                c = s["course"]
                cinfo = self.courses[c]
                fill = rng.uniform(0.35, 0.8) if sem["term"] == "YAZ" else rng.uniform(0.65, 1.0)
                want = int(s["quota"] * fill)
                own = pools.get((cinfo["dept"], cinfo["level"]), [])
                chosen = set()

                def try_add(p):
                    if p in chosen or c in self.taken[p] or load.get((p, sem["id"]), 0) >= cap:
                        return False
                    if busy.get((p, sem["id"]), set()) & s["cells"]:  # ders saati çakışması
                        return False
                    chosen.add(p)
                    return True

                # %75 kendi bölüm/sınıf düzeyinden, kalanı seçmeli olarak herkesten
                own_target = int(want * 0.75)
                for p in rng.sample(own, len(own)):
                    if len(chosen) >= own_target:
                        break
                    try_add(p)
                tries = 0
                while len(chosen) < want and tries < want * 6:
                    tries += 1
                    try_add(rng.choice(all_active))

                cnt = 0
                for p in sorted(chosen):
                    st = self.students[p]
                    self.taken[p].add(c)
                    load[(p, sem["id"])] = load.get((p, sem["id"]), 0) + 1
                    busy.setdefault((p, sem["id"]), set()).update(s["cells"])
                    eid += 1
                    edate = datetime.combine(sem["start"] - timedelta(days=rng.randint(1, 10)),
                                             datetime.min.time()) + timedelta(minutes=rng.randint(480, 1380))
                    approver = st["advisor"]
                    mid = fin = letter = None
                    if is_current:
                        status = weighted_choice(rng, [("APPROVED", 0.82), ("PENDING", 0.13), ("REJECTED", 0.05)])
                    else:
                        status = weighted_choice(rng, [("COMPLETED", 0.95), ("DROPPED", 0.03), ("REJECTED", 0.02)])
                    if status == "PENDING" or approver is None:
                        approver_val, approved_at = NULL, NULL
                    else:
                        approver_val = approver
                        approved_at = edate + timedelta(hours=rng.randint(1, 72))

                    absence = clip(st["absence"] + rng.gauss(0, 0.04), 0, 0.9)
                    if status == "COMPLETED":
                        mean = st["ability"] - cinfo["difficulty"] - absence * 25
                        mid = round(clip(rng.gauss(mean, 12)), 2)
                        fin = round(clip(rng.gauss(mean, 14)), 2)
                        letter = letter_grade(0.4 * mid + 0.6 * fin)
                        completed[p].append((cinfo["credits"], GRADE_POINTS[letter]))
                    if status in ("PENDING", "APPROVED", "COMPLETED"):
                        cnt += 1

                    enr_rows.append((eid, p, s_id, edate, status, approver_val, approved_at,
                                     NULL if mid is None else mid, NULL if fin is None else fin,
                                     NULL if letter is None else letter))

                    # Yoklama: haftada bir (şubenin ilk ders günü)
                    if sem["id"] in att_sem_ids and status in ("APPROVED", "COMPLETED") and s["days"]:
                        weeks = 7 if sem["term"] == "YAZ" else 14
                        if is_current:
                            weeks = self.a.current_weeks
                        first_day = sem["start"] + timedelta(days=(s["days"][0] - 1 - sem["start"].weekday()) % 7)
                        for w in range(weeks):
                            att_id += 1
                            att_rows.append((att_id, eid, first_day + timedelta(weeks=w),
                                             0 if rng.random() < absence else 1))
                enrolled_count[s_id] = cnt

        for row in self.sec_rows:
            row[6] = enrolled_count.get(row[0], 0)

        # Student satırları (gpa ile)
        stud_rows = []
        for p, st in self.students.items():
            cr = completed[p]
            tot_cr = sum(c for c, _ in cr)
            if tot_cr:  # SQL ROUND ile aynı sonuç için Decimal + ROUND_HALF_UP
                gpa = str((Decimal(sum(Decimal(c) * Decimal(str(g)) for c, g in cr)) / tot_cr)
                          .quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            else:
                gpa = NULL
            stud_rows.append((p, st["no"], st["dept"], st["ey"], st["status"], gpa,
                              st["advisor"] if st["advisor"] else NULL))

        self.tables["Student"] = (["person_id", "student_no", "dept_id", "enroll_year", "status",
                                   "gpa", "advisor_id"], stud_rows)
        self.tables["Section"] = (["section_id", "course_id", "semester_id", "instructor_id",
                                   "section_no", "quota", "enrolled_count"], self.sec_rows)
        self.tables["Enrollment"] = (["enrollment_id", "student_id", "section_id", "enroll_date",
                                      "status", "approved_by", "approved_at", "midterm", "final",
                                      "letter_grade"], enr_rows)
        self.tables["Attendance"] = (["attendance_id", "enrollment_id", "att_date", "is_present"], att_rows)

    # ---------------------------------------------------------------- çıktı
    def write(self):
        os.makedirs(self.a.out, exist_ok=True)
        for name, (cols, rows) in self.tables.items():
            path = os.path.join(self.a.out, f"{name}.csv")
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                if self.a.header:
                    w.writerow(cols)
                w.writerows(rows)
            print(f"  {name:<13} {len(rows):>10,} satır -> {path}")

    def run(self):
        t0 = time.time()
        src = "Faker (tr_TR)" if self.names.fake else "yerleşik isim listeleri"
        print(f"Veri üretiliyor (seed={self.a.seed}, scale={self.a.scale}, isimler: {src})")
        self.gen_faculties_departments()
        self.gen_semesters()
        self.gen_classrooms()
        self.gen_people()
        self.gen_courses()
        self.gen_sections()
        self.gen_enrollments()
        self.write()
        print(f"Tamamlandı: {time.time() - t0:.1f} sn")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="UBS sentetik veri üreticisi")
    ap.add_argument("--out", default=os.path.join(here, "csv"), help="CSV çıktı klasörü")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scale", type=float, default=1.0, help="tüm hacimleri çarpar (ör. 0.1)")
    ap.add_argument("--students", type=int, default=20000)
    ap.add_argument("--instructors", type=int, default=1000)
    ap.add_argument("--courses", type=int, default=3000)
    ap.add_argument("--sections", type=int, default=5000)
    ap.add_argument("--classrooms", type=int, default=260)
    ap.add_argument("--admins", type=int, default=3)
    ap.add_argument("--first-year", type=int, default=2022, help="ilk GÜZ dönemi yılı")
    ap.add_argument("--last-year", type=int, default=2026, help="son (güncel) GÜZ dönemi yılı")
    ap.add_argument("--attendance-semesters", type=int, default=5,
                    help="yoklama üretilecek son dönem sayısı")
    ap.add_argument("--current-weeks", type=int, default=10,
                    help="güncel dönemde geçen hafta sayısı (yoklama)")
    ap.add_argument("--password", default="Ubs.2026!", help="tüm demo kullanıcılarının şifresi")
    ap.add_argument("--no-faker", action="store_true", help="Faker kurulu olsa da kullanma")
    ap.add_argument("--header", action="store_true",
                    help="CSV'lere başlık satırı ekle (load_data.sql IGNORE 1 LINES gerektirir)")
    Generator(ap.parse_args()).run()


if __name__ == "__main__":
    main()
