# 교직원 탭
from PyQt6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QTableWidget, QVBoxLayout, QWidget)
from app import db
from gui import widgets
from gui.professor_tabs import (CourseDetailTab, RoomCoursesTab, fill_courses,
                                load_courses, set_choices, show_course)
from gui.student_tabs import load_my_courses


CONFLICTS = '''
    FROM class_time a JOIN class_time b ON a.day=b.day AND {pair}
    JOIN Course x ON x.course_id=a.course_id
    JOIN Course y ON y.course_id=b.course_id
    JOIN Period ap ON ap.period_type=a.period_type AND ap.period_no=a.begin_time
    JOIN Period az ON az.period_type=a.period_type AND az.period_no=a.end_time
    JOIN Period bp ON bp.period_type=b.period_type AND bp.period_no=b.begin_time
    JOIN Period bz ON bz.period_type=b.period_type AND bz.period_no=b.end_time
    WHERE ap.start_time < bz.end_time AND bp.start_time < az.end_time
      AND (x.room_id=y.room_id OR x.prof_num=y.prof_num OR
           (x.dept_id=y.dept_id AND x.grade=y.grade AND x.class_no=y.class_no))
'''
STUDENT_CONFLICTS = '''
    SELECT DISTINCT me.student_id, other.course_id AS other_id, a.day
    FROM Registration me
    JOIN Registration other ON other.student_id=me.student_id AND other.course_id<>me.course_id
    JOIN class_time a ON a.course_id=me.course_id
    JOIN class_time b ON b.course_id=other.course_id AND b.day=a.day
    JOIN Period ap ON ap.period_type=a.period_type AND ap.period_no=a.begin_time
    JOIN Period az ON az.period_type=a.period_type AND az.period_no=a.end_time
    JOIN Period bp ON bp.period_type=b.period_type AND bp.period_no=b.begin_time
    JOIN Period bz ON bz.period_type=b.period_type AND bz.period_no=b.end_time
    WHERE me.course_id=%s AND ap.start_time < bz.end_time AND bp.start_time < az.end_time
    ORDER BY me.student_id, other_id
'''
FLAGS = '''x.room_id=y.room_id AS room, x.prof_num=y.prof_num AS professor,
           (x.dept_id=y.dept_id AND x.grade=y.grade AND x.class_no=y.class_no) AS cohort'''


def reasons(row):
    # 충돌한 항목 표시
    return ', '.join(label for key, label in [('room', '강의실'), ('professor', '교수'), ('cohort', '반')] if row[key])


def load_conflicts():
    # 등록된 수업 사이의 충돌 쌍과 요일 조회
    return db.query('SELECT DISTINCT a.course_id AS first_id, b.course_id AS second_id, a.day, ' + FLAGS +
                    CONFLICTS.format(pair='a.course_id < b.course_id') + ' ORDER BY first_id, second_id, a.day')


def load_course_form(course_id):
    # 수정할 수업의 기존 입력값 조회
    row = db.query_one('SELECT subject_id, dept_id, grade, class_no, prof_num, room_id FROM Course WHERE course_id=%s', (course_id,))
    if row is None:
        raise ValueError('이미 삭제된 수업입니다.')
    return {**row, 'new_subject': None, 'times': db.query('''SELECT day, period_type, begin_time AS `begin`, end_time AS `end`
        FROM class_time WHERE course_id=%s ORDER BY FIELD(day,'월','화','수','목','금','토'), period_type, begin_time''', (course_id,))}


def save_course(data, course_id=None):
    # 수업과 시간 저장, 충돌 시 롤백
    times = data['times']
    if not times:
        raise ValueError('수업 시간을 한 개 이상 입력하세요.')
    with db.transaction() as cur:
        subject_id = data['subject_id']
        new_subject = (data.get('new_subject') or '').strip()
        if new_subject:
            cur.execute('SELECT subject_id FROM Subject WHERE subject_name=%s', (new_subject,))
            existing = cur.fetchone()
            if existing:
                subject_id = existing['subject_id']
            else:
                cur.execute('INSERT INTO Subject (subject_name) VALUES (%s)', (new_subject,))
                subject_id = cur.lastrowid
        params = (subject_id, data['dept_id'], data['grade'], data['class_no'], data['prof_num'], data['room_id'])
        if course_id is None:
            cur.execute('INSERT INTO Course (subject_id, dept_id, grade, class_no, prof_num, room_id) VALUES (%s,%s,%s,%s,%s,%s)', params)
            course_id = cur.lastrowid
        else:
            cur.execute('SELECT subject_id FROM Course WHERE course_id=%s FOR UPDATE', (course_id,))
            old = cur.fetchone()
            if not old:
                raise ValueError('이미 삭제된 수업입니다.')
            if old['subject_id'] != subject_id:
                cur.execute('SELECT COUNT(*) AS total FROM Registration WHERE course_id=%s', (course_id,))
                total = cur.fetchone()['total']
                if total:
                    raise ValueError(f'수강생 {total}명이 있어 과목을 바꿀 수 없습니다.\n과목을 바꾸려면 새 수업으로 등록하세요.')
            cur.execute('UPDATE Course SET subject_id=%s, dept_id=%s, grade=%s, class_no=%s, prof_num=%s, room_id=%s WHERE course_id=%s', params + (course_id,))
            cur.execute('DELETE FROM class_time WHERE course_id=%s', (course_id,))
        intervals = []
        for t in times:
            day, period_type, begin, end = (t[k] for k in ('day', 'period_type', 'begin', 'end'))
            if day not in ('월','화','수','목','금','토') or begin > end:
                raise ValueError('요일 또는 시작·종료 교시를 확인하세요.')
            cur.execute('''SELECT a.start_time, b.end_time FROM Period a JOIN Period b ON b.period_type=a.period_type
                WHERE a.period_type=%s AND a.period_no=%s AND b.period_no=%s''', (period_type, begin, end))
            period = cur.fetchone()
            if not period:
                raise ValueError('교시표에 없는 시간입니다.')
            start, stop = period['start_time'], period['end_time']
            if any(d == day and start < e and s < stop for d, s, e in intervals):
                raise ValueError('입력한 수업 시간끼리 겹칩니다.')
            intervals.append((day, start, stop))
            cur.execute('INSERT INTO class_time (course_id, day, period_type, begin_time, end_time) VALUES (%s,%s,%s,%s,%s)', (course_id, day, period_type, begin, end))
        cur.execute('SELECT DISTINCT b.course_id, b.day, ' + FLAGS + CONFLICTS.format(pair='a.course_id <> b.course_id') + ' AND a.course_id=%s', (course_id,))
        collisions = cur.fetchall()
        if collisions:
            raise ValueError('다음 수업과 시간이 겹칩니다:\n' + '\n'.join(f"{r['course_id']}번 · {r['day']} · {reasons(r)}" for r in collisions))
        cur.execute(STUDENT_CONFLICTS, (course_id,))
        clashes = cur.fetchall()
        if clashes:
            raise ValueError('이 수업을 신청한 학생의 다른 수업과 시간이 겹칩니다:\n' + '\n'.join(f"학번 {r['student_id']} · {r['other_id']}번 수업 · {r['day']}" for r in clashes))
    return course_id


def delete_course(course_id):
    # 수강생이 없는 수업 삭제
    with db.transaction() as cur:
        cur.execute('SELECT course_id FROM Course WHERE course_id=%s FOR UPDATE', (course_id,))
        if cur.fetchone() is None:
            raise ValueError('이미 삭제된 수업입니다.')
        cur.execute('SELECT COUNT(*) AS total FROM Registration WHERE course_id=%s', (course_id,))
        total = cur.fetchone()['total']
        if total:
            raise ValueError(f'수강생 {total}명이 있어 삭제할 수 없습니다.')
        cur.execute('DELETE FROM Course WHERE course_id=%s', (course_id,))


class GroupTimetableTab(QWidget):
    def __init__(self):
        super().__init__()
        self.groups = []
        self.dept, self.grade, self.section = (QComboBox() for _ in range(3))
        self.grid = widgets.TimetableWidget()
        self.grid.course_clicked.connect(lambda course_id: show_course(self, course_id))
        layout, filters = QVBoxLayout(self), QHBoxLayout()
        for label, box in [('학과', self.dept), ('학년', self.grade), ('반', self.section)]:
            filters.addWidget(QLabel(label))
            filters.addWidget(box)
        filters.addStretch()
        self.dept.setMinimumWidth(160)
        self.grade.setMinimumWidth(90)
        self.section.setMinimumWidth(80)
        layout.addLayout(filters)
        layout.addWidget(self.grid)
        self.dept.currentIndexChanged.connect(self.on_dept)
        self.grade.currentIndexChanged.connect(self.on_grade)
        self.section.currentIndexChanged.connect(self.on_section)

    def refresh(self):
        # 학과·학년·반 목록과 시간표 갱신
        try:
            self.groups = db.query('''SELECT g.dept_id, d.dept_name, g.grade, g.class_no FROM ClassGroup g
                JOIN Department d ON d.dept_id=g.dept_id ORDER BY d.dept_name, g.grade, g.class_no''')
            options = dict((r['dept_id'], r['dept_name']) for r in self.groups)
            set_choices(self.dept, [(name, key) for key, name in options.items()])
            self.on_dept()
        except db.DBError as exc:
            widgets.error(self, f'반 목록 조회 실패: {exc}')

    def on_dept(self):
        # 선택 학과의 학년 표시
        grades = sorted({r['grade'] for r in self.groups if r['dept_id'] == self.dept.currentData()})
        set_choices(self.grade, [(f'{g}학년', g) for g in grades])
        self.on_grade()

    def on_grade(self):
        # 선택 학과와 학년의 반 표시
        sections = [r['class_no'] for r in self.groups if (r['dept_id'], r['grade']) == (self.dept.currentData(), self.grade.currentData())]
        set_choices(self.section, [(f'{g}반', g) for g in sections])
        self.on_section()

    def on_section(self):
        # 선택한 반의 시간표 표시
        params = tuple(box.currentData() for box in (self.dept, self.grade, self.section))
        try:
            rows = db.query('SELECT course_id FROM Course WHERE dept_id=%s AND grade=%s AND class_no=%s', params) if None not in params else []
            self.grid.set_slots(db.get_slots([r['course_id'] for r in rows]) if rows else [])
        except db.DBError as exc:
            widgets.error(self, f'반별 시간표 조회 실패: {exc}')


class PersonLookupTab(QWidget):
    def __init__(self):
        super().__init__()
        self.role, self.people = QComboBox(), QComboBox()
        self.role.addItems(['교수', '학생'])
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText('이름 또는 번호')
        search = QPushButton('검색')
        self.table, self.grid = QTableWidget(), widgets.TimetableWidget()
        self.grid.course_clicked.connect(lambda course_id: show_course(self, course_id))
        layout, filters = QVBoxLayout(self), QHBoxLayout()
        for w in (self.role, self.keyword, search, self.people):
            filters.addWidget(w)
        layout.addLayout(filters)
        layout.addWidget(self.table)
        layout.addWidget(self.grid)
        self.role.currentIndexChanged.connect(self.refresh)
        self.keyword.returnPressed.connect(self.refresh)
        search.clicked.connect(self.refresh)
        self.people.currentIndexChanged.connect(self.on_person)

    def refresh(self):
        # 이름 또는 번호로 교수·학생 검색
        professor = self.role.currentIndex() == 0
        sql = ('SELECT prof_num AS person_id, name FROM Professor WHERE name LIKE %s OR CAST(prof_num AS CHAR) LIKE %s ORDER BY name' if professor else
               'SELECT student_id AS person_id, name FROM Student WHERE name LIKE %s OR student_id LIKE %s ORDER BY name')
        term = '%' + self.keyword.text().strip() + '%'
        try:
            rows = db.query(sql, (term, term))
            set_choices(self.people, [(f"{r['name']} ({r['person_id']})", r['person_id']) for r in rows])
            self.on_person()
        except db.DBError as exc:
            widgets.error(self, f'교수·학생 검색 실패: {exc}')

    def on_person(self):
        # 교수의 담당 교과목 또는 학생의 신청 내역 표시
        person = self.people.currentData()
        professor = self.role.currentIndex() == 0
        self.grid.setVisible(not professor)
        try:
            if professor:
                fill_courses(self.table, load_courses(prof_num=person) if person is not None else [])
            else:
                rows = load_my_courses(person) if person is not None else []
                widgets.fill_table(self.table, ['번호','과목','교수','건물','강의실','시간'], [
                    (r['course_id'], r['subject_name'], r['prof_name'], r['building'], f"{r['room_id']} {r['room_name']}", r['time_text']) for r in rows])
                self.grid.set_slots(db.get_slots([r['course_id'] for r in rows]) if rows else [])
        except db.DBError as exc:
            widgets.error(self, f'교과목 조회 실패: {exc}')


class ConflictTab(QWidget):
    def __init__(self):
        super().__init__()
        self.table, self.status = QTableWidget(), QLabel()
        button = QPushButton('검사 실행')
        button.clicked.connect(self.on_check)
        layout = QVBoxLayout(self)
        for w in (button, self.status, self.table):
            layout.addWidget(w)
        self.refresh()

    def refresh(self):
        # 이전 검사 결과 초기화
        self.status.setText('검사 실행을 누르세요.')
        widgets.fill_table(self.table, ['수업 1', '수업 2', '요일', '충돌 항목'], [])

    def on_check(self):
        # 등록된 수업의 충돌 결과 표시
        self.refresh()
        try:
            rows = load_conflicts()
            widgets.fill_table(self.table, ['수업 1', '수업 2', '요일', '충돌 항목'], [(r['first_id'], r['second_id'], r['day'], reasons(r)) for r in rows])
            self.status.setText(f'충돌 결과 {len(rows)}건' if rows else '충돌이 없습니다.')
        except db.DBError as exc:
            self.status.setText('검사를 완료하지 못했습니다.')
            widgets.error(self, f'충돌 검사 실패: {exc}')


def open_course_dialog(parent, initial):
    # CourseDialog 연결: 실제 생성자와 반환 메서드 확인 필요
    from gui.course_dialog import CourseDialog
    dialog = CourseDialog(parent=parent, initial=initial)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.get_data()


class CourseAdminTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self.table = QTableWidget()
        self.detail = CourseDetailTab(user, all_courses=True)
        self.rows = []
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText('과목명, 교수, 학과, 강의실 또는 수업 번호')
        self.keyword.returnPressed.connect(self.show_rows)
        search_button = QPushButton('검색')
        search_button.clicked.connect(self.show_rows)
        self.count = QLabel()
        search = QHBoxLayout()
        search.addWidget(self.keyword, 1)
        search.addWidget(search_button)
        search.addWidget(self.count)
        layout, buttons = QVBoxLayout(self), QHBoxLayout()
        layout.addLayout(search)
        for label, handler in [('등록', self.on_add), ('수정', self.on_edit), ('삭제', self.on_delete)]:
            button = QPushButton(label)
            button.clicked.connect(handler)
            buttons.addWidget(button)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        layout.addWidget(self.detail)
        self.table.itemSelectionChanged.connect(self.on_selection)

    def refresh(self):
        # 수업 관리 표와 상세·명단 갱신
        try:
            self.rows = load_courses()
            self.show_rows()
            self.detail.refresh()
        except db.DBError as exc:
            widgets.error(self, f'수업 목록 조회 실패: {exc}')

    def show_rows(self):
        word = self.keyword.text().strip().lower()
        keys = ('course_id', 'subject_name', 'professor', 'dept_name', 'building', 'room_id', 'room_name', 'time_text')
        rows = [r for r in self.rows if not word or any(word in str(r[k]).lower() for k in keys)]
        fill_courses(self.table, rows)
        self.count.setText(f'{len(rows)}개 수업')

    def on_selection(self):
        # 표에서 선택한 수업의 상세·명단 열기
        key = widgets.selected_id(self.table)
        if key is not None:
            self.detail.select_course(key)

    def on_add(self):
        # 새 수업 입력창 열기
        self.edit_course()

    def on_edit(self):
        # 선택한 수업의 수정창 열기
        key = widgets.selected_id(self.table)
        if key is None:
            widgets.info(self, '수정할 수업을 먼저 선택하세요.')
            return
        self.edit_course(key)

    def edit_course(self, key=None):
        # 입력창 결과를 검증하고 저장
        try:
            initial = load_course_form(key) if key is not None else None
            data = open_course_dialog(self, initial)
            if data is None:
                return
            saved_id = save_course(data, key)
        except (ImportError, TypeError, AttributeError) as exc:
            widgets.error(self, f'공통 수업 입력창 연결을 확인하세요: {exc}')
            return
        except (ValueError, db.DBError) as exc:
            widgets.error(self, f'수업 저장 실패: {exc}')
            return
        self.refresh()
        self.detail.select_course(saved_id)
        widgets.info(self, '수업을 저장했습니다.')

    def on_delete(self):
        # 확인 후 선택한 수업 삭제
        key = widgets.selected_id(self.table)
        if key is None:
            widgets.info(self, '삭제할 수업을 먼저 선택하세요.')
            return
        if not widgets.ask(self, f'{key}번 수업을 삭제할까요?'):
            return
        try:
            delete_course(key)
        except (ValueError, db.DBError) as exc:
            widgets.error(self, f'수업 삭제 실패: {exc}')
            return
        self.refresh()
        widgets.info(self, '수업을 삭제했습니다.')


def make_tabs(user):
    # 교직원용 탭 다섯 개 생성
    return [('반별 시간표', GroupTimetableTab()), ('건물·강의실', RoomCoursesTab(user)),
            ('교수·학생별', PersonLookupTab()), ('충돌 검사', ConflictTab()), ('수업 관리', CourseAdminTab(user))]
