# 빵사조 수강신청 시스템

2026 데이터베이스 PBL 04조(빵사조) 기말 프로젝트입니다.
학생 · 교수 · 교직원이 각자 계정으로 로그인해 수강신청, 시간표 조회, 수업 관리를 하는 PyQt6 프로그램이며, 데이터는 학교 실습서버의 MySQL에 저장합니다.

| 이름 | 학번 | 맡은 부분 |
|---|---|---|
| 문서진 | 20250B210 | 학생 화면 (`gui/student_tabs.py`) |
| 서유정 | 20250B212 | DB 설계, SQL, DB 공통 함수, 기본 정보 관리, 스타일 (`sql/`, `app/db.py`, `init_db.py`, `gui/data_admin_tab.py`, `gui/style.qss`) |
| 이진우 | 20230B223 | 교수 · 교직원 화면 (`gui/professor_tabs.py`, `gui/staff_tabs.py`) |
| 윤서원 | 20250B223 | 로그인, 메인 창, 공통 위젯, 수업 입력창, 실행 파일 (`app/auth.py`, `gui/login_window.py`, `gui/main_window.py`, `gui/widgets.py`, `gui/course_dialog.py`, `main.py`) |

## 실행 방법

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp config.example.py config.py     # 서버 주소, 아이디, 비밀번호, DB 이름을 적는다
python3 init_db.py                 # 테이블을 새로 만들고 기본 데이터를 넣는다 (기존 데이터는 지워짐)
python3 main.py
```

`config.py`에는 비밀번호가 들어 있으므로 `.gitignore`에 넣어 깃허브에 올리지 않습니다.

## 테스트 계정

비밀번호는 모두 `1234`입니다.

| 역할 | 아이디 |
|---|---|
| 학생 | `20250B210`, `20250B212`, `20230B223`, `20250B223` (AI시스템과 2학년 1반) |
| 교수 | `p1001` ~ `p1012` (예: `p1007` 김재목) |
| 교직원 | `staff01` (홍길동) |

## 폴더 구조

```
main.py              프로그램 시작, 설정 파일·서버 접속 확인
init_db.py           schema.sql, seed.sql 실행
app/db.py            DB 연결, 조회·실행·트랜잭션, 시간 충돌 검사
app/auth.py          로그인 (SHA-256 비밀번호 비교)
gui/main_window.py   역할에 맞는 탭을 붙이는 메인 창
gui/*_tabs.py        역할별 화면
gui/widgets.py       표, 알림창, 시간표 공통 부품
gui/style.qss        전체 화면 스타일
sql/schema.sql       테이블과 제약조건
sql/seed.sql         학과, 반, 강의실, 과목, 교수, 학생, 수업 데이터
sql/queries.sql      요구사항별 SQL 모음
```

## 역할별 기능

| 역할 | 기능 | 탭 |
|---|---|---|
| 학생 | 수강 신청 | 수업 찾기·신청 |
| | 수강 정정 (같은 과목의 다른 분반으로) | 수강 내역·취소·정정 |
| | 수강 취소 | 수강 내역·취소·정정 |
| | 신청 교과목 조회 | 내 시간표, 수강 내역·취소·정정 |
| 교수 | 담당 교과목 조회 | 담당 교과목 |
| | 과목별 신청 학생 조회 | 교과목 상세·명단 |
| | 강의실 조회 | 건물·강의실별 |
| 교직원 | 교과목 추가 · 수정 · 삭제 · 조회 | 수업 관리 |
| | 교수별 · 학생별 교과목 조회 | 교수·학생별 |
| | 반별 시간표, 강의실 사용, 충돌 검사 | 반별 시간표, 건물·강의실, 충돌 검사 |
| | 학과 · 반 · 강의실 · 과목 · 교수 · 학생 삽입 · 수정 · 삭제 | 기본 정보 관리 |

## DB 설계

테이블 12개: Department, ClassGroup, Account, Student, Professor, Staff, Classroom, Subject, Course, Period, class_time, Registration

- 같은 과목은 한 번만 신청: `Registration`의 `UNIQUE(student_id, subject_id)`
- 신청한 수업과 과목이 서로 맞는지: `Registration(course_id, subject_id)` → `Course(course_id, subject_id)` 복합 외래키
- 수강생이 있는 수업은 삭제 불가: `ON DELETE RESTRICT`
- 학생을 지우면 수강 기록도 삭제: `ON DELETE CASCADE`
- 시간 충돌은 교시 번호가 아니라 `Period`의 실제 시각으로 비교 (주간·야간 교시의 시각이 다르기 때문)

## 문제 해결 기록

| 문제 | 원인 | 해결 |
|---|---|---|
| 주간·야간 수업이 겹치는데 충돌로 잡히지 않음 | 교시 번호로만 비교 | `Period` 테이블의 실제 시작·끝 시각으로 비교 |
| 수업 정정 중 실패하면 기존 수업까지 사라질 수 있음 | 취소와 신청을 따로 실행 | 두 작업을 한 트랜잭션으로 묶어 실패하면 전부 되돌림 |
| macOS 다크 모드에서 표 머리글·목록이 검게 보임 | 시스템 다크 테마가 스타일시트 빈 곳을 채움 | Fusion 스타일 고정 + 스타일시트 보완 |
| 시간이 `14:00:00`처럼 초까지 보임 | TIME 값을 그대로 문자열로 이어 붙임 | `LEFT(시각, 5)`로 시:분만 표시 |
| 수업 등록 창에서 없는 반을 고를 수 있음 | 학과·학년·반 콤보가 따로 동작 | 학과를 고르면 그 학과의 학년, 학년을 고르면 그 학년의 반만 나오게 변경 |
| 수강생이 있는 수업의 시간을 바꾸면 학생 시간표가 겹칠 수 있음 | 수업끼리의 충돌만 검사 | 저장 전에 그 수업을 신청한 학생의 다른 수업과도 충돌 검사 |
| 수강생이 있는 수업의 과목을 바꾸면 외래키 에러가 그대로 보임 | 복합 외래키가 과목 변경을 막음 | 저장 전에 수강생 수를 확인해 안내 문장으로 표시 |
| config.py에 한글이 있으면 `UnicodeEncodeError`로 종료 | 접속 정보는 latin-1로만 보낼 수 있음 | 시작할 때 이 에러를 잡아 안내 창 표시 |
| 깃 기록이 갈라지고 기본 브랜치가 꼬임 | 빈 저장소에 처음 올린 브랜치가 기본이 됨 | 기본 브랜치를 main으로 바꾸고, 각자 브랜치에서 PR로 합침 |
