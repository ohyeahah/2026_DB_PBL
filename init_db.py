
import os
import sys

import pymysql
from pymysql.constants import CLIENT

import config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQL_FILES = ["schema.sql", "seed.sql"]
CHECK_TABLES = ["Department", "ClassGroup", "Account", "Student", "Professor", "Staff",
                "Classroom", "Subject", "Course", "Period", "class_time", "Registration"]


def run_sql_file(cur, path):
    """sql 파일 하나를 통째로 실행한다. (문장이 여러 개라 MULTI_STATEMENTS 연결 필요)"""
    with open(path, encoding="utf-8") as f:
        cur.execute(f.read())
    while cur.nextset():   
        pass


def main():
    answer = input(f"[{config.DB_NAME}] 테이블을 모두 지우고 다시 만듭니다. 계속할까요? (y/n) ")
    if answer.strip().lower() != "y":
        print("취소했습니다.")
        return 1

    conn = pymysql.connect(
        host=config.DB_HOST, port=config.DB_PORT,
        user=config.DB_USER, password=config.DB_PASSWORD,
        database=config.DB_NAME, charset="utf8mb4",
        client_flag=CLIENT.MULTI_STATEMENTS,
    )
    try:
        with conn.cursor() as cur:
            for name in SQL_FILES:
                print(f"{name} 실행 중...")
                run_sql_file(cur, os.path.join(BASE_DIR, "sql", name))
            conn.commit()

            print("\n테이블별 행 수")
            for table in CHECK_TABLES:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"  {table:<13}{cur.fetchone()[0]:>4}")
    except pymysql.err.Error as err:
        conn.rollback()
        print(f"\n실패했습니다: {err}")
        return 1
    finally:
        conn.close()

    print("\n완료. 예상: Course 54, class_time 59, Subject 32, Professor 12, Student 4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
