import re
from contextlib import contextmanager

import pyodbc
from flask import current_app, g

DatabaseError = pyodbc.Error

# Current academic semester, based on dates rather than insertion order.
CURRENT_TERM = """
    SELECT semester_id FROM Semester
    WHERE CURRENT_DATE BETWEEN start_date AND end_date
    ORDER BY start_date DESC, semester_id DESC LIMIT 1
"""

GRADE_POINTS = """
    CASE e.letter_grade WHEN 'AA' THEN 4.0 WHEN 'BA' THEN 3.5
       WHEN 'BB' THEN 3.0 WHEN 'CB' THEN 2.5 WHEN 'CC' THEN 2.0
       WHEN 'DC' THEN 1.5 WHEN 'DD' THEN 1.0 WHEN 'FD' THEN 0.5 ELSE 0 END
"""

ROLES = {"student": "ubs_student", "instructor": "ubs_instructor", "admin": "ubs_admin"}


class RuleError(ValueError):
    pass


def error_code(error):
    # pyodbc reports the MySQL error number only inside the message: "... (1062) (SQLExecDirectW)",
    # sometimes followed by further diagnostic records.
    match = re.search(r"\((\d+)\) \(SQL\w+\)", str(error.args[-1]))
    return int(match.group(1)) if match else None


def odbc_value(value):
    # Connector/ODBC hangs on braced SERVER/PORT values, so quote only when the value needs it.
    value = str(value)
    if not re.search(r"[;{}=]|^\s|\s$", value):
        return value
    return "{" + value.replace("}", "}}") + "}"


def connection_string(config):
    driver = config.get("driver") or next(
        (name for name in pyodbc.drivers() if name.startswith("MySQL ODBC") and "Unicode" in name), None)
    if driver is None:
        raise RuntimeError("MySQL ODBC Unicode sürücüsü bulunamadı (MySQL Connector/ODBC kurulmalı).")
    parts = {"DRIVER": driver, "SERVER": config["host"], "PORT": config["port"],
             "DATABASE": config["database"], "UID": config["user"], "PWD": config["password"],
             "CHARSET": "utf8mb4"}
    if config.get("socket"):
        parts["SOCKET"] = config["socket"]
    return ";".join(f"{key}={odbc_value(value)}" for key, value in parts.items())


class Cursor:
    """Wraps a pyodbc cursor so rows come back as dictionaries keyed by column name."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        if params:
            self.raw.execute(sql, list(params))
        else:
            self.raw.execute(sql)
        return self

    def executemany(self, sql, rows):
        self.raw.executemany(sql, rows)

    def fetchall(self):
        if self.raw.description is None:
            return []
        columns = [column[0] for column in self.raw.description]
        return [dict(zip(columns, row)) for row in self.raw.fetchall()]

    def fetchone(self):
        row = self.raw.fetchone()
        return dict(zip([column[0] for column in self.raw.description], row)) if row else None

    def __iter__(self):
        return iter(self.fetchall())


def connection():
    if "db" not in g:
        db = pyodbc.connect(connection_string(current_app.config["DATABASE"]), autocommit=True)
        # SQL text and str parameters go to the Unicode driver as UTF-16 (pyodbc's default).
        # Forcing UTF-8 here makes the driver read the bytes in the Windows code page and garbles
        # every non-ASCII literal or alias inside the SQL ("Gün" -> "GÃ¼n").
        db.setdecoding(pyodbc.SQL_CHAR, encoding="utf-8")
        db.execute("SET SESSION time_zone = '+03:00'")
        g.db = db
    return g.db


def activate_role(role):
    # The application account holds no data privileges of its own (see security.sql).
    connection().execute(f"SET ROLE {ROLES[role]}")


def close_connection(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=()):
    return Cursor(connection().cursor()).execute(sql, params).fetchall()


@contextmanager
def transaction():
    cursor = Cursor(connection().cursor())
    cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    cursor.execute("START TRANSACTION")
    try:
        yield cursor
        cursor.execute("COMMIT")
    except Exception:
        cursor.execute("ROLLBACK")
        raise


def one(cursor, sql, params):
    return cursor.execute(sql, params).fetchone()
