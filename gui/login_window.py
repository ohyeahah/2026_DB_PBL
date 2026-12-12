from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout)
from app import auth, db
from gui import widgets

fail_lim = 3	#이 횟수만큼 틀리면 잠금
lock_time = 30	#잠그는 시간(초)임

class LoginWindow(QDialog):
	"""로그인 창. 성공하면 self.user에 사용자 정보를 저장함."""
	def __init__(self, parent=None):
		super().__init__(parent)
		self.user = None
		self.fail_count = 0
		self.setWindowTitle("빵사조 수강신청 시스템 — 로그인")
		self.setMinimumWidth(400)
		layout = QVBoxLayout(self)
		title = QLabel("빵사조 수강신청")
		title.setStyleSheet("font-size: 20px; font-weight: bold;")
		layout.addWidget(title)
		form = QFormLayout()

		self.id_input = QLineEdit()
		self.pw_input = QLineEdit()
		self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)	#입력한 글자를 ●로 보여줌
		form.addRow("아이디", self.id_input)
		form.addRow("비밀번호", self.pw_input)
		layout.addLayout(form)

		button_row = QHBoxLayout()
		button_row.addStretch()
		self.login_button = QPushButton("로그인")
		# 로그인 버튼이 Enter키의 기본 버튼이 안되게 함
		self.login_button.setAutoDefault(False)
		self.login_button.setDefault(False)
		button_row.addWidget(self.login_button)
		layout.addLayout(button_row)

		help_text = QLabel("테스트 계정: 학생 20250B212 · 교수 p1007 · 교직원 staff01 (비밀번호 1234)")
		help_text.setWordWrap(True)
		help_text.setStyleSheet("color: gray;")
		layout.addWidget(help_text)
		self.pw_input.returnPressed.connect(self.on_login)
		self.login_button.clicked.connect(self.on_login)

	def on_login(self):
		if not self.login_button.isEnabled(): return
		login_id = self.id_input.text().strip()
		pw = self.pw_input.text()

		try:
			user = auth.login(login_id, pw)
		except db.DBError as err:
			widgets.error(self, f"서버와 통신하지 못했습니다: {err}")
			return
		if user is not None:
			self.user = user
			self.accept()
			return

		self.fail_count += 1
		self.pw_input.clear()
		self.pw_input.setFocus()
		message = "아이디 또는 비밀번호가 맞지 않습니다."
		if self.fail_count >= fail_lim:
			message += f"\n{fail_lim}번 틀려서 {lock_time}초 동안 로그인할 수 없습니다."
			self.start_lock()
		widgets.error(self, message)

	def start_lock(self):
		self.login_button.setEnabled(False)
		QTimer.singleShot(lock_time * 1000, self.end_lock)

	def end_lock(self):
		self.fail_count = 0	#실패 횟수 초기화
		self.login_button.setEnabled(True)