from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout)
from app import db
from gui import widgets

days = ["월", "화", "수", "목", "금", "토"]
period_type = ["주간", "야간"]

# 콤보박스에 넣을 목록 읽기
def read_subject():
	rows = db.query("SELECT subject_id, subject_name FROM Subject ORDER BY subject_name")
	return [(row["subject_name"], row["subject_id"]) for row in rows]

def read_class_group():
	"""ClassGroup의 학과·학년·반 조합을 리턴함."""
	return db.query(
		"SELECT g.dept_id, d.dept_name, g.grade, g.class_no "
		"FROM ClassGroup g JOIN Department d ON d.dept_id = g.dept_id "
		"ORDER BY g.dept_id, g.grade, g.class_no"
	)

def read_prof():
	rows = db.query("SELECT prof_num, name FROM Professor ORDER BY name")
	return [(f"{row['name']} ({row['prof_num']})", row["prof_num"]) for row in rows]


def read_classroom():
	rows = db.query("SELECT room_id, building, room_name FROM Classroom ORDER BY room_id")
	return [(f"{row['room_id']} {row['room_name']} ({row['building']})", row["room_id"]) for row in rows]

def set_item(box, items):
	"""콤보박스 내용을 통째로 바꿈."""
	box.clear()
	for label, value in items:
		box.addItem(label, value)

def select_value(box, value):
	index = box.findData(value)
	if index >= 0:
		box.setCurrentIndex(index)

class CourseDialog(QDialog):
	"""수업 정보를 입력받는 창."""
	# initial이 None이면 새 수업 등록, 딕셔너리가 주어지면 그 값으로 채워진 수정 창이 됨.
	# 목록(과목·교수·강의실 등)은 이 창이 직접 db에서 읽음. 읽기에 실패하면 db.DBError가 남.
	def __init__(self, parent=None, initial=None):
		super().__init__(parent)
		self.data = None
		self.class_times = []	#추가한 수업 시간 목록
		self.setWindowTitle("수업 수정" if initial else "수업 등록")
		self.resize(580, 560)
		self.build_form()
		if initial:
			self.fill_form(initial)

	# 화면 만들기
	def build_form(self):
		layout = QVBoxLayout(self)
		form = QFormLayout()

		self.subject_combo = widgets.combo(read_subject())
		self.new_subject_input = QLineEdit()
		self.new_subject_input.setPlaceholderText("목록에 없으면 새 과목명을 입력")
		subject_row = QHBoxLayout()
		subject_row.addWidget(self.subject_combo, 1)
		subject_row.addWidget(self.new_subject_input, 1)
		form.addRow("과목", subject_row)

		self.groups = read_class_group()
		dept_items = []
		for g in self.groups:
			item = (g["dept_name"], g["dept_id"])
			if item not in dept_items:
				dept_items.append(item)
		self.dept_combo = widgets.combo(dept_items)
		self.grade_combo = QComboBox()
		self.class_combo = QComboBox()
		self.dept_combo.currentIndexChanged.connect(self.on_dept_changed)
		self.grade_combo.currentIndexChanged.connect(self.on_grade_changed)
		self.on_dept_changed()
		target_row = QHBoxLayout()
		for box in (self.dept_combo, self.grade_combo, self.class_combo):
			target_row.addWidget(box)
		form.addRow("대상", target_row)

		self.prof_combo = widgets.combo(read_prof())
		self.room_combo = widgets.combo(read_classroom())
		form.addRow("교수", self.prof_combo)
		form.addRow("강의실", self.room_combo)
		layout.addLayout(form)
		layout.addWidget(self.build_time_box())

		button = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
		button.button(QDialogButtonBox.StandardButton.Ok).setText("확인")
		button.button(QDialogButtonBox.StandardButton.Cancel).setText("취소")
		button.accepted.connect(self.on_confirm)
		button.rejected.connect(self.reject)
		layout.addWidget(button)

	def build_time_box(self):
		"""수업 시간 입력 영역: 요일·구분·시작·종료 교시를 고르고 [시간 추가]로 목록에 쌓음."""
		box = QGroupBox("수업 시간")
		layout = QVBoxLayout(box)

		placement = QHBoxLayout()
		self.day_combo = widgets.combo([(d, d) for d in days])
		self.type_combo = widgets.combo([(t, t) for t in period_type])
		self.begin_combo = QComboBox()
		self.end_combo = QComboBox()
		self.add_time_button = QPushButton("시간 추가")
		for label, widget in (("요일", self.day_combo), ("구분", self.type_combo),
							  ("시작", self.begin_combo), ("종료", self.end_combo)):
			placement.addWidget(QLabel(label))
			placement.addWidget(widget)
		placement.addWidget(self.add_time_button)
		layout.addLayout(placement)

		self.time_list = QListWidget()
		self.remove_time_button = QPushButton("선택한 시간 삭제")
		layout.addWidget(self.time_list)
		layout.addWidget(self.remove_time_button)

		self.type_combo.currentIndexChanged.connect(self.on_type_changed)
		self.add_time_button.clicked.connect(self.on_add_time)
		self.remove_time_button.clicked.connect(self.on_remove_time)
		self.on_type_changed()	#처음 선택된 구분에 맞춰 교시 목록을 채움
		return box

	def fill_form(self, initial):
		select_value(self.subject_combo, initial.get("subject_id"))
		if initial.get("new_subject"):
			self.new_subject_input.setText(initial["new_subject"])
		select_value(self.dept_combo, initial.get("dept_id"))
		select_value(self.grade_combo, initial.get("grade"))
		select_value(self.class_combo, initial.get("class_no"))
		select_value(self.prof_combo, initial.get("prof_num"))
		select_value(self.room_combo, initial.get("room_id"))
		self.class_times = [dict(time) for time in initial.get("times", [])]
		self.refresh_time_list()

	def on_dept_changed(self):
		dept_id = self.dept_combo.currentData()
		grades = sorted({g["grade"] for g in self.groups if g["dept_id"] == dept_id})
		set_item(self.grade_combo, [(f"{n}학년", n) for n in grades])
		self.on_grade_changed()

	def on_grade_changed(self):
		dept_id = self.dept_combo.currentData()
		grade = self.grade_combo.currentData()
		classes = sorted({g["class_no"] for g in self.groups if g["dept_id"] == dept_id and g["grade"] == grade})
		set_item(self.class_combo, [(f"{n}반", n) for n in classes])

	def on_type_changed(self):
		count = widgets.default_period_count[self.type_combo.currentData()]
		items = [(f"{no}교시", no) for no in range(1, count + 1)]
		set_item(self.begin_combo, items)
		set_item(self.end_combo, items)

	# 수업 시간 목록
	def on_add_time(self):
		"""고른 시간을 검사해서 목록에 추가함."""
		new_time = {
			"day": self.day_combo.currentData(),
			"period_type": self.type_combo.currentData(),
			"begin": self.begin_combo.currentData(),
			"end": self.end_combo.currentData(),
		}
		if None in new_time.values():
			widgets.error(self, "요일, 구분, 시작·종료 교시를 모두 고르세요.")
			return
		if new_time["begin"] > new_time["end"]:
			widgets.error(self, "시작 교시는 종료 교시보다 늦을 수 없습니다.")
			return
		self.class_times.append(new_time)
		self.refresh_time_list()

	def on_remove_time(self):
		row = self.time_list.currentRow()
		if row < 0:
			widgets.error(self, "삭제할 시간을 먼저 선택하세요.")
			return
		del self.class_times[row]
		self.refresh_time_list()

	def refresh_time_list(self):
		self.time_list.clear()
		for time in self.class_times:
			self.time_list.addItem(self.describe_time(time))

	def describe_time(self, time):
		"""시간 하나를 '목 주간 2~4교시' 같은 글자로 만듦."""
		if time["begin"] == time["end"]:
			periods_text = f"{time['begin']}교시"
		else:
			periods_text = f"{time['begin']}~{time['end']}교시"
		return f"{time['day']} {time['period_type']} {periods_text}"

	# 확인 버튼
	def check(self):
		"""입력이 비어있지 않은지 확인함. 문제가 있으면 안내 글, 없으면 None."""
		new_subject = self.new_subject_input.text().strip()
		if not new_subject and self.subject_combo.currentData() is None:
			return "과목을 고르거나 새 과목명을 입력하세요."
		for box in (self.dept_combo, self.grade_combo, self.class_combo):
			if box.currentData() is None:
				return "대상 학과·학년·반을 모두 고르세요."
		if self.prof_combo.currentData() is None:
			return "교수를 고르세요."
		if self.room_combo.currentData() is None:
			return "강의실을 고르세요."
		if not self.class_times:
			return "수업 시간을 한 개 이상 추가하세요."
		return None

	def on_confirm(self):
		problem = self.check()
		if problem:
			widgets.error(self, problem)
			return

		new_subject = self.new_subject_input.text().strip()
		self.data = {
			"subject_id": None if new_subject else self.subject_combo.currentData(),
			"new_subject": new_subject or None,
			"dept_id": self.dept_combo.currentData(),
			"grade": self.grade_combo.currentData(),
			"class_no": self.class_combo.currentData(),
			"prof_num": self.prof_combo.currentData(),
			"room_id": self.room_combo.currentData(),
			"times": self.class_times,
		}
		self.accept()

	def get_data(self):
		"""확인을 누른 뒤의 입력값 딕셔너리. 확인하지 않았으면 None임."""
		return self.data