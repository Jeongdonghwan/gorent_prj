-- 고렌트카 DB 구조. `flask init-db` 가 이 파일을 실행한다. 여러 번 돌려도 안전하다.

CREATE TABLE IF NOT EXISTS admins (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cars (
  id INT AUTO_INCREMENT PRIMARY KEY,
  plate_no VARCHAR(20) NOT NULL UNIQUE,
  name VARCHAR(100) NOT NULL,
  `class` ENUM('경차소형','준중형중형','SUVRV','수입차') NOT NULL,
  year VARCHAR(10) NOT NULL DEFAULT '',
  fuel VARCHAR(20) NOT NULL DEFAULT '',
  seats VARCHAR(10) NOT NULL DEFAULT '',
  gear VARCHAR(10) NOT NULL DEFAULT '',
  options VARCHAR(255) NOT NULL DEFAULT '',
  description TEXT,
  daily_price INT NULL,
  status ENUM('대여가능','대여중','정비중') NOT NULL DEFAULT '대여가능',
  is_visible TINYINT(1) NOT NULL DEFAULT 1,
  allow_accident TINYINT(1) NOT NULL DEFAULT 1,
  allow_long_term TINYINT(1) NOT NULL DEFAULT 0,
  memo TEXT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS car_photos (
  id INT AUTO_INCREMENT PRIMARY KEY,
  car_id INT NOT NULL,
  kind ENUM('대표','외관','측면','실내','트렁크') NOT NULL,
  path VARCHAR(255) NOT NULL,
  UNIQUE KEY uq_car_kind (car_id, kind),
  FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE
) DEFAULT CHARSET=utf8mb4;

-- wish_car: 고객이 차량 상세에서 "이 차량으로 예약하기"로 들어왔을 때의 희망 차량 이름(초안에 없던 칸).
CREATE TABLE IF NOT EXISTS bookings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  booking_no VARCHAR(20) NOT NULL,
  name VARCHAR(50) NOT NULL,
  phone VARCHAR(20) NOT NULL,
  kind ENUM('사고대차','단기렌트','장기렌트') NOT NULL,
  car_class ENUM('경차소형','준중형중형','SUVRV','수입차') NULL,
  wish_car VARCHAR(100) NOT NULL DEFAULT '',
  car_id INT NULL,
  start_date DATE NULL,
  end_date DATE NULL,
  place VARCHAR(255) NOT NULL DEFAULT '',
  insurer VARCHAR(100) NOT NULL DEFAULT '',
  insurance_no VARCHAR(100) NOT NULL DEFAULT '',
  memo TEXT,
  status ENUM('접수대기','배차확정','대여중','반납완료','취소') NOT NULL DEFAULT '접수대기',
  source ENUM('홈페이지','관리자등록') NOT NULL DEFAULT '홈페이지',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_booking_no (booking_no),
  KEY ix_created (created_at),
  FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE SET NULL
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS inquiries (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(50) NOT NULL,
  phone VARCHAR(20) NOT NULL,
  kind ENUM('사고대차','단기렌트','장기렌트','기타') NOT NULL,
  source ENUM('사고대차 상담','장기렌트 견적','1:1 문의') NOT NULL,
  content TEXT,
  extra TEXT,
  status ENUM('신규','답변완료') NOT NULL DEFAULT '신규',
  booking_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_created (created_at)
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  target_type ENUM('booking','inquiry') NOT NULL,
  target_id INT NOT NULL,
  admin_id INT NULL,
  content TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_target (target_type, target_id)
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS notices (
  id INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(200) NOT NULL,
  body TEXT,
  is_pinned TINYINT(1) NOT NULL DEFAULT 0,
  is_visible TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS faqs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  category VARCHAR(20) NOT NULL,
  position VARCHAR(30) NOT NULL,
  question VARCHAR(255) NOT NULL,
  answer TEXT,
  sort_order INT NOT NULL DEFAULT 1
) DEFAULT CHARSET=utf8mb4;
