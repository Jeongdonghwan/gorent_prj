"""관리자 화면 (/admin). 로그인하지 않으면 로그인 화면으로 보낸다."""
import csv
import io
import json
import os
import secrets
from datetime import date

import pymysql
from flask import Blueprint, Response, abort, current_app, redirect, render_template, request, session, url_for
from PIL import Image, ImageOps
from werkzeug.security import check_password_hash, generate_password_hash

import core
import db

bp = Blueprint("admin", __name__, url_prefix="/admin")
PER_PAGE = 20


@bp.before_request
def require_login():
    if request.endpoint != "admin.login" and not session.get("admin_id"):
        return redirect(url_for("admin.login", next=request.path))


@bp.after_request
def no_store(resp):
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        row = db.one("SELECT * FROM admins WHERE username = %s", (request.form.get("username", ""),))
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            session.clear()
            session["admin_id"], session["admin_name"] = row["id"], row["username"]
            session.permanent = bool(request.form.get("keep"))
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/admin") else url_for("admin.dashboard"))
        error = "아이디 또는 비밀번호가 맞지 않습니다."
    return render_template("admin/login.html", error=error)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


@bp.route("/password", methods=["GET", "POST"])
def password():
    """로그인한 관리자 본인의 비밀번호 변경. 현재 비밀번호를 다시 확인한다."""
    error = done = None
    if request.method == "POST":
        f = request.form
        row = db.one("SELECT password_hash FROM admins WHERE id = %s", (session["admin_id"],))
        if not row or not check_password_hash(row["password_hash"], f.get("current", "")):
            error = "현재 비밀번호가 맞지 않습니다."
        elif len(f.get("new", "")) < 8:
            error = "새 비밀번호는 8자 이상이어야 합니다."
        elif f["new"] != f.get("confirm"):
            error = "새 비밀번호와 확인 입력이 서로 다릅니다."
        else:
            db.execute("UPDATE admins SET password_hash = %s WHERE id = %s", (generate_password_hash(f["new"]), session["admin_id"]))
            done = "비밀번호를 바꿨습니다. 다음 로그인부터 새 비밀번호를 쓰세요."
    return render_template("admin/password.html", error=error, done=done)


# ── 대시보드 ──

BOOKING_SELECT = ("SELECT b.*, c.name AS car_name, c.plate_no FROM bookings b"
                  " LEFT JOIN cars c ON c.id = b.car_id")


def count(sql, args=()):
    return db.one(f"SELECT COUNT(*) AS n FROM {sql}", args)["n"]


@bp.route("")
def dashboard():
    stats = {
        "new_today": count("bookings WHERE DATE(created_at) = CURDATE()"),
        "waiting": count("bookings WHERE status = '접수대기'"),
        "renting": count("cars WHERE status = '대여중'"),
        "cars": count("cars"),
        "returns": count("bookings WHERE end_date = CURDATE() AND status = '대여중'"),
        "unanswered": count("inquiries WHERE status = '신규'"),
    }
    return render_template(
        "admin/dashboard.html", stats=stats, today=date.today(),
        bookings=db.query(BOOKING_SELECT + " ORDER BY b.id DESC LIMIT 5"),
        inquiries=db.query("SELECT * FROM inquiries ORDER BY id DESC LIMIT 4"),
    )


# ── 예약 ──

def booking_filter():
    a = request.args
    where, args = ["1=1"], []
    if a.get("status") in core.BOOKING_STATUSES:
        where.append("b.status = %s"); args.append(a["status"])
    if a.get("kind") in core.BOOKING_KINDS:
        where.append("b.kind = %s"); args.append(a["kind"])
    if core.parse_date(a.get("start")):
        where.append("b.start_date = %s"); args.append(a["start"])
    q = a.get("q", "").strip()
    if q:
        like = f"%{q}%"
        where.append("(b.name LIKE %s OR b.phone LIKE %s OR REPLACE(b.phone, '-', '') LIKE %s OR b.booking_no LIKE %s)")
        args += [like, like, like, like]
    return " WHERE " + " AND ".join(where), args


def csv_response(filename, header, rows):
    """엑셀에서 바로 열리는 CSV(UTF-8 BOM). 수식으로 읽힐 수 있는 칸은 앞에 ' 를 붙인다."""
    def safe(v):
        v = "" if v is None else str(v)
        return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows([safe(v) for v in row] for row in rows)
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}_{date.today():%Y%m%d}.csv"})


@bp.route("/bookings")
def bookings():
    where, args = booking_filter()
    total = count("bookings b" + where, args)
    pages = max(1, -(-total // PER_PAGE))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)
    rows = db.query(BOOKING_SELECT + where + " ORDER BY b.id DESC LIMIT %s OFFSET %s", args + [PER_PAGE, (page - 1) * PER_PAGE])
    return render_template("admin/bookings.html", rows=rows, total=total, page=page, pages=pages)


@bp.route("/bookings.csv")
def bookings_csv():
    where, args = booking_filter()
    rows = db.query(BOOKING_SELECT + where + " ORDER BY b.id DESC", args)
    return csv_response(
        "bookings",
        ["예약번호", "접수일시", "고객명", "연락처", "구분", "차량 분류", "희망 차량", "배정 차량", "대여일", "반납일",
         "인수 장소", "보험사", "보험 접수번호", "메모", "상태", "접수 경로"],
        [[r["booking_no"], r["created_at"], r["name"], r["phone"], r["kind"], core.label(r["car_class"] or ""), r["wish_car"],
          f"{r['plate_no']} {r['car_name']}" if r["car_id"] else "", r["start_date"], r["end_date"], r["place"], r["insurer"],
          r["insurance_no"], r["memo"], core.label(r["status"]), r["source"]] for r in rows],
    )


def logs_of(target_type, target_id):
    return db.query(
        "SELECT l.*, a.username FROM logs l LEFT JOIN admins a ON a.id = l.admin_id"
        " WHERE l.target_type = %s AND l.target_id = %s ORDER BY l.id DESC", (target_type, target_id))


def car_options():
    return db.query("SELECT id, plate_no, name FROM cars ORDER BY name, plate_no")


def valid_car_id(raw):
    """폼에서 온 배정 차량. 비었으면 None, 없는 차량이면 400."""
    if not raw:
        return None
    if not raw.isdigit() or not db.one("SELECT id FROM cars WHERE id = %s", (raw,)):
        abort(400)
    return int(raw)


@bp.route("/bookings/<int:booking_id>", methods=["GET", "POST"])
def booking_detail(booking_id):
    b = db.one(BOOKING_SELECT + " WHERE b.id = %s", (booking_id,))
    if not b:
        abort(404)
    error = None
    if request.method == "POST":
        f = request.form
        if f.get("action") == "log":
            if f.get("content", "").strip():
                core.add_log("booking", booking_id, f["content"].strip()[:5000], session["admin_id"])
            return redirect(url_for("admin.booking_detail", booking_id=booking_id))
        status = "배차확정" if f.get("action") == "confirm" else f.get("status")
        start, end = core.parse_date(f.get("start_date")), core.parse_date(f.get("end_date"))
        if status not in core.BOOKING_STATUSES:
            abort(400)
        if f.get("end_date") and start and (not end or end < start):
            error = "반납일은 대여일과 같거나 그 뒤여야 합니다."
        else:
            db.execute("UPDATE bookings SET status = %s, car_id = %s, start_date = %s, end_date = %s WHERE id = %s",
                       (status, valid_car_id(f.get("car_id")), start, end, booking_id))
            if status != b["status"]:
                core.add_log("booking", booking_id, f"상태 변경: {core.label(b['status'])} → {core.label(status)}", session["admin_id"])
            return redirect(url_for("admin.booking_detail", booking_id=booking_id))
    return render_template("admin/booking_detail.html", b=b, error=error, form={}, cars=car_options(), logs=logs_of("booking", booking_id))


@bp.route("/bookings/new", methods=["GET", "POST"])
def booking_new():
    error, form = None, request.form
    inquiry = None
    if request.args.get("inquiry", "").isdigit():  # 문의 → 예약 전환
        inquiry = db.one("SELECT * FROM inquiries WHERE id = %s", (request.args["inquiry"],))
    if request.method == "GET" and inquiry:
        form = {"name": inquiry["name"], "phone": inquiry["phone"], "kind": inquiry["kind"], "memo": inquiry["content"] or ""}
    if request.method == "POST":
        name, phone = form.get("name", "").strip()[:50], core.norm_phone(form.get("phone"))
        start, end = core.parse_date(form.get("start_date")), core.parse_date(form.get("end_date"))
        if not name:
            error = "고객명을 입력해 주세요."
        elif not phone:
            error = "연락처를 정확히 입력해 주세요. 예) 010-0000-0000"
        elif form.get("kind") not in core.BOOKING_KINDS or form.get("car_class") not in core.CLASSES \
                or form.get("status") not in ("접수대기", "배차확정"):
            abort(400)
        elif not start:
            error = "대여일을 선택해 주세요."
        elif form.get("end_date") and (not end or end < start):
            error = "반납일은 대여일과 같거나 그 뒤여야 합니다."
        else:
            no = core.make_booking_no()
            booking_id = db.execute(
                "INSERT INTO bookings (booking_no, name, phone, kind, car_class, car_id, start_date, end_date, place,"
                " insurer, insurance_no, memo, status, source) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '관리자등록')",
                (no, name, phone, form["kind"], form["car_class"], valid_car_id(form.get("car_id")), start, end,
                 form.get("place", "").strip()[:255], form.get("insurer", "").strip()[:100],
                 form.get("insurance_no", "").strip()[:100], form.get("memo", "").strip()[:5000], form["status"]),
            )
            core.add_log("booking", booking_id, "관리자가 예약 등록", session["admin_id"])
            if inquiry:
                db.execute("UPDATE inquiries SET booking_id = %s, status = '답변완료' WHERE id = %s", (booking_id, inquiry["id"]))
                core.add_log("inquiry", inquiry["id"], f"예약으로 전환: {no}", session["admin_id"])
            return redirect(url_for("admin.booking_detail", booking_id=booking_id))
    return render_template("admin/booking_new.html", error=error, form=form, cars=car_options(), inquiry=inquiry)


# ── 차량 ──

@bp.route("/cars")
def cars():
    a = request.args
    where, args = ["1=1"], []
    if a.get("class") in core.CLASSES:
        where.append("`class` = %s"); args.append(a["class"])
    if a.get("status") in core.CAR_STATUSES:
        where.append("status = %s"); args.append(a["status"])
    if a.get("q", "").strip():
        like = f"%{a['q'].strip()}%"
        where.append("(plate_no LIKE %s OR name LIKE %s)"); args += [like, like]
    rows = db.query("SELECT * FROM cars WHERE " + " AND ".join(where) + " ORDER BY id DESC", args)
    return render_template("admin/cars.html", rows=rows)


def save_photo(car_id, kind, file):
    """긴 변 1600px 로 줄여 static/uploads/ 에 JPEG 로 저장한다. 이미지가 아니면 OSError."""
    img = ImageOps.exif_transpose(Image.open(file.stream))
    img.thumbnail((1600, 1600))
    folder = os.path.join(current_app.static_folder, "uploads")
    os.makedirs(folder, exist_ok=True)
    path = f"uploads/car{car_id}_{core.PHOTO_KINDS.index(kind)}_{secrets.token_hex(4)}.jpg"
    img.convert("RGB").save(os.path.join(current_app.static_folder, path), "JPEG", quality=85)
    old = db.one("SELECT path FROM car_photos WHERE car_id = %s AND kind = %s", (car_id, kind))
    db.execute("INSERT INTO car_photos (car_id, kind, path) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE path = VALUES(path)",
               (car_id, kind, path))
    if old and old["path"].startswith("uploads/"):  # 샘플 차량은 static/img 의 공용 사진을 가리킨다 — 지우지 않는다
        try:
            os.remove(os.path.join(current_app.static_folder, old["path"]))
        except OSError:
            pass


@bp.route("/cars/new", methods=["GET", "POST"], defaults={"car_id": None})
@bp.route("/cars/<int:car_id>", methods=["GET", "POST"])
def car_form(car_id):
    car = None
    if car_id:
        car = db.one("SELECT * FROM cars WHERE id = %s", (car_id,))
        if not car:
            abort(404)
    error, form = None, (request.form if request.method == "POST" else car or {"is_visible": 1, "allow_accident": 1})
    if request.method == "POST":
        f = request.form
        price = f.get("daily_price", "").replace(",", "").strip()
        if not f.get("plate_no", "").strip() or not f.get("name", "").strip():
            error = "차량번호와 차종명을 입력해 주세요."
        elif f.get("class") not in core.CLASSES or f.get("status") not in core.CAR_STATUSES:
            abort(400)
        elif price and not price.isdigit():
            error = "일 대여료는 숫자만 입력해 주세요."
        else:
            values = (
                f["plate_no"].strip()[:20], f["name"].strip()[:100], f["class"], f.get("year", "").strip()[:10],
                f.get("fuel", "")[:20], f.get("seats", "")[:10], f.get("gear", "")[:10], f.get("options", "").strip()[:255],
                f.get("description", "").strip()[:5000], int(price) if price else None, f["status"],
                int(bool(f.get("is_visible"))), int(bool(f.get("allow_accident"))), int(bool(f.get("allow_long_term"))),
                f.get("memo", "").strip()[:5000],
            )
            cols = ("plate_no", "name", "`class`", "year", "fuel", "seats", "gear", "options", "description",
                    "daily_price", "status", "is_visible", "allow_accident", "allow_long_term", "memo")
            try:
                if car:
                    db.execute(f"UPDATE cars SET {', '.join(c + ' = %s' for c in cols)} WHERE id = %s", values + (car_id,))
                else:
                    car_id = db.execute(f"INSERT INTO cars ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})", values)
            except pymysql.err.IntegrityError:
                error = "이미 등록된 차량번호입니다."
            else:
                bad = []
                for kind in core.PHOTO_KINDS:
                    file = request.files.get(f"photo_{core.PHOTO_KINDS.index(kind)}")
                    if file and file.filename:
                        try:
                            save_photo(car_id, kind, file)
                        except (OSError, ValueError, Image.DecompressionBombError):
                            bad.append(kind)
                return redirect(url_for("admin.car_form", car_id=car_id, bad=",".join(bad) or None))
    photos = {p["kind"]: p["path"] for p in db.query("SELECT kind, path FROM car_photos WHERE car_id = %s", (car_id,))} if car_id else {}
    if request.args.get("bad"):
        error = f"사진으로 읽을 수 없는 파일이 있어 저장하지 못했습니다: {request.args['bad']}"
    return render_template("admin/car_form.html", car=car, form=form, photos=photos, error=error)


# ── 문의 ──

INQUIRY_LIMIT = 200  # ponytail: 최근 200건만 보여 준다. 더 쌓이면 예약 목록처럼 페이지를 나눈다.


@bp.route("/inquiries", methods=["GET", "POST"])
def inquiries():
    if request.method == "POST":
        inquiry_id = request.form.get("id", type=int)
        if not db.one("SELECT id FROM inquiries WHERE id = %s", (inquiry_id,)):
            abort(404)
        if request.form.get("content", "").strip():  # 기록을 남기면 답변 완료로 본다
            core.add_log("inquiry", inquiry_id, request.form["content"].strip()[:5000], session["admin_id"])
            db.execute("UPDATE inquiries SET status = '답변완료' WHERE id = %s", (inquiry_id,))
        return redirect(url_for("admin.inquiries", id=inquiry_id) + "#panel")
    rows = db.query("SELECT * FROM inquiries ORDER BY id DESC LIMIT %s", (INQUIRY_LIMIT,))
    picked = db.one("SELECT * FROM inquiries WHERE id = %s", (request.args.get("id", type=int),))
    if picked:
        picked["extra"] = json.loads(picked["extra"] or "{}")
        picked["booking"] = db.one("SELECT id, booking_no FROM bookings WHERE id = %s", (picked["booking_id"],))
    return render_template("admin/inquiries.html", rows=rows, picked=picked,
                           logs=logs_of("inquiry", picked["id"]) if picked else [])


@bp.route("/inquiries.csv")
def inquiries_csv():
    rows = db.query("SELECT * FROM inquiries ORDER BY id DESC")
    return csv_response(
        "inquiries", ["접수일시", "고객명", "연락처", "유형", "접수 경로", "문의 내용", "추가 정보", "상태"],
        [[r["created_at"], r["name"], r["phone"], r["kind"], r["source"], r["content"],
          " / ".join(f"{k}: {v}" for k, v in json.loads(r["extra"] or "{}").items()), core.label(r["status"])] for r in rows],
    )


# ── 공지·FAQ ──

@bp.route("/notices", methods=["GET", "POST"])
def notices():
    error = None
    if request.method == "POST":
        f, notice_id = request.form, request.form.get("id", type=int)
        if f.get("action") == "delete" and notice_id:
            db.execute("DELETE FROM notices WHERE id = %s", (notice_id,))
        elif not f.get("title", "").strip():
            error = "제목을 입력해 주세요."
        else:
            values = (f["title"].strip()[:200], f.get("body", "").strip()[:20000], int(bool(f.get("is_pinned"))), int(bool(f.get("is_visible"))))
            if notice_id:
                db.execute("UPDATE notices SET title = %s, body = %s, is_pinned = %s, is_visible = %s WHERE id = %s", values + (notice_id,))
            else:
                db.execute("INSERT INTO notices (title, body, is_pinned, is_visible) VALUES (%s, %s, %s, %s)", values)
        if not error:
            return redirect(url_for("admin.notices"))
    rows = db.query("SELECT * FROM notices ORDER BY id DESC")
    picked = db.one("SELECT * FROM notices WHERE id = %s", (request.values.get("id", type=int),))
    return render_template("admin/notices.html", rows=rows, picked=picked, error=error,
                           form=request.form if error else picked or {"is_visible": 1})


FAQ_CATEGORIES = ["사고대차", "장기렌트", "예약", "이용"]
FAQ_POSITIONS = ["고객센터", "사고대차", "사고대차 · 고객센터", "장기렌트"]


@bp.route("/faqs", methods=["GET", "POST"])
def faqs():
    error = None
    if request.method == "POST":
        f, faq_id = request.form, request.form.get("id", type=int)
        if f.get("action") == "delete" and faq_id:
            db.execute("DELETE FROM faqs WHERE id = %s", (faq_id,))
        elif f.get("category") not in FAQ_CATEGORIES or f.get("position") not in FAQ_POSITIONS:
            abort(400)
        elif not f.get("question", "").strip():
            error = "질문을 입력해 주세요."
        else:
            order = f.get("sort_order", "").strip()
            values = (f["category"], f["position"], int(order) if order.isdigit() else 1,
                      f["question"].strip()[:255], f.get("answer", "").strip()[:5000])
            if faq_id:
                db.execute("UPDATE faqs SET category = %s, position = %s, sort_order = %s, question = %s, answer = %s WHERE id = %s", values + (faq_id,))
            else:
                db.execute("INSERT INTO faqs (category, position, sort_order, question, answer) VALUES (%s, %s, %s, %s, %s)", values)
        if not error:
            return redirect(url_for("admin.faqs"))
    rows = db.query("SELECT * FROM faqs ORDER BY sort_order, id")
    picked = db.one("SELECT * FROM faqs WHERE id = %s", (request.values.get("id", type=int),))
    return render_template("admin/faqs.html", rows=rows, picked=picked, error=error, form=request.form if error else picked or {},
                           categories=FAQ_CATEGORIES, positions=FAQ_POSITIONS)
