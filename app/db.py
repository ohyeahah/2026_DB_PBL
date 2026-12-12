
from contextlib import contextmanager

import pymysql

import config

IntegrityError = pymysql.err.IntegrityError
DBError = pymysql.err.Error

_conn = None 


def get_conn():
    """MySQL 연결을 돌려준다. 끊겨 있으면 다시 연결한다."""
    global _conn
    if _conn is None:
        _conn = pymysql.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
            database=config.DB_NAME,
            charset="utf8mb4",                      # 한글
            cursorclass=pymysql.cursors.DictCursor,  # row["컬럼명"]으로 꺼내기
            autocommit=False,
        )

    _conn.ping(reconnect=True)
    return _conn


def query(sql, params=()):
    """SELECT 결과를 딕셔너리 리스트로 돌려준다."""
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    conn.commit()   
    return list(rows)


def query_one(sql, params=()):
    """SELECT 결과 한 행을 돌려준다. 없으면 None."""
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """INSERT/UPDATE/DELETE를 실행하고 바뀐 행 수를 돌려준다. 실패하면 되돌리고 에러를 그대로 올린다."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            count = cur.execute(sql, params)
        conn.commit()
        return count
    except Exception:
        conn.rollback()
        raise


@contextmanager
def transaction():
    """여러 문장을 한 묶음으로 실행한다.

    with db.transaction() as cur:
        cur.execute(...)
        cur.execute(...)
    블록이 끝나면 commit, 중간에 에러가 나면 전부 rollback 후 에러를 다시 올린다.
    """
    conn = get_conn()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def placeholders(values):
    """IN ( ) 안에 들어갈 '%s, %s, ...'를 개수만큼 만든다."""
    return ", ".join(["%s"] * len(values))


def find_time_conflicts(course_id, other_ids):
    """course_id 수업과 시간이 겹치는 수업을 other_ids 안에서 찾아 course_id 리스트로 돌려준다.

    교시 번호가 아니라 Period의 실제 시각으로 비교한다 (주간 2교시 10:00 / 야간 2교시 19:15).
    끝나는 순간 다음 수업이 시작해도 되므로 등호 없는 < 를 쓴다.
    """
    other_ids = [cid for cid in other_ids if cid != course_id]
    if not other_ids:
        return []
    sql = f"""
        SELECT DISTINCT b.course_id
        FROM class_time a
        JOIN Period a1 ON a1.period_type = a.period_type AND a1.period_no = a.begin_time
        JOIN Period a2 ON a2.period_type = a.period_type AND a2.period_no = a.end_time
        JOIN class_time b ON b.day = a.day
        JOIN Period b1 ON b1.period_type = b.period_type AND b1.period_no = b.begin_time
        JOIN Period b2 ON b2.period_type = b.period_type AND b2.period_no = b.end_time
        WHERE a.course_id = %s
          AND b.course_id IN ({placeholders(other_ids)})
          AND a1.start_time < b2.end_time
          AND b1.start_time < a2.end_time
        ORDER BY b.course_id
    """
    rows = query(sql, (course_id, *other_ids))
    return [row["course_id"] for row in rows]


def get_slots(course_ids):
    """시간표 격자(TimetableWidget)에 넘길 slots 리스트를 만든다."""
    if not course_ids:
        return []
    sql = f"""
        SELECT t.course_id, t.day, t.period_type, t.begin_time, t.end_time,
               s.subject_name, p.name AS prof_name, c.room_id
        FROM class_time t
        JOIN Course c    ON c.course_id = t.course_id
        JOIN Subject s   ON s.subject_id = c.subject_id
        JOIN Professor p ON p.prof_num = c.prof_num
        WHERE t.course_id IN ({placeholders(course_ids)})
    """
    rows = query(sql, tuple(course_ids))
    return [
        {
            "course_id": row["course_id"],
            "day": row["day"],
            "period_type": row["period_type"],
            "begin": row["begin_time"],
            "end": row["end_time"],
            "label": f"{row['subject_name']}\n{row['prof_name']}\n{row['room_id']}",
        }
        for row in rows
    ]


def course_label(course_id):
    """'데이터베이스 (김재목, 정보통신관 D0302)' 같은 한 줄 이름을 만든다."""
    row = query_one(
        """
        SELECT s.subject_name, p.name AS prof_name, r.building, c.room_id
        FROM Course c
        JOIN Subject s   ON s.subject_id = c.subject_id
        JOIN Professor p ON p.prof_num = c.prof_num
        JOIN Classroom r ON r.room_id = c.room_id
        WHERE c.course_id = %s
        """,
        (course_id,),
    )
    if row is None:
        return f"{course_id}번 수업"
    return f"{row['subject_name']} ({row['prof_name']}, {row['building']} {row['room_id']})"
