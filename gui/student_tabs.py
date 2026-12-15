from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from app import db
from gui import widgets


def load_my_courses(student_id):
    """학생이 신청한 수업 상세 목록을 한 번의 쿼리로 조회한다."""
    sql = """
        SELECT c.course_id, s.subject_name, p.name AS prof_name,
               r.building, c.room_id, r.room_name, c.dept_id, c.grade, c.class_no,
               GROUP_CONCAT(
                   CONCAT(
                       t.day, ' ',
                       IF(t.period_type = '야간', '야간 ', ''),
                       IF(t.begin_time = t.end_time,
                          CONCAT(t.begin_time, '교시'),
                          CONCAT(t.begin_time, '~', t.end_time, '교시')),
                       ' (', LEFT(p1.start_time, 5), '~', LEFT(p2.end_time, 5), ')'
                   )
                   ORDER BY FIELD(t.day, '월', '화', '수', '목', '금', '토'), t.begin_time
                   SEPARATOR ', '
               ) AS time_text
        FROM Registration reg
        JOIN Course c ON reg.course_id = c.course_id
        JOIN Subject s ON c.subject_id = s.subject_id
        JOIN Professor p ON c.prof_num = p.prof_num
        JOIN Classroom r ON c.room_id = r.room_id
        LEFT JOIN class_time t ON c.course_id = t.course_id
        LEFT JOIN Period p1 ON p1.period_type = t.period_type AND p1.period_no = t.begin_time
        LEFT JOIN Period p2 ON p2.period_type = t.period_type AND p2.period_no = t.end_time
        WHERE reg.student_id = %s
        GROUP BY c.course_id, s.subject_name, p.name, r.building, c.room_id, r.room_name, c.dept_id, c.grade, c.class_no
        ORDER BY c.course_id
    """
    rows = db.query(sql, (student_id,))
    return [dict(row) for row in rows]


def load_my_course_ids(student_id):
    """학생이 신청한 수업 번호 목록을 돌려준다."""
    sql = "SELECT course_id FROM Registration WHERE student_id = %s ORDER BY course_id"
    rows = db.query(sql, (student_id,))
    return [row["course_id"] for row in rows]


def format_course_time(course_id):
    """수업의 요일과 교시 및 실제 시각 정보를 한 줄 문자열로 만든다."""
    sql = """
        SELECT t.day, t.period_type, t.begin_time, t.end_time,
               p1.start_time, p2.end_time AS end_clock
        FROM class_time t
        JOIN Period p1 ON p1.period_type = t.period_type AND p1.period_no = t.begin_time
        JOIN Period p2 ON p2.period_type = t.period_type AND p2.period_no = t.end_time
        WHERE t.course_id = %s
        ORDER BY FIELD(t.day, '월', '화', '수', '목', '금', '토'), t.begin_time
    """
    rows = db.query(sql, (course_id,))
    parts = []
    for row in rows:
        prefix = "야간 " if row["period_type"] == "야간" else ""
        if row["begin_time"] == row["end_time"]:
            period_str = f"{row['begin_time']}교시"
        else:
            period_str = f"{row['begin_time']}~{row['end_time']}교시"
        parts.append(f"{row['day']} {prefix}{period_str} ({widgets.format_time(row['start_time'])}~{widgets.format_time(row['end_clock'])})")
    return ", ".join(parts)


def load_departments():
    """전체 학과 목록을 (학과명, 학과번호) 형태로 돌려준다."""
    rows = db.query("SELECT dept_id, dept_name FROM Department ORDER BY dept_id")
    return [(row["dept_name"], row["dept_id"]) for row in rows]


def load_class_numbers():
    """ClassGroup 테이블에서 반 번호 목록을 중복 없이 조회한다."""
    rows = db.query("SELECT DISTINCT class_no FROM ClassGroup ORDER BY class_no")
    return [(f"{row['class_no']}반", row["class_no"]) for row in rows]


def load_student_info(student_id):
    """학생의 소속 학과와 학년 정보를 조회한다."""
    sql = "SELECT dept_id, grade, class_no FROM Student WHERE student_id = %s"
    return db.query_one(sql, (student_id,))


def search_courses(dept_id, grade, class_no, keyword, student_id):
    """검색 조건에 맞는 개설 수업 목록을 한 번의 쿼리로 조회한다."""
    sql = """
        SELECT c.course_id, s.subject_name, p.name AS prof_name,
               r.building, c.room_id, r.room_name, c.grade, c.class_no,
               GROUP_CONCAT(
                   CONCAT(
                       t.day, ' ',
                       IF(t.period_type = '야간', '야간 ', ''),
                       IF(t.begin_time = t.end_time,
                          CONCAT(t.begin_time, '교시'),
                          CONCAT(t.begin_time, '~', t.end_time, '교시')),
                       ' (', LEFT(p1.start_time, 5), '~', LEFT(p2.end_time, 5), ')'
                   )
                   ORDER BY FIELD(t.day, '월', '화', '수', '목', '금', '토'), t.begin_time
                   SEPARATOR ', '
               ) AS time_text
        FROM Course c
        JOIN Subject s ON c.subject_id = s.subject_id
        JOIN Professor p ON c.prof_num = p.prof_num
        JOIN Classroom r ON c.room_id = r.room_id
        LEFT JOIN class_time t ON c.course_id = t.course_id
        LEFT JOIN Period p1 ON p1.period_type = t.period_type AND p1.period_no = t.begin_time
        LEFT JOIN Period p2 ON p2.period_type = t.period_type AND p2.period_no = t.end_time
        WHERE 1 = 1
    """
    params = []
    if dept_id is not None:
        sql += " AND c.dept_id = %s"
        params.append(dept_id)
    if grade is not None:
        sql += " AND c.grade = %s"
        params.append(grade)
    if class_no is not None:
        sql += " AND c.class_no = %s"
        params.append(class_no)
    if keyword:
        sql += " AND s.subject_name LIKE %s"
        params.append(f"%{keyword.strip()}%")

    sql += """
        GROUP BY c.course_id, s.subject_name, p.name, r.building, c.room_id, r.room_name, c.grade, c.class_no
        ORDER BY c.course_id
    """
    rows = db.query(sql, tuple(params))
    my_ids = set(load_my_course_ids(student_id))

    result = []
    for row in rows:
        item = dict(row)
        item["time_text"] = item["time_text"] or ""
        item["target_text"] = f"{item['grade']}-{item['class_no']}"
        item["enrolled"] = item["course_id"] in my_ids
        result.append(item)
    return result


def check_register(student_id, course_id):
    """수강신청 전 중복, 동일 과목 분반, 시간 충돌을 검사한다."""
    if course_id is None:
        return "신청할 수업을 먼저 선택하세요."

    dup = db.query_one(
        "SELECT 1 FROM Registration WHERE student_id = %s AND course_id = %s",
        (student_id, course_id),
    )
    if dup:
        return "이미 신청한 수업입니다."

    target = db.query_one(
        """
        SELECT c.subject_id, s.subject_name
        FROM Course c
        JOIN Subject s ON c.subject_id = s.subject_id
        WHERE c.course_id = %s
        """,
        (course_id,),
    )
    if not target:
        return "존재하지 않는 수업입니다."

    same_sub = db.query_one(
        """
        SELECT 1
        FROM Registration reg
        JOIN Course c ON reg.course_id = c.course_id
        WHERE reg.student_id = %s AND c.subject_id = %s
        """,
        (student_id, target["subject_id"]),
    )
    if same_sub:
        return f"같은 과목({target['subject_name']})의 다른 분반을 이미 신청했습니다. 분반을 바꾸려면 [정정]을 쓰세요."

    my_ids = load_my_course_ids(student_id)
    conflicts = db.find_time_conflicts(course_id, my_ids)
    if conflicts:
        first_id = conflicts[0]
        info_row = db.query_one(
            """
            SELECT s.subject_name
            FROM Course c
            JOIN Subject s ON c.subject_id = s.subject_id
            WHERE c.course_id = %s
            """,
            (first_id,),
        )
        sub_name = info_row["subject_name"] if info_row else str(first_id)
        time_str = format_course_time(first_id)
        return f"시간이 겹칩니다: {sub_name} ({time_str})"

    return None


def register(student_id, course_id):
    """수강신청 테이블에 신청 내역을 저장한다."""
    row = db.query_one("SELECT subject_id FROM Course WHERE course_id = %s", (course_id,))
    if not row:
        raise ValueError("존재하지 않는 수업입니다.")
    db.execute(
        "INSERT INTO Registration (student_id, course_id, subject_id) VALUES (%s, %s, %s)",
        (student_id, course_id, row["subject_id"]),
    )


def cancel(student_id, course_id):
    """수강신청 테이블에서 해당 수업을 삭제한다."""
    db.execute(
        "DELETE FROM Registration WHERE student_id = %s AND course_id = %s",
        (student_id, course_id),
    )


def load_other_sections(course_id):
    """현재 수업과 같은 과목의 다른 분반 목록을 조회한다."""
    sql = """
        SELECT c.course_id, s.subject_name, p.name AS prof_name,
               r.building, c.room_id, r.room_name, c.grade, c.class_no,
               GROUP_CONCAT(
                   CONCAT(
                       t.day, ' ',
                       IF(t.period_type = '야간', '야간 ', ''),
                       IF(t.begin_time = t.end_time,
                          CONCAT(t.begin_time, '교시'),
                          CONCAT(t.begin_time, '~', t.end_time, '교시')),
                       ' (', LEFT(p1.start_time, 5), '~', LEFT(p2.end_time, 5), ')'
                   )
                   ORDER BY FIELD(t.day, '월', '화', '수', '목', '금', '토'), t.begin_time
                   SEPARATOR ', '
               ) AS time_text
        FROM Course c
        JOIN Course base ON c.subject_id = base.subject_id
        JOIN Subject s ON c.subject_id = s.subject_id
        JOIN Professor p ON c.prof_num = p.prof_num
        JOIN Classroom r ON c.room_id = r.room_id
        LEFT JOIN class_time t ON c.course_id = t.course_id
        LEFT JOIN Period p1 ON p1.period_type = t.period_type AND p1.period_no = t.begin_time
        LEFT JOIN Period p2 ON p2.period_type = t.period_type AND p2.period_no = t.end_time
        WHERE base.course_id = %s AND c.course_id <> %s
        GROUP BY c.course_id, s.subject_name, p.name, r.building, c.room_id, r.room_name, c.grade, c.class_no
        ORDER BY c.course_id
    """
    rows = db.query(sql, (course_id, course_id))
    return [dict(row) for row in rows]


def change_section(student_id, old_id, new_id):
    """기존 수업을 삭제하고 새 분반으로 한 트랜잭션 안에서 정정한다."""
    other_ids = [cid for cid in load_my_course_ids(student_id) if cid != old_id]
    conflicts = db.find_time_conflicts(new_id, other_ids)
    if conflicts:
        first_id = conflicts[0]
        info_row = db.query_one(
            """
            SELECT s.subject_name
            FROM Course c
            JOIN Subject s ON c.subject_id = s.subject_id
            WHERE c.course_id = %s
            """,
            (first_id,),
        )
        sub_name = info_row["subject_name"] if info_row else str(first_id)
        time_str = format_course_time(first_id)
        return f"시간이 겹칩니다: {sub_name} ({time_str})"

    row = db.query_one("SELECT subject_id FROM Course WHERE course_id = %s", (new_id,))
    if not row:
        return "존재하지 않는 수업입니다."

    with db.transaction() as cur:
        cur.execute(
            "DELETE FROM Registration WHERE student_id = %s AND course_id = %s",
            (student_id, old_id),
        )
        cur.execute(
            "INSERT INTO Registration (student_id, course_id, subject_id) VALUES (%s, %s, %s)",
            (student_id, new_id, row["subject_id"]),
        )
    return None


class SectionDialog(QDialog):
    """같은 과목의 다른 분반을 고르는 정정 대화창."""

    def __init__(self, parent, sections):
        super().__init__(parent)
        self.setWindowTitle("분반 정정")
        self.resize(720, 320)
        self.selected_course_id = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("변경할 분반을 선택하세요."))

        self.table = QTableWidget()
        headers = ["번호", "과목", "교수", "건물", "강의실", "시간", "대상"]
        rows = []
        ids = []
        for s in sections:
            rows.append([
                s["course_id"],
                s["subject_name"],
                s["prof_name"],
                s["building"],
                f"{s['room_id']} {s['room_name']}",
                s["time_text"] or "",
                f"{s['grade']}-{s['class_no']}",
            ])
            ids.append(s["course_id"])
        widgets.fill_table(self.table, headers, rows, ids)
        layout.addWidget(self.table)

        btn_bar = QHBoxLayout()
        btn_bar.addStretch()
        self.ok_btn = QPushButton("선택한 분반으로 변경")
        self.cancel_btn = QPushButton("닫기")
        self.ok_btn.clicked.connect(self.on_confirm)
        self.cancel_btn.clicked.connect(self.reject)
        btn_bar.addWidget(self.ok_btn)
        btn_bar.addWidget(self.cancel_btn)
        layout.addLayout(btn_bar)

    def on_confirm(self):
        """선택한 분반 번호를 저장하고 창을 닫는다."""
        cid = widgets.selected_id(self.table)
        if cid is None:
            widgets.error(self, "변경할 분반을 먼저 선택하세요.")
            return
        self.selected_course_id = cid
        self.accept()


class MyTimetableTab(QWidget):
    """학생의 주간 시간표 탭."""

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.student_id = user["id"]

        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self.title_label = QLabel("내 시간표")
        self.hint_label = QLabel("수업 칸을 더블클릭하면 상세 정보를 확인할 수 있습니다.")
        top_bar.addWidget(self.title_label)
        top_bar.addStretch()
        top_bar.addWidget(self.hint_label)
        layout.addLayout(top_bar)

        self.empty_label = QLabel("아직 신청한 수업이 없습니다.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        self.timetable = widgets.TimetableWidget()
        self.timetable.course_clicked.connect(self.on_course_clicked)
        layout.addWidget(self.timetable)

        self.refresh()

    def refresh(self):
        """신청한 수업 목록을 다시 읽어 시간표 격자를 갱신한다."""
        course_ids = load_my_course_ids(self.student_id)
        self.title_label.setText(f"내 시간표 (수강 {len(course_ids)}과목)")
        self.empty_label.setVisible(len(course_ids) == 0)
        slots = db.get_slots(course_ids) if course_ids else []
        self.timetable.set_slots(slots)

    def on_course_clicked(self, course_id):
        """시간표 칸을 더블클릭했을 때 수업 상세 정보를 띄운다."""
        row = db.query_one(
            """
            SELECT c.course_id, s.subject_name, p.name AS prof_name,
                   r.building, c.room_id, r.room_name, c.grade, c.class_no
            FROM Course c
            JOIN Subject s ON c.subject_id = s.subject_id
            JOIN Professor p ON c.prof_num = p.prof_num
            JOIN Classroom r ON c.room_id = r.room_id
            WHERE c.course_id = %s
            """,
            (course_id,),
        )
        if not row:
            return
        time_text = format_course_time(course_id)
        msg = (
            f"수업번호: {row['course_id']}\n"
            f"과목명: {row['subject_name']}\n"
            f"담당교수: {row['prof_name']}\n"
            f"건물: {row['building']}\n"
            f"강의실: {row['room_id']} ({row['room_name']})\n"
            f"대상: {row['grade']}학년 {row['class_no']}반\n"
            f"시간: {time_text}"
        )
        widgets.info(self, msg)


class CourseSearchTab(QWidget):
    """개설 수업 검색 및 수강신청 탭."""

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.student_id = user["id"]

        layout = QVBoxLayout(self)

        filter_bar = QHBoxLayout()
        filter_bar.addWidget(QLabel("학과"))
        self.dept_combo = widgets.combo([("전체", None)] + load_departments())
        filter_bar.addWidget(self.dept_combo)

        filter_bar.addWidget(QLabel("학년"))
        self.grade_combo = widgets.combo(
            [("전체", None), ("1학년", 1), ("2학년", 2), ("3학년", 3), ("4학년", 4)]
        )
        filter_bar.addWidget(self.grade_combo)

        filter_bar.addWidget(QLabel("반"))
        self.class_combo = widgets.combo([("전체", None)] + load_class_numbers())
        filter_bar.addWidget(self.class_combo)

        filter_bar.addWidget(QLabel("과목명"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("과목명 검색어")
        self.keyword_input.returnPressed.connect(self.on_search)
        filter_bar.addWidget(self.keyword_input)

        self.search_btn = QPushButton("검색")
        self.search_btn.clicked.connect(self.on_search)
        filter_bar.addWidget(self.search_btn)
        layout.addLayout(filter_bar)

        self.table = QTableWidget()
        layout.addWidget(self.table)

        bottom_bar = QHBoxLayout()
        self.count_label = QLabel("검색 결과 0건")
        self.register_btn = QPushButton("선택한 수업 신청")
        self.register_btn.clicked.connect(self.on_register)
        bottom_bar.addWidget(self.count_label)
        bottom_bar.addStretch()
        bottom_bar.addWidget(self.register_btn)
        layout.addLayout(bottom_bar)

        self.set_default_filters()
        self.refresh()

    def set_default_filters(self):
        """처음 열 때 학생 본인의 소속 학과와 학년을 기본 선택한다."""
        info = load_student_info(self.student_id)
        if not info:
            return
        dept_idx = self.dept_combo.findData(info["dept_id"])
        if dept_idx >= 0:
            self.dept_combo.setCurrentIndex(dept_idx)
        grade_idx = self.grade_combo.findData(info["grade"])
        if grade_idx >= 0:
            self.grade_combo.setCurrentIndex(grade_idx)

    def refresh(self):
        """현재 검색 조건으로 개설 수업 표를 다시 채운다."""
        dept_id = self.dept_combo.currentData()
        grade = self.grade_combo.currentData()
        class_no = self.class_combo.currentData()
        keyword = self.keyword_input.text()

        courses = search_courses(dept_id, grade, class_no, keyword, self.student_id)
        headers = ["번호", "과목", "교수", "건물", "강의실", "시간", "대상", "상태"]
        rows = []
        ids = []
        for c in courses:
            room_text = f"{c['room_id']} {c['room_name']}"
            status_text = "신청함" if c["enrolled"] else ""
            rows.append([
                c["course_id"],
                c["subject_name"],
                c["prof_name"],
                c["building"],
                room_text,
                c["time_text"],
                c["target_text"],
                status_text,
            ])
            ids.append(c["course_id"])

        widgets.fill_table(self.table, headers, rows, ids)
        self.count_label.setText(f"검색 결과 {len(courses)}건")

        for row_idx, c in enumerate(courses):
            if c["enrolled"]:
                for col_idx in range(len(headers)):
                    item = self.table.item(row_idx, col_idx)
                    if item:
                        item.setForeground(QColor("#888888"))

    def on_search(self):
        """검색 버튼 클릭 시 표를 새로고침한다."""
        self.refresh()

    def on_register(self):
        """선택한 수업을 검증한 뒤 수강신청을 진행한다."""
        course_id = widgets.selected_id(self.table)
        err_msg = check_register(self.student_id, course_id)
        if err_msg:
            widgets.error(self, err_msg)
            return

        label = db.course_label(course_id)
        if not widgets.ask(self, f"{label}\n이 수업을 신청할까요?"):
            return

        try:
            register(self.student_id, course_id)
        except ValueError as e:
            widgets.error(self, str(e))
            return
        except db.IntegrityError as e:
            widgets.error(self, f"수강신청에 실패했습니다: {e}")
            return
        except db.DBError as e:
            widgets.error(self, f"데이터베이스 오류가 발생했습니다: {e}")
            return

        widgets.info(self, "수강신청이 완료되었습니다.")
        self.refresh()


class MyCoursesTab(QWidget):
    """신청한 수강 내역 조회, 취소 및 분반 정정 탭."""

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.student_id = user["id"]

        layout = QVBoxLayout(self)

        self.table = QTableWidget()
        layout.addWidget(self.table)

        bottom_bar = QHBoxLayout()
        self.total_label = QLabel("총 0과목")
        self.change_btn = QPushButton("분반 정정")
        self.cancel_btn = QPushButton("선택한 수업 취소")
        self.change_btn.clicked.connect(self.on_change_section)
        self.cancel_btn.clicked.connect(self.on_cancel)
        bottom_bar.addWidget(self.total_label)
        bottom_bar.addStretch()
        bottom_bar.addWidget(self.change_btn)
        bottom_bar.addWidget(self.cancel_btn)
        layout.addLayout(bottom_bar)

        self.refresh()

    def refresh(self):
        """신청한 수업 내역을 다시 읽어 표를 채운다."""
        courses = load_my_courses(self.student_id)
        headers = ["번호", "과목", "교수", "건물", "강의실", "시간"]
        rows = []
        ids = []
        for c in courses:
            rows.append([
                c["course_id"],
                c["subject_name"],
                c["prof_name"],
                c["building"],
                f"{c['room_id']} {c['room_name']}",
                c["time_text"] or "",
            ])
            ids.append(c["course_id"])

        widgets.fill_table(self.table, headers, rows, ids)
        self.total_label.setText(f"총 {len(courses)}과목")

    def on_change_section(self):
        """선택한 수업을 같은 과목의 다른 분반으로 변경한다."""
        old_id = widgets.selected_id(self.table)
        if old_id is None:
            widgets.error(self, "정정할 수업을 먼저 선택하세요.")
            return

        sections = load_other_sections(old_id)
        if not sections:
            widgets.info(self, "변경할 수 있는 다른 분반이 없습니다.")
            return

        dlg = SectionDialog(self, sections)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.selected_course_id is None:
            return

        new_id = dlg.selected_course_id
        if not widgets.ask(self, f"지금: {format_course_time(old_id)}\n변경: {format_course_time(new_id)}\n{db.course_label(new_id)}\n이 분반으로 정정할까요?"):
            return
        try:
            err_msg = change_section(self.student_id, old_id, new_id)
        except db.IntegrityError as e:
            widgets.error(self, f"분반 정정에 실패했습니다: {e}")
            return
        except db.DBError as e:
            widgets.error(self, f"데이터베이스 오류가 발생했습니다: {e}")
            return

        if err_msg:
            widgets.error(self, err_msg)
            return

        widgets.info(self, "분반 정정이 완료되었습니다.")
        self.refresh()

    def on_cancel(self):
        """선택한 수업을 확인 후 취소한다."""
        course_id = widgets.selected_id(self.table)
        if course_id is None:
            widgets.error(self, "취소할 수업을 먼저 선택하세요.")
            return

        label = db.course_label(course_id)
        if not widgets.ask(self, f"{label}\n이 수업을 취소할까요?"):
            return

        try:
            cancel(self.student_id, course_id)
        except db.DBError as e:
            widgets.error(self, f"수강 취소에 실패했습니다: {e}")
            return

        widgets.info(self, "수강 취소가 완료되었습니다.")
        self.refresh()


def make_tabs(user):
    """학생 역할의 탭 목록을 (제목, 위젯) 형태로 돌려준다."""
    return [
        ("내 시간표", MyTimetableTab(user)),
        ("수업 찾기·신청", CourseSearchTab(user)),
        ("수강 내역·취소·정정", MyCoursesTab(user)),
    ]