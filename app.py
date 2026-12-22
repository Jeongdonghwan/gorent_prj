import json
import os
import re
import secrets
from datetime import timedelta

import click
from dotenv import load_dotenv
from flask import Flask, Response, abort, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

import core
import db

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("SECRET_KEY 가 없습니다. .env.example 을 .env 로 복사하고 값을 채우세요.")
app.config.update(
    MAX_CONTENT_LENGTH=40 * 1024 * 1024,  # 사진 5장 업로드
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",  # HTTPS 서버에서는 1
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),  # "로그인 상태 유지"
)
app.teardown_appcontext(db.close_db)

# 사업자 정보. 아직 받지 못한 값은 시안의 [ ] 표시를 그대로 보여 준다.
SITE = {
    "phone": os.environ.get("SITE_PHONE") or "070-7806-9177",
    "ceo": os.environ.get("SITE_CEO") or "[대표자명]",
    "biz_no": os.environ.get("SITE_BIZ_NO") or "[000-00-00000]",
    "address": os.environ.get("SITE_ADDRESS") or "[사업장 주소]",
    "email": os.environ.get("SITE_EMAIL") or "[이메일 주소]",
}


# ── 보안: 모든 POST 에 CSRF 토큰, 사용자 폼에는 한 번만 쓰는 토큰(중복 제출 방지) ──

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
            abort(400)


def new_nonce():
    nonce = secrets.token_urlsafe(8)
    session["nonces"] = (session.get("nonces", []) + [nonce])[-20:]
    return nonce


def use_nonce():
    """폼에 실려 온 토큰을 한 번만 받아 준다. 두 번째 제출이면 False."""
    nonces = session.get("nonces", [])
    nonce = request.form.get("nonce")
    if nonce not in nonces:
        return False
    nonces.remove(nonce)
    session["nonces"] = nonces
    return True


# 페이지별 title(36~40자)·description(72~80자). 지역 + 검색되는 말(네이버 월 검색수 2026-12-21 조회) + 상호.
# 바꾸면 글자 수를 다시 센다: python test_app.py
_R5, _R6 = "광주·여수·목포·순천·나주", "광주·여수·목포·순천·나주·광양"
_TAIL = f"고렌트카 {SITE['phone']}"
META = {
    "index": {"title": f"{_R6} 렌트카·사고대차·장기렌트 | 고렌트카",
              "desc": f"{_R6} 렌트카·사고대차·장기렌트·보험대차. 24시간 상담, 원하시는 곳으로 배차. {_TAIL}"},
    "cars": {"title": f"{_R5} 렌트카 경차·중형·SUV·수입차 | 고렌트카",
             "desc": f"{_R6} 렌트카·수입차렌트·단기렌트. 경차·중형·SUV·RV 보유, 24시간 상담. {_TAIL}"},
    "accident": {"title": f"{_R6} 사고대차·보험대차 렌트카 | 고렌트카",
                 "desc": f"{_R6} 사고대차·보험대차·사고대차렌트. 보험사 접수 대행, 24시간 상담·배차. {_TAIL}"},
    "long_term": {"title": f"{_R6} 장기렌트·월렌트 렌트카 | 고렌트카",
                  "desc": f"{_R6} 장기렌트·월렌트·법인 장기렌트카. 세금·보험료 포함, 개인·법인 견적 상담. {_TAIL}"},
    "booking": {"title": f"{_R6} 렌트카 예약·사고대차 | 고렌트카",
                "desc": f"{_R6} 렌트카 예약·사고대차·단기렌트·장기렌트. 접수 후 전화 확정, 결제 없음. {_TAIL}"},
    "support": {"title": f"{_R6} 렌트카·사고대차 고객센터 | 고렌트카",
                "desc": f"{_R6} 렌트카·사고대차·장기렌트 문의. 24시간 상담, 자주 묻는 질문. 고렌트카 고객센터 {SITE['phone']}"},
    "about": {"title": f"{_R5} 렌트카·사고대차 오시는 길 | 고렌트카",
              "desc": f"{_R6} 렌트카·사고대차·장기렌트. 광주·전남 전지역 배차, 24시간 상담. 고렌트카 오시는 길 {SITE['phone']}"},
}


def site_url():
    return (os.environ.get("SITE_URL") or request.url_root).rstrip("/")


def site_img(name):
    """사이트 고정 사진: static/img/<name>.jpg|png|webp 가 있으면 그 경로, 없으면 None(회색 칸)."""
    for ext in ("jpg", "png", "webp"):
        if os.path.exists(os.path.join(app.static_folder, "img", f"{name}.{ext}")):
            return f"img/{name}.{ext}"
    return None


app.jinja_env.globals.update(
    site=SITE, meta=META, CLASSES=core.CLASSES, csrf_token=csrf_token, new_nonce=new_nonce, site_img=site_img,
    canonical=lambda: site_url() + request.path,
)
app.jinja_env.filters.update(
    label=core.label,
    mask_phone=core.mask_phone,
    won=lambda n: f"{n:,}원",
    md=lambda d: f"{d:%m.%d}" if d else "",
    ymd=lambda d: f"{d:%Y.%m.%d}" if d else "",
    mdhm=lambda d: f"{d:%m.%d %H:%M}" if d else "",
    ymdhm=lambda d: f"{d:%Y.%m.%d %H:%M}" if d else "",
)

DUP_MSG = "이미 접수되었거나 페이지가 오래되었습니다. 내용을 확인하고 다시 눌러 주세요."
PHONE_MSG = "연락처를 정확히 입력해 주세요. 예) 010-0000-0000"
AGREE_MSG = "개인정보 수집 및 이용에 동의해 주세요."


# ── 사용자 화면 ──

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/cars")
def cars_list():
    cls = request.args.get("class") if request.args.get("class") in core.CLASSES else None
    cars = db.query(
        "SELECT c.*, p.path AS photo FROM cars c"
        " LEFT JOIN car_photos p ON p.car_id = c.id AND p.kind = '대표'"
        " WHERE c.is_visible = 1 AND (%s IS NULL OR c.`class` = %s)"
        " ORDER BY c.`class`, c.name",
        (cls, cls),
    )
    return render_template("cars/list.html", cars=cars, cls=cls)


@app.route("/cars/<int:car_id>")
def car_detail(car_id):
    car = db.one("SELECT * FROM cars WHERE id = %s AND is_visible = 1", (car_id,))
    if not car:
        abort(404)
    photos = {p["kind"]: p["path"] for p in db.query("SELECT kind, path FROM car_photos WHERE car_id = %s", (car_id,))}
    return render_template("cars/detail.html", car=car, photos=photos)


def faqs_for(position):
    return db.query("SELECT question, answer FROM faqs WHERE position LIKE %s ORDER BY sort_order, id", (f"%{position}%",))


def inquiry_page(template, source, fixed_kind=None, extra=None, need_content=False, **ctx):
    """상담·견적·문의 폼 공통 처리. extra = {폼 이름: 관리자 화면에 보일 이름}"""
    error = None
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()[:50]
        phone = core.norm_phone(f.get("phone"))
        kind = fixed_kind or f.get("kind")
        content = f.get("content", "").strip()[:5000]
        if not use_nonce():
            error = DUP_MSG
        elif not name:
            error = "이름을 입력해 주세요."
        elif not phone:
            error = PHONE_MSG
        elif kind not in core.INQUIRY_KINDS:
            error = "문의 유형을 선택해 주세요."
        elif need_content and not content:
            error = "문의 내용을 입력해 주세요."
        elif not f.get("agree"):
            error = AGREE_MSG
        else:
            more = {lbl: f.get(key, "").strip()[:100] for key, lbl in (extra or {}).items() if f.get(key, "").strip()}
            db.execute(
                "INSERT INTO inquiries (name, phone, kind, source, content, extra) VALUES (%s, %s, %s, %s, %s, %s)",
                (name, phone, kind, source, content, json.dumps(more, ensure_ascii=False)),
            )
            return redirect(url_for("done"))
    return render_template(template, error=error, form=request.form, **ctx), (400 if error else 200)


@app.route("/accident", methods=["GET", "POST"])
def accident():
    return inquiry_page("accident.html", "사고대차 상담", fixed_kind="사고대차",
                        extra={"accident_type": "사고 유형"}, faqs=faqs_for("사고대차"))


@app.route("/long-term", methods=["GET", "POST"])
def long_term():
    return inquiry_page("long_term.html", "장기렌트 견적", fixed_kind="장기렌트",
                        extra={"customer": "구분", "wish_car": "희망 차종", "term": "계약 기간", "mileage": "연간 주행거리"})


@app.route("/support", methods=["GET", "POST"])
def support():
    notices = db.query("SELECT id, title, created_at FROM notices WHERE is_visible = 1 ORDER BY is_pinned DESC, created_at DESC, id DESC")
    return inquiry_page("support.html", "1:1 문의", need_content=True, notices=notices, faqs=faqs_for("고객센터"))


@app.route("/notice/<int:notice_id>")
def notice(notice_id):
    row = db.one("SELECT * FROM notices WHERE id = %s AND is_visible = 1", (notice_id,))
    if not row:
        abort(404)
    return render_template("notice.html", notice=row)


@app.route("/booking", methods=["GET", "POST"])
def booking():
    error = None
    form = request.form if request.method == "POST" else request.args
    # "차량 선택" 값은 분류 키이거나, 차량 상세에서 넘어온 "car:<id>"
    wish = None
    m = re.fullmatch(r"car:(\d+)", form.get("car_class", ""))
    car_id = m.group(1) if m else request.args.get("car_id")
    if car_id and str(car_id).isdigit():
        wish = db.one("SELECT id, name, `class` FROM cars WHERE id = %s AND is_visible = 1", (car_id,))
    if request.method == "POST":
        name = form.get("name", "").strip()[:50]
        phone = core.norm_phone(form.get("phone"))
        start, end = core.parse_date(form.get("start_date")), core.parse_date(form.get("end_date"))
        picked = wish if m else None
        car_class = picked["class"] if picked else (form.get("car_class") or None)
        if not use_nonce():
            error = DUP_MSG
        elif not start:
            error = "대여일을 선택해 주세요."
        elif form.get("end_date") and (not end or end < start):
            error = "반납일은 대여일과 같거나 그 뒤여야 합니다."
        elif car_class is not None and car_class not in core.CLASSES:
            error = "차량을 다시 선택해 주세요."
        elif form.get("kind") not in core.BOOKING_KINDS:
            error = "이용 목적을 선택해 주세요."
        elif not name:
            error = "이름을 입력해 주세요."
        elif not phone:
            error = PHONE_MSG
        elif not form.get("agree"):
            error = AGREE_MSG
        else:
            no = core.make_booking_no()
            booking_id = db.execute(
                "INSERT INTO bookings (booking_no, name, phone, kind, car_class, wish_car, start_date, end_date, place, memo, source)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '홈페이지')",
                (no, name, phone, form["kind"], car_class, picked["name"] if picked else "", start, end,
                 form.get("place", "").strip()[:255], form.get("memo", "").strip()[:5000]),
            )
            core.add_log("booking", booking_id, "홈페이지에서 예약 접수")
            return redirect(url_for("done", no=no))
    return render_template("booking.html", error=error, form=form, wish=wish), (400 if error else 200)


@app.route("/done")
def done():
    """접수 완료. no 가 있으면 예약, 없으면 상담·문의."""
    no = request.args.get("no", "")
    return render_template("done.html", no=no if re.fullmatch(r"B-\d{4}-\d{2,}", no) else None)


@app.route("/about")
def about():
    return render_template("about.html")


# ── SEO ──

@app.route("/robots.txt")
def robots():
    return Response(f"User-agent: *\nDisallow: /admin\nDisallow: /done\n\nSitemap: {site_url()}/sitemap.xml\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    paths = ["/", "/cars", "/accident", "/long-term", "/booking", "/support", "/about"]
    paths += [f"/cars/{c['id']}" for c in db.query("SELECT id FROM cars WHERE is_visible = 1 ORDER BY id")]
    paths += [f"/notice/{n['id']}" for n in db.query("SELECT id FROM notices WHERE is_visible = 1 ORDER BY id")]
    urls = "".join(f"<url><loc>{site_url()}{p}</loc></url>" for p in paths)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                    mimetype="application/xml")


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/admin"):
        return "Not Found", 404
    return render_template("error.html", title="페이지를 찾을 수 없습니다",
                           desc="주소가 바뀌었거나 삭제된 페이지입니다."), 404


@app.errorhandler(400)
def bad_request(_e):
    return render_template("error.html", title="페이지가 오래되었습니다",
                           desc="이전 페이지로 돌아가 새로고침한 뒤 다시 시도해 주세요."), 400


@app.errorhandler(413)
def too_large(_e):
    return "올린 파일이 너무 큽니다(합계 40MB 까지).", 413


import admin  # noqa: E402  (app 과 csrf 가 준비된 뒤에 불러온다)

app.register_blueprint(admin.bp)


# ── 명령 ──

FAQ_SEED = [  # 시안에 있던 질문. faqs 표가 비어 있을 때만 넣는다.
    ("사고대차", "사고대차 · 고객센터", "사고 직후 바로 차량을 받을 수 있나요?", "24시간 상담 가능하며, 보유 차량 상황에 따라 가장 빠른 시간에 배차해 드립니다."),
    ("사고대차", "사고대차", "어떤 차종으로 대차받을 수 있나요?", "경차부터 수입차까지 보유하고 있으며, 사고 차량과 동급 차종을 기준으로 안내해 드립니다."),
    ("사고대차", "사고대차", "비용은 누가 부담하나요?", "[보험 처리 기준 · 자기부담 여부 등 실제 운영 기준 입력]"),
    ("사고대차", "사고대차", "배차 가능한 지역은 어디인가요?", "광주 전지역과 전남 전지역에 배차해 드립니다."),
    ("예약", "고객센터", "예약은 어떻게 하나요?", "실시간 예약 페이지에서 접수하시거나 전화로 문의해 주세요. 접수 후 담당자가 연락드립니다."),
    ("이용", "고객센터", "대여할 때 필요한 것은 무엇인가요?", "운전면허증을 지참해 주세요. [추가 서류 · 연령 조건 입력]"),
    ("이용", "고객센터", "차량을 원하는 곳에서 받을 수 있나요?", "광주 · 전남 전지역 원하시는 곳으로 배차해 드립니다."),
    ("예약", "고객센터", "예약 변경 · 취소는 어떻게 하나요?", "[변경 · 취소 규정 입력]"),
]


@app.cli.command("db-ping")
def db_ping():
    """DB 연결 확인"""
    print("DB 연결 성공:", db.one("SELECT VERSION() AS v")["v"])


@app.cli.command("init-db")
def init_db():
    """schema.sql 로 표를 만들고, FAQ 가 비어 있으면 시안의 질문을 넣는다."""
    with open(os.path.join(app.root_path, "schema.sql"), encoding="utf-8") as fp:
        statements = [s for s in re.sub(r"--.*", "", fp.read()).split(";") if s.strip()]
    for sql in statements:
        db.execute(sql)
    if not db.one("SELECT COUNT(*) AS n FROM faqs")["n"]:
        for i, row in enumerate(FAQ_SEED, 1):
            db.execute("INSERT INTO faqs (category, position, question, answer, sort_order) VALUES (%s, %s, %s, %s, %s)", (*row, i))
    print(f"표 {len(statements)}개 준비 완료")


@app.cli.command("seed-cars")
def seed_cars():
    """시안의 차량 12대를 샘플로 넣는다(차량 표가 비어 있을 때만). 연식·연료·요금은 비워 둔다."""
    if db.one("SELECT COUNT(*) AS n FROM cars")["n"]:
        raise click.ClickException("이미 차량이 있어 넣지 않았습니다.")
    names = {"경차소형": ["모닝", "레이", "스파크"], "준중형중형": ["아반떼", "K5", "쏘나타", "K8"],
             "SUVRV": ["투싼", "스포티지", "쏘렌토"], "수입차": ["벤츠", "BMW"]}  # 시안 cars.html 의 차량 12대
    n = 0
    for i, (cls, cars) in enumerate(names.items(), 1):
        for name in cars:
            n += 1
            car_id = db.execute("INSERT INTO cars (plate_no, name, `class`) VALUES (%s, %s, %s)", (f"샘플-{n:02d}", name, cls))
            db.execute("INSERT INTO car_photos (car_id, kind, path) VALUES (%s, '대표', %s)", (car_id, f"img/class-{i}.jpg"))
    print(f"샘플 차량 {n}대 저장 완료")


@app.cli.command("create-admin")
@click.argument("username")
@click.password_option()
def create_admin(username, password):
    """관리자 계정을 만들거나 비밀번호를 바꾼다: flask create-admin <아이디>"""
    if len(password) < 8:
        raise click.ClickException("비밀번호는 8자 이상이어야 합니다.")
    db.execute(
        "INSERT INTO admins (username, password_hash) VALUES (%s, %s) ON DUPLICATE KEY UPDATE password_hash = VALUES(password_hash)",
        (username, generate_password_hash(password)),
    )
    print(f"관리자 '{username}' 저장 완료")
