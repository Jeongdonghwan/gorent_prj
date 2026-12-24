"""전체 흐름 점검: 사용자 폼 4종 저장 → 관리자 로그인 → 처리 → 사용자 화면 반영.

비어 있는 시험용 DB 에서만 돌린다(표를 만들고 행을 넣는다):
    DB_NAME=gorent_test 등 환경 변수를 준 뒤  python test_app.py
"""
import io
import os
import re
import sys

if not os.environ.get("DB_NAME", "").endswith("_test"):
    sys.exit("DB_NAME 이 _test 로 끝나는 시험용 DB 에서만 돌립니다.")

import core
from app import META, app
import db

core.demo()
for key, m in META.items():  # seo-meta 글자 수
    assert 36 <= len(m["title"]) <= 40, (key, len(m["title"]))
    assert 72 <= len(m["desc"]) <= 80, (key, len(m["desc"]))

app.testing = True
runner = app.test_cli_runner()
assert "준비 완료" in runner.invoke(args=["init-db"]).output
assert "저장 완료" in runner.invoke(args=["create-admin", "tester", "--password", "test-pass-1234"]).output

c = app.test_client()


def tokens(path):
    """페이지를 열어 폼에 들어 있는 CSRF 토큰과 한 번용 토큰을 꺼낸다."""
    html = c.get(path).get_data(as_text=True)
    out = {"csrf_token": re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)}
    m = re.search(r'name="nonce" value="([^"]+)"', html)
    if m:
        out["nonce"] = m.group(1)
    return out


def count(table):
    with app.app_context():
        return db.one(f"SELECT COUNT(*) AS n FROM {table}")["n"]


# 1) 사용자 페이지가 모두 뜬다
for path in ["/", "/cars", "/accident", "/long-term", "/booking", "/support", "/about", "/done", "/robots.txt", "/sitemap.xml"]:
    assert c.get(path).status_code == 200, path
assert c.get("/nope").status_code == 404 and c.get("/cars/999999").status_code == 404

# 2) 예약: 토큰 없음 → 400, 검증 실패 → 저장 안 됨, 성공 → 저장, 같은 토큰 재제출 → 저장 안 됨
n0 = count("bookings")
assert c.post("/booking", data={"name": "x"}).status_code == 400
good = {"start_date": "2026-12-22", "end_date": "2026-12-24", "car_class": "SUVRV", "kind": "단기렌트",
        "place": "광주 북구", "name": "홍길동", "phone": "01012345678", "memo": "=시험", "agree": "1"}
for bad in [{"phone": "1234"}, {"agree": ""}, {"end_date": "2026-12-01"}, {"kind": ""}, {"name": " "}, {"car_class": "없는분류"}]:
    assert c.post("/booking", data={**tokens("/booking"), **good, **bad}).status_code == 400, bad
assert count("bookings") == n0
t = tokens("/booking")
r = c.post("/booking", data={**t, **good})
assert r.status_code == 302 and "/done?no=B-" in r.location, r.location
assert count("bookings") == n0 + 1
assert c.post("/booking", data={**t, **good}).status_code == 400 and count("bookings") == n0 + 1  # 중복 제출

# 3) 상담·견적·문의
n0 = count("inquiries")
base = {"name": "김문의", "phone": "010-2222-3333", "agree": "1"}
assert c.post("/accident", data={**tokens("/accident"), **base, "accident_type": "자차 수리", "content": "수리 중"}).status_code == 302
assert c.post("/long-term", data={**tokens("/long-term"), **base, "customer": "법인", "term": "36개월"}).status_code == 302
assert c.post("/support", data={**tokens("/support"), **base, "kind": "기타", "content": "반납 장소 문의"}).status_code == 302
assert c.post("/support", data={**tokens("/support"), **base, "kind": "기타", "content": ""}).status_code == 400  # 내용 필수
assert count("inquiries") == n0 + 3

# 4) 관리자: 로그인 전에는 막힌다 → 로그인
assert c.get("/admin").status_code == 302 and "/admin/login" in c.get("/admin/bookings").location
assert c.post("/admin/login", data={**tokens("/admin/login"), "username": "tester", "password": "wrong"}).status_code == 200
assert c.post("/admin/login", data={**tokens("/admin/login"), "username": "tester", "password": "test-pass-1234"}).status_code == 302
csrf = {"csrf_token": tokens("/admin/bookings/new")["csrf_token"]}
for path in ["/admin", "/admin/bookings", "/admin/bookings/new", "/admin/cars", "/admin/cars/new", "/admin/inquiries",
             "/admin/notices", "/admin/faqs"]:
    assert c.get(path).status_code == 200, path

# 목록은 연락처 가운데를 가리고, 상세는 전체를 보여 준다
with app.app_context():
    bid = db.one("SELECT id FROM bookings ORDER BY id DESC LIMIT 1")["id"]
listing = c.get("/admin/bookings?q=홍길동").get_data(as_text=True)
assert "010-****-5678" in listing and "010-1234-5678" not in listing
assert "010-1234-5678" in c.get(f"/admin/bookings/{bid}").get_data(as_text=True)
csv_text = c.get("/admin/bookings.csv").get_data(as_text=True)
assert csv_text.startswith("\ufeff예약번호") and "'=시험" in csv_text  # 수식 주입 방지

# 차량 등록 + 사진(크게 올려도 긴 변 1600px 로 줄어든다) → 사용자 화면에 나온다
from PIL import Image
buf = io.BytesIO()
Image.new("RGB", (3000, 2000), "#888").save(buf, "PNG")
buf.seek(0)
plate = f"99시 {os.getpid() % 10000:04d}"
r = c.post("/admin/cars/new", data={**csrf, "plate_no": plate, "name": "시험 K8", "class": "준중형중형", "year": "2025",
                                     "fuel": "가솔린", "seats": "5인승", "gear": "자동", "status": "대여가능",
                                     "daily_price": "90,000", "is_visible": "1", "allow_accident": "1",
                                     "photo_0": (buf, "big.png")}, content_type="multipart/form-data")
assert r.status_code == 302, r.get_data(as_text=True)[:300]
car_id = int(r.location.rsplit("/", 1)[1].split("?")[0])
with app.app_context():
    photo = db.one("SELECT path FROM car_photos WHERE car_id = %s AND kind = '대표'", (car_id,))["path"]
photo_file = os.path.join(app.static_folder, photo)
assert max(Image.open(photo_file).size) == 1600
detail = c.get(f"/cars/{car_id}").get_data(as_text=True)
assert "시험 K8" in detail and "90,000원" in detail and photo in detail
assert "시험 K8" in c.get("/cars?class=준중형중형").get_data(as_text=True)
assert "시험 K8" not in c.get("/cars?class=수입차").get_data(as_text=True)
assert "시험 K8" in c.get(f"/booking?car_id={car_id}").get_data(as_text=True)  # 차량을 선택한 채로 예약
bad_img = c.post(f"/admin/cars/{car_id}", data={**csrf, "plate_no": plate, "name": "시험 K8", "class": "준중형중형", "status": "대여가능",
                                                 "photo_1": (io.BytesIO(b"not an image"), "x.jpg")}, content_type="multipart/form-data")
assert "bad=" in bad_img.location  # 이미지가 아닌 파일은 거른다

# 예약 처리: 배차 확정 + 차량 배정 + 기록
assert c.post(f"/admin/bookings/{bid}", data={**csrf, "action": "confirm", "status": "접수대기", "car_id": car_id,
                                               "start_date": "2026-12-22", "end_date": "2026-12-24"}).status_code == 302
assert c.post(f"/admin/bookings/{bid}", data={**csrf, "action": "log", "content": "통화 완료"}).status_code == 302
page = c.get(f"/admin/bookings/{bid}").get_data(as_text=True)
assert "배차 확정" in page and "통화 완료" in page and "상태 변경: 접수 대기 → 배차 확정" in page
assert c.post(f"/admin/bookings/{bid}", data={"action": "log", "content": "x"}).status_code == 400  # CSRF 없음

# 문의: 기록 저장 → 답변 완료, 예약으로 전환
with app.app_context():
    qid = db.one("SELECT id FROM inquiries ORDER BY id DESC LIMIT 1")["id"]
assert c.post("/admin/inquiries", data={**csrf, "id": qid, "content": "안내함"}).status_code == 302
r = c.post(f"/admin/bookings/new?inquiry={qid}", data={**csrf, "name": "김문의", "phone": "010-2222-3333", "kind": "단기렌트",
                                                        "car_class": "경차소형", "status": "접수대기", "start_date": "2026-12-25"})
assert r.status_code == 302
with app.app_context():
    q = db.one("SELECT status, booking_id FROM inquiries WHERE id = %s", (qid,))
assert q["status"] == "답변완료" and q["booking_id"]

# 공지·FAQ: 관리자에서 쓰면 사용자 화면에 나오고, 숨기거나 지우면 사라진다
title = f"시험 공지 {os.getpid()}"
c.post("/admin/notices", data={**csrf, "action": "save", "title": title, "body": "내용", "is_visible": "1"})
with app.app_context():
    nid = db.one("SELECT id FROM notices WHERE title = %s", (title,))["id"]
assert title in c.get("/support").get_data(as_text=True) and c.get(f"/notice/{nid}").status_code == 200
c.post("/admin/notices", data={**csrf, "action": "delete", "id": nid})
assert title not in c.get("/support").get_data(as_text=True) and c.get(f"/notice/{nid}").status_code == 404
assert "비용은 누가 부담하나요?" in c.get("/accident").get_data(as_text=True)       # 사고대차 위치 FAQ
assert "예약은 어떻게 하나요?" in c.get("/support").get_data(as_text=True)          # 고객센터 위치 FAQ
assert "예약은 어떻게 하나요?" not in c.get("/accident").get_data(as_text=True)

# 뒷정리: 시험으로 만든 사진·차량
with app.app_context():
    db.execute("DELETE FROM cars WHERE id = %s", (car_id,))
os.remove(photo_file)
# 비밀번호 변경: 현재 비밀번호가 틀리면 거절, 맞으면 새 비밀번호로만 로그인된다
pw = lambda cur, new: c.post("/admin/password", data={**csrf, "current": cur, "new": new, "confirm": new}).get_data(as_text=True)
assert "맞지 않습니다" in pw("wrong", "new-pass-5678") and "8자 이상" in pw("test-pass-1234", "short")
assert "바꿨습니다" in pw("test-pass-1234", "new-pass-5678")
assert c.get("/admin/logout").status_code == 302 and c.get("/admin").status_code == 302
assert c.post("/admin/login", data={**tokens("/admin/login"), "username": "tester", "password": "test-pass-1234"}).status_code == 200
assert c.post("/admin/login", data={**tokens("/admin/login"), "username": "tester", "password": "new-pass-5678"}).status_code == 302
print("전체 흐름 ok")
