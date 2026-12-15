# 교수 탭, 공통 교과목 조회
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QTableWidget, QVBoxLayout, QWidget

from app import db
from gui import widgets


HEADERS = ('번호', '과목', '교수', '학과', '학년', '반', '건물', '강의실', '시간', '수강 인원')


def load_courses(prof_num=None, building=None, room_id=None, course_id=None):
    # 선택 조건과 일치하는 교과목을 한 번에 조회
    filters, params = [], []
    for col, value in [('c.prof_num', prof_num), ('r.building', building),
                       ('c.room_id', room_id), ('c.course_id', course_id)]:
        if value is not None:
            filters.append(col + ' = %s')
            params.append(value)
    where = ' WHERE ' + ' AND '.join(filters) if filters else ''
    return db.query('''
        SELECT c.course_id, s.subject_name, p.name AS professor, d.dept_name,
               c.grade, c.class_no, r.building, c.room_id, r.room_name,
               COALESCE(t.time_text, '') AS time_text,
               COALESCE(n.students, 0) AS students
        FROM Course c JOIN Subject s ON c.subject_id=s.subject_id
        JOIN Professor p ON c.prof_num=p.prof_num
        JOIN Department d ON c.dept_id=d.dept_id
        JOIN Classroom r ON c.room_id=r.room_id
        LEFT JOIN (
            SELECT ct.course_id, GROUP_CONCAT(
                CONCAT(ct.day, ' ', ct.period_type, ' ',
                       IF(ct.begin_time = ct.end_time, ct.begin_time, CONCAT(ct.begin_time, '~', ct.end_time)),
                       '교시 (', LEFT(a.start_time, 5), '~', LEFT(b.end_time, 5), ')')
                ORDER BY FIELD(ct.day,'월','화','수','목','금','토'), a.start_time
                SEPARATOR ', ') AS time_text
            FROM class_time ct
            JOIN Period a ON a.period_type=ct.period_type AND a.period_no=ct.begin_time
            JOIN Period b ON b.period_type=ct.period_type AND b.period_no=ct.end_time
            GROUP BY ct.course_id
        ) t ON c.course_id=t.course_id
        LEFT JOIN (SELECT course_id, COUNT(*) AS students FROM Registration GROUP BY course_id) n
            ON n.course_id=c.course_id
    ''' + where + ' ORDER BY c.course_id', tuple(params))


def fill_courses(table, rows):
    # 교과목 목록을 공통 표 형식으로 표시
    keys = ('course_id', 'subject_name', 'professor', 'dept_name', 'grade', 'class_no', 'building')
    values = [tuple(r[k] for k in keys) + (f"{r['room_id']} {r['room_name']}", r['time_text'], r['students']) for r in rows]
    widgets.fill_table(table, list(HEADERS), values, [r['course_id'] for r in rows])


def set_choices(box, items):
    # 콤보박스 항목을 교체하고 가능하면 기존 선택을 유지
    current = box.currentData()
    blocked = box.blockSignals(True)
    try:
        box.clear()
        for label, value in items:
            box.addItem(label, value)
        index = box.findData(current)
        if index >= 0:
            box.setCurrentIndex(index)
    finally:
        box.blockSignals(blocked)


def show_course(parent, course_id, prof_num=None):
    # 시간표에서 선택한 교과목의 정보 표시
    try:
        rows = load_courses(prof_num=prof_num, course_id=course_id)
        if rows:
            r = rows[0]
            widgets.info(parent, f"{r['subject_name']} · {r['professor']}\n{r['building']} {r['room_id']} {r['room_name']}\n{r['time_text']}")
    except db.DBError as exc:
        widgets.error(parent, f'교과목 조회 실패: {exc}')


class MyCoursesTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.prof_num = user['id']
        self.table = QTableWidget()
        QVBoxLayout(self).addWidget(self.table)

    def refresh(self):
        # 담당 교과목 표 갱신
        try:
            fill_courses(self.table, load_courses(prof_num=self.prof_num))
        except db.DBError as exc:
            widgets.error(self, f'담당 교과목 조회 실패: {exc}')


class CourseDetailTab(QWidget):
    def __init__(self, user, all_courses=False):
        super().__init__()
        self.prof_num = None if all_courses else user['id']
        self.courses = QComboBox()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.table = QTableWidget()
        layout = QVBoxLayout(self)
        for widget in (self.courses, self.summary, self.table):
            layout.addWidget(widget)
        self.courses.currentIndexChanged.connect(self.on_course_changed)

    def refresh(self):
        # 선택 가능한 교과목과 명단 갱신
        try:
            rows = load_courses(prof_num=self.prof_num)
            set_choices(self.courses, [(f"{r['course_id']} {r['subject_name']} · {r['grade']}-{r['class_no']} · {r['time_text']}", r['course_id']) for r in rows])
        except db.DBError as exc:
            widgets.error(self, f'교과목 목록 조회 실패: {exc}')
            return
        self.on_course_changed()

    def select_course(self, course_id):
        # 교직원 수업 관리 표에서 선택한 교과목 열기
        index = self.courses.findData(course_id)
        if index >= 0:
            self.courses.setCurrentIndex(index)

    def on_course_changed(self):
        # 교과목 상세와 신청 학생 표시
        headers = ['학번', '이름', '학과', '학년', '반']
        self.summary.setText('표시할 교과목이 없습니다.')
        widgets.fill_table(self.table, headers, [])
        course_id = self.courses.currentData()
        if course_id is None:
            return
        try:
            courses = load_courses(prof_num=self.prof_num, course_id=course_id)
            if not courses:
                return
            r = courses[0]
            scope = '' if self.prof_num is None else ' AND c.prof_num = %s'
            params = (course_id,) if self.prof_num is None else (course_id, self.prof_num)
            students = db.query('''SELECT st.student_id, st.name, d.dept_name, st.grade, st.class_no
                FROM Registration reg JOIN Course c ON c.course_id=reg.course_id
                JOIN Student st ON st.student_id=reg.student_id
                JOIN Department d ON d.dept_id=st.dept_id
                WHERE reg.course_id=%s''' + scope + ' ORDER BY st.student_id', params)
            self.summary.setText(f"{r['building']} · {r['room_id']} {r['room_name']} · 담당 {r['professor']} · 신청 {len(students)}명\n{r['time_text']}")
            widgets.fill_table(self.table, headers, [tuple(s[k] for k in ('student_id', 'name', 'dept_name', 'grade', 'class_no')) for s in students])
        except db.DBError as exc:
            widgets.error(self, f'교과목 상세 조회 실패: {exc}')


class RoomCoursesTab(QWidget):
    def __init__(self, user=None):
        super().__init__()
        self.building, self.room = QComboBox(), QComboBox()
        self.table, self.grid = QTableWidget(), widgets.TimetableWidget()
        layout, filters, body = QVBoxLayout(self), QHBoxLayout(), QHBoxLayout()
        for label, box in [('건물', self.building), ('강의실', self.room)]:
            filters.addWidget(QLabel(label))
            filters.addWidget(box)
        filters.addStretch()
        self.building.setMinimumWidth(140)
        self.room.setMinimumWidth(220)
        body.addWidget(self.table, 3)
        body.addWidget(self.grid, 2)
        layout.addLayout(filters)
        layout.addLayout(body)
        self.building.currentIndexChanged.connect(self.on_building_changed)
        self.room.currentIndexChanged.connect(self.on_room_changed)
        self.grid.course_clicked.connect(lambda course_id: show_course(self, course_id))

    def refresh(self):
        # 건물과 강의실 목록 갱신
        try:
            rows = db.query('SELECT DISTINCT building FROM Classroom ORDER BY building')
            set_choices(self.building, [(r['building'], r['building']) for r in rows])
        except db.DBError as exc:
            widgets.error(self, f'건물 조회 실패: {exc}')
            return
        self.on_building_changed()

    def on_building_changed(self):
        # 선택한 건물의 강의실 표시
        try:
            building = self.building.currentData()
            rows = db.query('SELECT room_id, room_name FROM Classroom WHERE building=%s ORDER BY room_id', (building,)) if building is not None else []
            set_choices(self.room, [('전체', None)] + [(f"{r['room_id']} {r['room_name']}", r['room_id']) for r in rows])
        except db.DBError as exc:
            widgets.error(self, f'강의실 조회 실패: {exc}')
            return
        self.on_room_changed()

    def on_room_changed(self):
        # 교과목 표와 특정 강의실의 시간표 갱신
        try:
            building, room_id = self.building.currentData(), self.room.currentData()
            rows = load_courses(building=building, room_id=room_id) if building is not None else []
            fill_courses(self.table, rows)
            self.grid.set_slots(db.get_slots([r['course_id'] for r in rows]) if room_id is not None and rows else [])
        except db.DBError as exc:
            widgets.error(self, f'강의실 교과목 조회 실패: {exc}')


class ProfTimetableTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.prof_num = user['id']
        self.grid = widgets.TimetableWidget()
        self.grid.course_clicked.connect(lambda course_id: show_course(self, course_id, self.prof_num))
        QVBoxLayout(self).addWidget(self.grid)

    def refresh(self):
        # 담당 교과목 시간표 갱신
        try:
            rows = db.query('SELECT course_id FROM Course WHERE prof_num=%s', (self.prof_num,))
            self.grid.set_slots(db.get_slots([r['course_id'] for r in rows]) if rows else [])
        except db.DBError as exc:
            widgets.error(self, f'강의 시간표 조회 실패: {exc}')


def make_tabs(user):
    # 교수용 탭 네 개 생성
    return [('담당 교과목', MyCoursesTab(user)), ('교과목 상세·명단', CourseDetailTab(user)),
            ('건물·강의실별', RoomCoursesTab(user)), ('내 강의 시간표', ProfTimetableTab(user))]
