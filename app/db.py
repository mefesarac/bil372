from contextlib import contextmanager

import mysql.connector
from flask import current_app, g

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


class RuleError(ValueError):
    pass


def connection():
    if "db" not in g:
        g.db = mysql.connector.connect(**current_app.config["DATABASE"], autocommit=True)
        with g.db.cursor() as cursor:
            cursor.execute("SET SESSION time_zone = '+03:00'")
    return g.db


def close_connection(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=()):
    with connection().cursor(dictionary=True) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


@contextmanager
def transaction():
    db = connection()
    db.start_transaction(isolation_level="READ COMMITTED")
    try:
        with db.cursor(dictionary=True, buffered=True) as cursor:
            yield cursor
        db.commit()
    except Exception:
        db.rollback()
        raise


def one(cursor, sql, params):
    cursor.execute(sql, params)
    return cursor.fetchone()
