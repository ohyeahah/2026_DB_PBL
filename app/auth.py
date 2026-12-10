import hashlib
from app import db

# 이름과 번호를 역할별로 찾는 SQL
sql_profile = {
	"student": "SELECT student_id AS id, name FROM Student WHERE login_id = %s",
	"professor": "SELECT prof_num AS id, name FROM Professor WHERE login_id = %s",
	"staff": "SELECT staff_num AS id, name FROM Staff WHERE login_id = %s",
}

def hash_password(pw):
	return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def login(login_id, pw):
	"""아이디랑 비번을 확인해서 사용자 정보를 리턴함. 계정이나 프로필이 없으면 None을 리턴함."""
	account = db.query_one(
		"SELECT login_id, role FROM Account WHERE login_id = %s AND password_hash = %s",
		(login_id, hash_password(pw)),
	)
	if account is None:
		return None

	profile = db.query_one(sql_profile[account["role"]], (account["login_id"],))
	if profile is None:
		return None

	return {
		"login_id": account["login_id"],
		"role": account["role"],
		"id": profile["id"],
		"name": profile["name"],
	}