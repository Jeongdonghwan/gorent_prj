# 고렌트카 (GO RENT) 홈페이지

광주·전남 사고대차 전문 렌트카 업체의 홈페이지와 관리자 페이지.
`prototype/` 폴더의 HTML이 확정 시안이다. 화면은 시안과 똑같이 나와야 한다.

## 작업 방식

- 아래 Phase를 **한 번에 하나씩** 진행한다. 한 Phase가 끝나면 멈추고, 한 일과 확인 방법을 보고한 뒤 다음 지시를 기다린다.
- 시안에 없는 화면·기능·문구를 임의로 추가하지 않는다. 필요해 보이면 먼저 묻는다.
- 시안의 `[ ]` 표시(예: `[대표자명]`, `[일 대여료]`)는 아직 받지 못한 실제 정보다. 지어내지 말고 그대로 두거나 설정값·DB 값으로 뺀다.
- "미정 사항"에 있는 항목은 구현 전에 반드시 확인받는다.

## 기술 스택

- Python 3 / Flask / Jinja2 서버 렌더링 (SPA 아님)
- MariaDB (PyMySQL 또는 SQLAlchemy 중 하나로 통일)
- 배포: Cafe24 가상서버 (gunicorn + nginx)
- 프런트: 순수 HTML/CSS + 최소한의 바닐라 JS. 프레임워크·빌드 도구 없음.
- 폰트: Noto Sans KR (400/500/700/900)

## 디자인 규칙

시안은 인라인 스타일로 되어 있다. 구현할 때 `static/css/site.css`, `static/css/admin.css`로 옮기되 값은 바꾸지 않는다.

| 항목 | 값 |
|---|---|
| 검정(헤더 띠·패널·버튼) | `#0c0c0d`, `#111` |
| 골드(강조·주요 버튼) | `#f5b800` (위 글자는 항상 검정) |
| 골드 글자(흰 배경 위) | `#8a6500` |
| 본문 글자 / 보조 글자 | `#111` / `#444`, `#555` |
| 회색 패널 | `#f3f4f6`, 사진 자리 `#efefec` |
| 테두리 | `#e2e2dd`, `#ddddd8`, 입력창 `#c9c9c4` |
| 모서리 | 버튼·입력 6px, 카드 10px, 패널 12px |
| 본문 폭 | 최대 1200px, 좌우 여백 24px |
| 반응형 | 900px 이하에서 그리드 1~2열로, 상단 메뉴는 햄버거 메뉴로 대체(시안은 숨김 처리만 되어 있음) |

- 골드 글자를 흰 배경에 쓰지 않는다(대비 부족). 흰 배경에서는 밑줄·테두리·배경으로만 쓴다.
- 아이콘은 시안의 인라인 SVG를 그대로 쓴다. 이모지·아이콘 폰트 금지.
- `data-picture-slot`이 붙은 회색 칸은 사진 자리다. 실제 `<img>`로 바꾸고, 사진이 없을 때는 같은 비율의 회색 칸을 보여준다.
- 표는 시안처럼 `<table>` 그대로, 좁은 화면에서는 표만 가로 스크롤.

## 화면 ↔ 라우트 ↔ 템플릿

공통: `templates/base.html`(상단 띠·헤더·푸터), `templates/admin/base.html`(왼쪽 메뉴).

### 사용자

| 시안 | 라우트 | 템플릿 | 내용 |
|---|---|---|---|
| index.html | `/` | index.html | 히어로, 빠른 예약, 차종 4종, 사고대차·장기렌트 안내, 실시간 상담, 예약 절차 |
| cars.html | `/cars?class=` | cars/list.html | 분류 탭 + 차량 카드 (DB에서 노출 차량만) |
| car-detail.html | `/cars/<id>` | cars/detail.html | 사진, 제원, 대여 조건, 예약·전화 버튼 |
| accident.html | `/accident` | accident.html | 안내, 절차, FAQ(사고대차 분류), 상담 신청 폼 |
| long-term.html | `/long-term` | long_term.html | 장점, 조건, 절차, 견적 문의 폼 |
| booking.html | `/booking` | booking.html | 예약 접수 폼 → 접수 완료 화면 |
| support.html | `/support` | support.html | 상담 채널, 공지 목록, FAQ, 1:1 문의 폼 |
| about.html | `/about` | about.html | 인사말, 서비스 지역, 지도, 사업자 정보 |

추가로 필요한 화면(시안 없음, 같은 스타일로 만든다): 공지 상세 `/notice/<id>`, 예약 접수 완료, 404.

### 관리자 (`/admin`, 로그인 필수)

| 시안 | 라우트 | 내용 |
|---|---|---|
| admin-login.html | `/admin/login` | 아이디·비밀번호 로그인 |
| admin-dashboard.html | `/admin` | 오늘 신규 예약, 대여 중, 반납 예정, 미답변 문의, 최근 예약·문의 |
| admin-bookings.html | `/admin/bookings` | 상태·구분·대여일·검색 필터, 목록, 엑셀 다운로드 |
| admin-booking-detail.html | `/admin/bookings/<id>` | 예약·고객 정보, 상태 변경, 차량 배정, 상담 기록 |
| admin-booking-new.html | `/admin/bookings/new` | 전화 예약 직접 등록 |
| admin-cars.html | `/admin/cars` | 차량 목록, 분류·상태 필터 |
| admin-car-form.html | `/admin/cars/new`, `/admin/cars/<id>` | 차량 등록·수정, 사진 5장 업로드 |
| admin-inquiries.html | `/admin/inquiries` | 문의 목록, 상담 기록, 예약으로 전환 |
| admin-notices.html | `/admin/notices` | 공지 목록·작성·수정·삭제 |
| admin-faq.html | `/admin/faqs` | FAQ 목록·작성·수정·삭제, 노출 위치·순서 |

## 데이터 (초안)

- `admins` — id, username, password_hash, created_at
- `cars` — id, plate_no, name, class(경차소형/준중형중형/SUVRV/수입차), year, fuel, seats, gear, options, description, daily_price, status(대여가능/대여중/정비중), is_visible, allow_accident, allow_long_term, memo, created_at
- `car_photos` — id, car_id, kind(대표/외관/측면/실내/트렁크), path
- `bookings` — id, booking_no(`B-MMDD-NN`), name, phone, kind(사고대차/단기렌트/장기렌트), car_class, car_id(배정 차량, NULL 가능), start_date, end_date, place, insurer, insurance_no, memo, status(접수대기/배차확정/대여중/반납완료/취소), source(홈페이지/관리자등록), created_at
- `inquiries` — id, name, phone, kind(사고대차/단기렌트/장기렌트/기타), source(사고대차 상담/장기렌트 견적/1:1 문의), content, extra(JSON: 계약 기간·주행거리 등), status(신규/답변완료), booking_id(전환 시), created_at
- `logs` — id, target_type(booking/inquiry), target_id, admin_id, content, created_at (상담 기록)
- `notices` — id, title, body, is_pinned, is_visible, created_at
- `faqs` — id, category, position(고객센터/사고대차/장기렌트), question, answer, sort_order

## 기능 요구

- 사용자 폼 4종(예약, 사고대차 상담, 장기렌트 견적, 1:1 문의)은 모두 DB에 저장되고 관리자에서 보인다. 개인정보 동의 체크 필수, 연락처 형식 검증, 중복 제출 방지.
- 메인 "빠른 예약"은 선택값을 들고 `/booking`으로 넘어간다.
- 차량 상세의 "이 차량으로 예약하기"는 차량을 선택한 채로 `/booking`으로 간다.
- 관리자 목록 화면의 연락처는 가운데 4자리를 가린다. 상세 화면에서는 전체 표시.
- 관리자 비밀번호는 해시 저장, 세션 로그인, 모든 POST에 CSRF 토큰.
- 업로드 사진은 서버에서 리사이즈(긴 변 1600px)해 `static/uploads/`에 저장.
- SEO: 페이지별 title·description, 시맨틱 태그, sitemap.xml, robots.txt, 전화번호 `tel:` 링크.

## 미정 사항 (구현 전에 확인)

1. **결제**: 메인의 예약 절차에는 "04 결제하기"가 있지만 예약 페이지는 "온라인 결제 없음, 접수 후 전화 확정"으로 되어 있다. 어느 쪽인지 확정 필요. 기본안은 결제 없음.
2. **문자 발송**: 관리자 화면에 "문자 보내기" 버튼이 있다. 발송 업체(API)가 정해질 때까지 버튼만 두고 동작은 막아 둔다.
3. **카카오톡·문자 상담 링크**: 채널 주소와 수신 번호 미정.
4. **지도**: 네이버/카카오 중 선택, 주소 미정.
5. **사업자 정보·대여 조건·요금**: `[ ]` 항목 전부.
6. **지역별 페이지**(예: 광주 북구 사고대차): 만들지 여부 미정. 만들기로 하면 별도 Phase로 추가.

## Phase

1. **뼈대** — Flask 프로젝트 구조, 설정(.env), DB 연결, `base.html`, 공통 CSS 분리. 메인 한 페이지가 시안과 똑같이 뜨는 것까지.
2. **사용자 정적 페이지** — accident, long-term, support, about, booking, cars, car-detail을 템플릿으로. 데이터는 아직 하드코딩.
3. **DB + 차량** — 스키마 생성, 차량 목록·상세를 DB에서 읽기.
4. **폼 접수** — 예약·상담·견적·문의 저장, 완료 화면, 검증.
5. **관리자 1** — 로그인, 공통 레이아웃, 대시보드, 예약 목록·상세·등록.
6. **관리자 2** — 차량 관리(사진 업로드), 문의 관리, 공지·FAQ 관리, 사용자 페이지에 공지·FAQ 연결.
7. **마무리** — 반응형(햄버거 메뉴 포함), SEO, 엑셀 다운로드, 404, 배포 설정(gunicorn·nginx).
