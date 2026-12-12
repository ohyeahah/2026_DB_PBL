from datetime import datetime
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton, QTabWidget, QVBoxLayout, QWidget)
from app import db
from gui import widgets

role_name = {"student": "학생", "professor": "교수", "staff": "교직원"}
title_style = """
    #header { background-color: #1e3a8a; }
    #header QLabel { color: white; font-weight: bold; }
    #header QPushButton { background-color: white; color: #1e3a8a; padding: 3px 12px; }
"""

def make_tab_list(user):
	"""역할에 맞는(탭 제목, 위젯) 목록을 만듦. 탭 파일은 필요한 것만 불러옴."""
	role = user["role"]
	if role == "student":
		from gui import student_tabs
		return student_tabs.make_tabs(user)
	if role == "professor":
		from gui import professor_tabs
		return professor_tabs.make_tabs(user)
	from gui import data_admin_tab, staff_tabs
	return staff_tabs.make_tabs(user) + data_admin_tab.make_tabs(user)

class MainWindow(QMainWindow):
	"""탭을 담는 메인 창. 로그아웃하면 logout 신호를 보냄."""
	logout = pyqtSignal()

	def __init__(self, user):
		super().__init__()
		self.user = user
		self.is_logout = False	#로그아웃으로 닫는 것인지 표시함

		self.setWindowTitle("빵사조 수강신청 시스템")
		self.resize(1100, 720)
		self.setMinimumSize(900, 600)

		center = QWidget()
		layout = QVBoxLayout(center)
		layout.setContentsMargins(0, 0, 0, 0)
		layout.setSpacing(0)
		layout.addWidget(self.make_title())

		self.tabs = QTabWidget()
		layout.addWidget(self.tabs)
		self.setCentralWidget(center)

		for tab_title, tab in make_tab_list(user):
			self.tabs.addTab(tab, tab_title)
		self.tabs.currentChanged.connect(self.on_tab_changed)
		self.on_tab_changed(self.tabs.currentIndex())	#처음 열리는 탭도 새로고침함

	def make_title(self):
		title = QWidget()
		title.setObjectName("header")
		title.setStyleSheet(title_style)
		row = QHBoxLayout(title)

		text = f"{role_name[self.user['role']]} {self.user['name']}"
		if self.user["role"] == "student":
			text += f" ({self.user['id']})"	#학번은 학생한테만 보여줌.
		self.logout_button = QPushButton("로그아웃")
		self.logout_button.clicked.connect(self.on_logout)
		row.addWidget(QLabel("빵사조 수강신청 시스템"))
		row.addStretch()
		row.addWidget(QLabel(text))
		row.addWidget(self.logout_button)
		return title

	def on_tab_changed(self, index):
		"""탭이 바뀔 때마다 그 탭의 refresh()를 불러서 최신 데이터를 보여줌."""
		tab = self.tabs.widget(index)
		try:
			tab.refresh()
		except db.DBError as err:	#서버 오류는 알림창으로 보여줌
			widgets.error(self, f"화면을 새로고침하지 못했습니다: {err}")
			return
		self.statusBar().showMessage(f"마지막 갱신 {datetime.now():%H:%M}")

	def on_logout(self):
		self.is_logout = True
		self.close()
		self.logout.emit()

	def closeEvent(self, event):
		"""창의 X버튼으로 닫으면 프로그램 전체를 끝냄. 로그아웃일 때는 끝내지 않음."""
		if not self.is_logout:
			QApplication.quit()
		event.accept()