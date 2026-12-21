"""사용자 화면과 관리자 화면이 같이 쓰는 값과 작은 함수."""
import re
from datetime import date

import db

# DB 값 → 화면 표시
CLASSES = {"경차소형": "경차 / 소형", "준중형중형": "준중형 / 중형", "SUVRV": "SUV / RV", "수입차": "수입차"}
LABELS = {
    "접수대기": "접수 대기", "배차확정": "배차 확정", "대여중": "대여 중", "반납완료": "반납 완료",
    "대여가능": "대여 가능", "정비중": "정비 중", "답변완료": "답변 완료",
}
BOOKING_KINDS = ["사고대차", "단기렌트", "장기렌트"]
BOOKING_STATUSES = ["접수대기", "배차확정", "대여중", "반납완료", "취소"]
INQUIRY_KINDS = BOOKING_KINDS + ["기타"]
CAR_STATUSES = ["대여가능", "대여중", "정비중"]
PHOTO_KINDS = ["대표", "외관", "측면", "실내", "트렁크"]


def label(value):
    return LABELS.get(value) or CLASSES.get(value) or value


def norm_phone(raw):
    """숫자만 남겨 010-1234-5678 꼴로. 전화번호가 아니면 None."""
    d = re.sub(r"\D", "", raw or "")
    if not re.fullmatch(r"0\d{8,10}", d):
        return None
    head = 2 if d.startswith("02") else 3
    return f"{d[:head]}-{d[head:-4]}-{d[-4:]}"


def mask_phone(phone):
    """목록 화면용: 가운데 자리를 가린다. 010-1234-5678 → 010-****-5678"""
    return re.sub(r"-\d+-", "-****-", phone or "")


def parse_date(raw):
    try:
        return date.fromisoformat(raw or "")
    except ValueError:
        return None


def make_booking_no():
    # ponytail: 같은 순간에 두 건이 들어오면 번호가 겹칠 수 있다(표시용 번호라 PK·UNIQUE 아님).
    # 접수가 몰리게 되면 날짜별 일련번호 테이블로 바꾼다.
    n = db.one("SELECT COUNT(*) AS n FROM bookings WHERE DATE(created_at) = CURDATE()")["n"]
    return f"B-{date.today():%m%d}-{n + 1:02d}"


def add_log(target_type, target_id, content, admin_id=None):
    """상담 기록. admin_id 가 없으면 화면에 '시스템'으로 나온다."""
    db.execute(
        "INSERT INTO logs (target_type, target_id, admin_id, content) VALUES (%s, %s, %s, %s)",
        (target_type, target_id, admin_id, content),
    )


def demo():
    assert norm_phone("010-1234-5678") == "010-1234-5678"
    assert norm_phone("01012345678") == "010-1234-5678"
    assert norm_phone("02 123 4567") == "02-123-4567"
    assert norm_phone("070-7806-9177") == "070-7806-9177"
    assert norm_phone("1234") is None and norm_phone("") is None and norm_phone("010-12-34") is None
    assert mask_phone("010-1234-5678") == "010-****-5678"
    assert mask_phone("02-123-4567") == "02-****-4567"
    assert parse_date("2026-12-21") == date(2026, 12, 21) and parse_date("x") is None
    assert label("접수대기") == "접수 대기" and label("SUVRV") == "SUV / RV" and label("취소") == "취소"
    print("core ok")


if __name__ == "__main__":
    demo()
