import os
import sys
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

main_dir = os.path.dirname(os.path.abspath(__file__))
window_save = []	#열려 있는 메인 창을 담아 둠

def config_check():
	if os.path.exists(os.path.join(main_dir, "config.py")):
		return True
	QMessageBox.critical(
		None, "설정 파일 없음",
		"접속 정보 파일(config.py)이 없습니다.\n\nconfig.example.py 파일을 복사해서 이름을 config.py로 바꾼 뒤,\n파일을 열어 서버 주소, 아이디, 비밀번호, DB 이름을 적어 주세요.",
	)
	return False

def server_check(db):
	"""DB 서버에 실제로 접속해 봄. 실패하면 안내하고 False."""
	try:
		db.get_conn()
	except UnicodeError as error:
		QMessageBox.critical(
			None, "설정 확인 필요",
			f"config.py의 접속 정보에 한글이 들어 있습니다.\n서버 주소, 아이디, 비밀번호를 영어와 숫자로 적어 주세요.\n\n{error}",
		)
		return False
	except (db.DBError, OSError) as error:
		QMessageBox.critical(
			None, "서버 연결 실패",
			f"서버 연결을 확인하세요(학교 밖이면 접속이 막혀 있을 수 있음)\n\n{error}",
		)
		return False
	return True

def show_login():
	"""로그인 성공 시 메인 창을 연다."""
	from app import db
	from gui import widgets
	from gui.login_window import LoginWindow
	from gui.main_window import MainWindow

	login = LoginWindow()
	if login.exec() != QDialog.DialogCode.Accepted:
		QApplication.quit()
		return

	try:
		window = MainWindow(login.user)
	except db.DBError as error:
		widgets.error(None, f"화면을 만들지 못했습니다: {error}")
		show_login()	#로그인 창으로 다시 돌아감
		return

	window.logout.connect(show_login)	#로그아웃하면 다시 로그인 창을 띄움
	window_save[:] = [window]
	window.show()

def main():
	qt_app = QApplication(sys.argv)
	# 창이 다 닫혀도 프로그램이 안끝나게 함.
	qt_app.setQuitOnLastWindowClosed(False)
	qt_app.setStyle("Fusion")
	style_path = os.path.join(main_dir, "gui", "style.qss")
	if os.path.exists(style_path):
		with open(style_path, encoding="utf-8") as f:
			qt_app.setStyleSheet(f.read())

	if not config_check():
		return 1
	# config.py가 있는지 확인하고 불러올것
	from app import db
	if not server_check(db):
		return 1

	# 로그인 창 열기.
	QTimer.singleShot(0, show_login)
	return qt_app.exec()

if __name__ == "__main__":
	sys.exit(main())