from datetime import timedelta
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QHeaderView, QMessageBox, QTableWidget, QTableWidgetItem)
from app import db

weekday = ["월", "화", "수", "목", "금"]
saturday = "토"
default_period_count = {"주간": 10, "야간": 5}	#구분별 교시 개수임

# 수업 칸 색깔 목록. course_id로 하나를 고름.
cell_color = [
	"#dbeafe", "#fde68a", "#d1fae5", "#fbcfe8", "#e9d5ff",
	"#fed7aa", "#bae6fd", "#fecaca", "#ddd6fe", "#bbf7d0",
]
text_color = "#1f2937"	#칸 안의 글자색

# 교시표(Period) 읽기
def format_time(value):
	"""TIME값을 'HH:MM'글자로 바꿈."""
	if isinstance(value, timedelta):
		minute = int(value.total_seconds()) // 60
		return f"{minute // 60:02d}:{minute % 60:02d}"
	return str(value)[:5]

def load_periods():
	"""교시표를 {구분: {교시: (시작, 끝)}}형태로 리턴함."""
	rows = db.query("SELECT period_type, period_no, start_time, end_time FROM Period")
	period = {}
	for row in rows:
		sep_no = period.setdefault(row["period_type"], {})
		sep_no[row["period_no"]] = (format_time(row["start_time"]), format_time(row["end_time"]))
	return period

def row_label(period_type, period_no, periods):
	name = f"{period_no}교시" if period_type == "주간" else f"야{period_no}"
	return f"{name} {periods[period_type][period_no][0]}"

# 시간표 격자(중요!!)
class TimetableWidget(QTableWidget):
	"""요일 X교시 시간표 격자. 수업 하나는 합쳐진 칸 하나로 보임."""
	course_clicked = pyqtSignal(int)	#수업 칸을 더블클릭하면 그 수업의 course_id를 보냄
	def __init__(self, parent=None):
		super().__init__(parent)
		self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
		self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
		self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
		self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
		self.cellDoubleClicked.connect(self.on_cell_double_click)

	def set_slots(self, slots):
		"""slots 목록으로 격자를 다시 그림. 빈 목록이면 빈 시간표가 됨."""
		period = load_periods()
		# 열: 월~금, 토요일 수업이 있을 때만 '토'를 덧붙임.
		columns = list(weekday)
		has_saturday = False
		for slot in slots:
			if slot["day"] == saturday:
				has_saturday = True
		if has_saturday:
			columns.append(saturday)

		# 행: 주간 교시, 야간 수업이 있을 때만 야간 교시를 아래에 덧붙임.
		rows = [("주간", number) for number in range(1, default_period_count["주간"] + 1)]
		has_night = False
		for slot in slots:
			if slot["period_type"] == "야간":
				has_night = True
		if has_night:
			rows += [("야간", number) for number in range(1, default_period_count["야간"] + 1)]

		self.clearSpans()
		self.clear()
		self.setColumnCount(len(columns))
		self.setRowCount(len(rows))
		self.setHorizontalHeaderLabels(columns)
		self.setVerticalHeaderLabels([row_label(t, n, period) for t, n in rows])
		row_index = {}
		for i, key in enumerate(rows):
			row_index[key] = i
		for slot in slots:
			self.place_slot(slot, columns, row_index)

	def place_slot(self, slot, columns, row_index):
		"""수업 하나를 합친 칸으로 놓음."""
		col = columns.index(slot["day"])
		start = row_index[(slot["period_type"], slot["begin"])]
		end = row_index[(slot["period_type"], slot["end"])]

		course_id = int(slot["course_id"])
		item = QTableWidgetItem(slot["label"])
		item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
		item.setBackground(QColor(cell_color[course_id % len(cell_color)]))
		item.setForeground(QColor(text_color))
		item.setData(Qt.ItemDataRole.UserRole, course_id)	#칸에 course_id를 숨겨둠
		item.setFlags(Qt.ItemFlag.ItemIsEnabled)
		self.setItem(start, col, item)
		if end > start:
			self.setSpan(start, col, end - start + 1, 1)	#여러 교시짜리 수업은 칸을 세로로 합침

	def on_cell_double_click(self, row, col):
		item = self.item(row, col)
		if item is None:
			return
		course_id = item.data(Qt.ItemDataRole.UserRole)
		if course_id is not None:
			self.course_clicked.emit(int(course_id))

# 표 채우기
def fill_table(table, headers, rows, ids=None):
	"""QTableWidget을 채움. 읽기 전용에 행 단위로 선택되고, 행마다 id를 숨겨둠."""
	table.clear()
	table.setColumnCount(len(headers))
	table.setHorizontalHeaderLabels([str(h) for h in headers])
	table.setRowCount(len(rows))

	for row_num, row in enumerate(rows):
		for col_num, value in enumerate(row):
			item = QTableWidgetItem("" if value is None else str(value))
			table.setItem(row_num, col_num, item)

	table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
	table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
	table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
	table.verticalHeader().setVisible(False)
	table.horizontalHeader().setStretchLastSection(True)
	table.resizeColumnsToContents()
	table.row_id = list(ids) if ids is not None else []	#숨겨둔 id목록(selected_id가 읽음)

def selected_id(table):
	"""표에서 선택한 행에 숨겨둔 id를 돌려줌. 선택한 행이 없으면 None을 리턴함."""
	indexes = table.selectionModel().selectedIndexes()
	if not indexes:
		return None
	row = indexes[0].row()
	return table.row_id[row] if row < len(table.row_id) else None

# 알림창과 콤보박스
def info(parent, msg):
	QMessageBox.information(parent, "알림", msg)

def error(parent, msg):
	QMessageBox.warning(parent, "오류", msg)

def ask(parent, msg):
	"""예 / 아니요를 물어봄. 예라면 True임"""
	box = QMessageBox(parent)
	box.setWindowTitle("확인")
	box.setIcon(QMessageBox.Icon.Question)
	box.setText(msg)
	yes_button = box.addButton("예", QMessageBox.ButtonRole.YesRole)
	box.addButton("아니요", QMessageBox.ButtonRole.NoRole)
	box.exec()
	return box.clickedButton() is yes_button

def combo(items):
	"""(보이는 글자, 값) 목록으로 콤보박스를 만듦."""
	box = QComboBox()
	for label, value in items:
		box.addItem(str(label), value)
	return box