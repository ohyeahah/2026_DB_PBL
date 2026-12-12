
from PyQt6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QTableWidget, QVBoxLayout, QWidget)

from app import auth, db
from gui import widgets

INITIAL_PASSWORD = "1234"   # 새로 만든 교수·학생 계정의 첫 비밀번호

TABLES = [
    {
        "title": "학과",
        "table": "Department",
        "key": ["dept_id"],
        "select": "SELECT dept_id, dept_name FROM Department ORDER BY dept_id",
        "show": [("학과번호", "dept_id"), ("학과명", "dept_name")],
        "fields": [("dept_id", "학과번호", "int"), ("dept_name", "학과명", "text")],
        "note": "반이나 교수가 소속된 학과는 삭제할 수 없습니다.",
    },
    {
        "title": "반",
        "table": "ClassGroup",
        "key": ["dept_id", "grade", "class_no"],
        "select": """SELECT g.dept_id, d.dept_name, g.grade, g.class_no
                     FROM ClassGroup g JOIN Department d ON d.dept_id = g.dept_id
                     ORDER BY g.dept_id, g.grade, g.class_no""",
        "show": [("학과", "dept_name"), ("학년", "grade"), ("반", "class_no")],
        "fields": [("dept_id", "학과", "dept"), ("grade", "학년", "int"), ("class_no", "반", "int")],
        "no_update": True,   # 세 컬럼이 모두 기본키라 수정 대신 추가·삭제만
        "note": "반은 기본키 세 개로만 이루어져 있어 추가·삭제만 합니다. 학생·수업이 있는 반은 삭제할 수 없습니다.",
    },
    {
        "title": "강의실",
        "table": "Classroom",
        "key": ["room_id"],
        "select": "SELECT room_id, building, room_name FROM Classroom ORDER BY room_id",
        "show": [("호실", "room_id"), ("건물", "building"), ("호실명", "room_name")],
        "fields": [("room_id", "호실", "text"), ("building", "건물", "text"), ("room_name", "호실명", "text")],
        "note": "수업이 배정된 강의실은 삭제할 수 없습니다.",
    },
    {
        "title": "과목",
        "table": "Subject",
        "key": ["subject_id"],
        "auto_key": True,    # 과목번호는 AUTO_INCREMENT
        "select": "SELECT subject_id, subject_name FROM Subject ORDER BY subject_name",
        "show": [("과목번호", "subject_id"), ("과목명", "subject_name")],
        "fields": [("subject_name", "과목명", "text")],
        "note": "과목번호는 자동으로 붙습니다. 개설된 수업이 있는 과목은 삭제할 수 없습니다.",
    },
    {
        "title": "교수",
        "table": "Professor",
        "key": ["prof_num"],
        "account": "professor",
        "select": """SELECT p.prof_num, p.name, p.dept_id, COALESCE(d.dept_name, '-') AS dept_name, p.login_id
                     FROM Professor p LEFT JOIN Department d ON d.dept_id = p.dept_id
                     ORDER BY p.prof_num""",
        "show": [("교수번호", "prof_num"), ("이름", "name"), ("학과", "dept_name"), ("아이디", "login_id")],
        "fields": [("prof_num", "교수번호", "int"), ("name", "이름", "text"), ("dept_id", "학과", "dept_null")],
        "note": f"추가하면 로그인 계정(p+교수번호, 비밀번호 {INITIAL_PASSWORD})도 함께 만들어집니다. 담당 수업이 있는 교수는 삭제할 수 없습니다.",
    },
    {
        "title": "학생",
        "table": "Student",
        "key": ["student_id"],
        "account": "student",
        "select": """SELECT s.student_id, s.name, s.dept_id, d.dept_name, s.grade, s.class_no, s.login_id
                     FROM Student s JOIN Department d ON d.dept_id = s.dept_id
                     ORDER BY s.student_id""",
        "show": [("학번", "student_id"), ("이름", "name"), ("학과", "dept_name"),
                 ("학년", "grade"), ("반", "class_no"), ("아이디", "login_id")],
        "fields": [("student_id", "학번", "text"), ("name", "이름", "text"), ("group", "반", "group")],
        "note": f"추가하면 로그인 계정(학번, 비밀번호 {INITIAL_PASSWORD})도 함께 만들어집니다. 삭제하면 수강 기록도 함께 삭제됩니다.",
    },
]



def load_rows(spec):
    """선택한 테이블의 전체 행을 읽는다."""
    return db.query(spec["select"])


def load_dept_items(allow_none=False):
    """학과 콤보박스 항목."""
    rows = db.query("SELECT dept_id, dept_name FROM Department ORDER BY dept_id")
    items = [(row["dept_name"], row["dept_id"]) for row in rows]
    return ([("(없음)", None)] if allow_none else []) + items


def load_group_items():
    """반 콤보박스 항목. 값은 (dept_id, grade, class_no) 튜플이라 실제로 있는 반만 고를 수 있다."""
    rows = db.query("""SELECT g.dept_id, d.dept_name, g.grade, g.class_no
                       FROM ClassGroup g JOIN Department d ON d.dept_id = g.dept_id
                       ORDER BY g.dept_id, g.grade, g.class_no""")
    return [(f"{r['dept_name']} {r['grade']}학년 {r['class_no']}반", (r["dept_id"], r["grade"], r["class_no"]))
            for r in rows]


def to_columns(values):
    """입력값 딕셔너리를 실제 컬럼 딕셔너리로 바꾼다. ('group' → dept_id, grade, class_no)"""
    cols = dict(values)
    if "group" in cols:
        cols["dept_id"], cols["grade"], cols["class_no"] = cols.pop("group")
    return cols


def login_id_for(spec, cols):
    """교수는 'p+교수번호', 학생은 학번을 아이디로 쓴다."""
    if spec["account"] == "professor":
        return f"p{cols['prof_num']}"
    return cols["student_id"]


def insert_row(spec, values):
    """한 행을 추가한다. 교수·학생은 계정도 같이 만든다."""
    cols = to_columns(values)
    with db.transaction() as cur:
        if spec.get("account"):
            cols["login_id"] = login_id_for(spec, cols)
            cur.execute("INSERT INTO Account (login_id, password_hash, role) VALUES (%s, %s, %s)",
                        (cols["login_id"], auth.hash_password(INITIAL_PASSWORD), spec["account"]))
        names = list(cols)
        cur.execute(f"INSERT INTO {spec['table']} ({', '.join(names)}) "
                    f"VALUES ({db.placeholders(names)})", tuple(cols[n] for n in names))


def update_row(spec, key_values, values):
    """기본키가 key_values인 행의 나머지 컬럼을 바꾼다. (기본키는 바꾸지 않는다)"""
    cols = {k: v for k, v in to_columns(values).items() if k not in spec["key"]}
    sets = ", ".join(f"{name} = %s" for name in cols)
    where = " AND ".join(f"{name} = %s" for name in spec["key"])
    return db.execute(f"UPDATE {spec['table']} SET {sets} WHERE {where}",
                      tuple(cols.values()) + tuple(key_values))


def delete_row(spec, key_values, login_id=None):
    """기본키가 key_values인 행을 지운다. 교수·학생은 계정도 같이 지운다."""
    where = " AND ".join(f"{name} = %s" for name in spec["key"])
    with db.transaction() as cur:
        cur.execute(f"DELETE FROM {spec['table']} WHERE {where}", tuple(key_values))
        if login_id:
            cur.execute("DELETE FROM Account WHERE login_id = %s", (login_id,))


def count_registrations(student_id):
    """학생의 수강 기록 수 (삭제 전 안내용)."""
    row = db.query_one("SELECT COUNT(*) AS cnt FROM Registration WHERE student_id = %s", (student_id,))
    return row["cnt"]


def explain_error(err, action):
    """MySQL 에러 번호를 사람이 읽을 수 있는 문장으로 바꾼다."""
    code = err.args[0] if err.args else None
    if code == 1062:
        return "이미 같은 번호(또는 이름)가 있습니다."
    if code == 1451:
        return f"다른 정보가 이 항목을 쓰고 있어서 {action}할 수 없습니다.\n(예: 수업이 배정된 강의실, 담당 수업이 있는 교수)"
    if code == 1452:
        return "선택한 학과나 반이 존재하지 않습니다."
    if code in (3819, 4025):    # CHECK 제약 위반 (MySQL 3819 / MariaDB 4025)
        return "입력 범위를 확인하세요. (학년 1~4, 반 1 이상)"
    return f"{action}에 실패했습니다: {err}"


# ── 화면 ──

class DataAdminTab(QWidget):
    """테이블을 골라 자료를 추가·수정·삭제하는 탭."""

    def __init__(self):
        super().__init__()
        self.spec = TABLES[0]
        self.rows = []
        self.inputs = {}       

        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("관리할 정보"))
        self.table_combo = widgets.combo([(spec["title"], i) for i, spec in enumerate(TABLES)])
        self.table_combo.currentIndexChanged.connect(self.on_table_changed)
        top.addWidget(self.table_combo)
        self.note_label = QLabel()
        self.note_label.setWordWrap(True)
        self.note_label.setStyleSheet("color: gray;")
        top.addWidget(self.note_label, 1)
        layout.addLayout(top)

        self.table = QTableWidget()
        self.table.itemSelectionChanged.connect(self.on_row_selected)
        layout.addWidget(self.table, 1)

        self.form_box = QWidget()
        self.form = QFormLayout(self.form_box)
        layout.addWidget(self.form_box)

        buttons = QHBoxLayout()
        self.mode_label = QLabel()
        buttons.addWidget(self.mode_label)
        buttons.addStretch()
        self.new_btn = QPushButton("새로 입력")
        self.add_btn = QPushButton("추가")
        self.update_btn = QPushButton("수정")
        self.delete_btn = QPushButton("삭제")
        for btn, handler in ((self.new_btn, self.on_new), (self.add_btn, self.on_add),
                             (self.update_btn, self.on_update), (self.delete_btn, self.on_delete)):
            btn.clicked.connect(handler)
            buttons.addWidget(btn)
        layout.addLayout(buttons)

    def refresh(self):
        """선택한 테이블의 표와 입력 칸을 다시 만든다."""
        self.spec = TABLES[self.table_combo.currentData()]
        self.note_label.setText(self.spec["note"])
        self.rows = load_rows(self.spec)
        headers = [h for h, _ in self.spec["show"]]
        values = [[row[col] for _, col in self.spec["show"]] for row in self.rows]
        keys = [tuple(row[k] for k in self.spec["key"]) for row in self.rows]
        widgets.fill_table(self.table, headers, values, keys)
        self.build_form()
        self.set_mode(None)

    def build_form(self):
        """테이블에 맞는 입력 칸을 새로 만든다."""
        while self.form.rowCount():
            self.form.removeRow(0)
        self.inputs = {}
        for col, label, kind in self.spec["fields"]:
            if kind == "dept":
                box = widgets.combo(load_dept_items())
            elif kind == "dept_null":
                box = widgets.combo(load_dept_items(allow_none=True))
            elif kind == "group":
                box = widgets.combo(load_group_items())
            else:
                box = QLineEdit()
                box.setPlaceholderText("숫자" if kind == "int" else "")
            self.inputs[col] = box
            self.form.addRow(label, box)

    def set_mode(self, key_values):
        """key_values가 None이면 '새로 입력' 상태, 있으면 그 행을 수정하는 상태."""
        self.selected_key = key_values
        editing = key_values is not None
        for col in self.spec["key"]:
            if col in self.inputs:
                self.inputs[col].setEnabled(not editing)   # 기본키는 수정하지 않는다
        self.add_btn.setEnabled(not editing)
        self.update_btn.setEnabled(editing and not self.spec.get("no_update"))
        self.delete_btn.setEnabled(editing)
        self.mode_label.setText("선택한 행 수정 중" if editing else "새 자료 입력")
        if not editing:
            self.table.clearSelection()
            for col, _, kind in self.spec["fields"]:
                box = self.inputs[col]
                if isinstance(box, QLineEdit):
                    box.clear()
                else:
                    box.setCurrentIndex(0)

    def read_form(self):
        """입력 칸의 값을 읽는다. 문제가 있으면 (None, 안내 문구)."""
        values = {}
        for col, label, kind in self.spec["fields"]:
            box = self.inputs[col]
            if isinstance(box, QComboBox):
                values[col] = box.currentData()
                if values[col] is None and kind != "dept_null":
                    return None, f"{label}을(를) 고르세요."
                continue
            text = box.text().strip()
            if not text:
                return None, f"{label}을(를) 입력하세요."
            if kind == "int":
                if not text.isdigit():
                    return None, f"{label}은(는) 숫자로 입력하세요."
                text = int(text)
            values[col] = text
        return values, None

    def find_row(self, key_values):
        """기본키로 self.rows에서 행을 찾는다."""
        for row in self.rows:
            if tuple(row[k] for k in self.spec["key"]) == tuple(key_values):
                return row
        return None

    def on_table_changed(self):
        try:
            self.refresh()
        except db.DBError as err:
            widgets.error(self, f"목록을 읽지 못했습니다: {err}")

    def on_row_selected(self):
        """표에서 행을 고르면 입력 칸에 그 값을 채운다."""
        key_values = widgets.selected_id(self.table)
        if key_values is None:
            return
        row = self.find_row(key_values)
        if row is None:
            return
        for col, _, kind in self.spec["fields"]:
            box = self.inputs[col]
            if kind == "group":
                value = (row["dept_id"], row["grade"], row["class_no"])
            else:
                value = row[col]
            if isinstance(box, QComboBox):
                index = box.findData(value)
                box.setCurrentIndex(max(index, 0))
            else:
                box.setText("" if value is None else str(value))
        self.set_mode(key_values)

    def on_new(self):
        self.set_mode(None)

    def on_add(self):
        values, problem = self.read_form()
        if problem:
            widgets.error(self, problem)
            return
        try:
            insert_row(self.spec, values)
        except db.DBError as err:
            widgets.error(self, explain_error(err, "추가"))
            return
        widgets.info(self, f"{self.spec['title']} 정보를 추가했습니다.")
        self.refresh()

    def on_update(self):
        if self.selected_key is None:
            widgets.error(self, "수정할 행을 먼저 고르세요.")
            return
        values, problem = self.read_form()
        if problem:
            widgets.error(self, problem)
            return
        try:
            update_row(self.spec, self.selected_key, values)
        except db.DBError as err:
            widgets.error(self, explain_error(err, "수정"))
            return
        widgets.info(self, f"{self.spec['title']} 정보를 수정했습니다.")
        self.refresh()

    def on_delete(self):
        if self.selected_key is None:
            widgets.error(self, "삭제할 행을 먼저 고르세요.")
            return
        row = self.find_row(self.selected_key)
        message = f"선택한 {self.spec['title']} 정보를 삭제할까요?"
        if self.spec["table"] == "Student":
            count = count_registrations(row["student_id"])
            if count:
                message += f"\n수강 기록 {count}건도 함께 삭제됩니다."
        if not widgets.ask(self, message):
            return
        login_id = row.get("login_id") if self.spec.get("account") else None
        try:
            delete_row(self.spec, self.selected_key, login_id)
        except db.DBError as err:
            widgets.error(self, explain_error(err, "삭제"))
            return
        widgets.info(self, f"{self.spec['title']} 정보를 삭제했습니다.")
        self.refresh()


def make_tabs(user):
    """교직원 메인 창에 붙일 탭 목록."""
    return [("기본 정보 관리", DataAdminTab())]
