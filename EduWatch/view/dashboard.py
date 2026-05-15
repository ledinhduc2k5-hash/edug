import csv
import hashlib
import json
import sqlite3
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from nicegui import app, ui


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "eduwatch.db"
REPORT_DIR = DATA_DIR / "reports"
YOLO_DATASET_DIR = BASE_DIR / "AI_model" / "datasets" / "eduwatch_yolo"

ROLE_ADMIN = 0
ROLE_TEACHER = 1
ROLE_GUARD = 2
ROLES = {0: "Admin", 1: "Giảng viên/Giám thị", 2: "Bảo vệ/Kỹ thuật"}

CAMERA_POSITIONS = ["Cửa chính", "Bàn giáo viên", "Cuối lớp", "Cửa phụ", "Toàn cảnh 360/Fish-eye"]
BUILDINGS = ["Giảng đường Nguyễn Đăng", "Giảng đường A", "Giảng đường B", "Giảng đường E", "Tòa nhà trung tâm"]
ROOMS = ["ND.202", "ND.206", "P.101", "A.204", "B.301"]

VIOLATION_TYPES = [
    ("Ăn trong giờ học", 0, "Trung bình"),
    ("Trêu chọc sinh viên/học sinh khác trong giờ học", 0, "Trung bình"),
    ("Vào lớp muộn", 0, "Thấp"),
    ("Phá hoại cơ sở vật chất", 0, "Nghiêm trọng"),
    ("Đeo tai nghe, nghe nhạc trong lớp", 0, "Trung bình"),
    ("Làm việc riêng như vẽ bậy, đọc truyện, lướt mạng", 0, "Trung bình"),
    ("Ngủ gật, nằm gục bàn trong giờ", 0, "Trung bình"),
    ("Làm bài hộ, đổi bài cho nhau", 0, "Nghiêm trọng"),
    ("Sử dụng điện thoại", 0, "Trung bình"),
    ("Không tập trung", 0, "Thấp"),
    ("Mất trật tự", 0, "Trung bình"),
    ("Vô tình làm lộ phao thi", 1, "Nghiêm trọng"),
    ("Hành động lạ dưới gầm bàn", 1, "Nghiêm trọng"),
    ("Ngồi sai vị trí thi", 1, "Nghiêm trọng"),
    ("Cố ý làm hỏng bài thi của người khác", 1, "Nghiêm trọng"),
    ("Viết thêm bài sau khi đã có hiệu lệnh hết giờ", 1, "Nghiêm trọng"),
    ("Chuyền giấy ghi công thức qua khe bàn hoặc dưới sàn", 1, "Nghiêm trọng"),
    ("Gõ bút theo ký hiệu A-B-C-D", 1, "Nghiêm trọng"),
    ("Dùng tai nghe không dây, tai nghe siêu nhỏ, đồng hồ thông minh để nhận trợ giúp từ bên ngoài", 1, "Nghiêm trọng"),
    ("Sử dụng điện thoại", 1, "Nghiêm trọng"),
    ("Trao đổi bài", 1, "Nghiêm trọng"),
    ("Sử dụng tài liệu", 1, "Nghiêm trọng"),
    ("Đi muộn", 1, "Trung bình"),
]

SAMPLE_VIOLATIONS = [
    ("VNUA-2901", "Sử dụng điện thoại", "10:45 AM - 24/05/2024", 0.94, 1),
    ("VNUA-2895", "Trao đổi bài", "09:12 AM - 24/05/2024", 0.82, 1),
    ("VNUA-2882", "Phá hoại cơ sở vật chất", "08:30 AM - 24/05/2024", 0.65, 0),
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for folder in ["avatars", "video", "captures"]:
        (DATA_DIR / folder).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def execute(query: str, params: tuple = ()):
    with connect() as conn:
        conn.execute(query, params)
        conn.commit()


def fetch_all(query: str, params: tuple = ()):
    with connect() as conn:
        return conn.execute(query, params).fetchall()


def fetch_one(query: str, params: tuple = ()):
    with connect() as conn:
        return conn.execute(query, params).fetchone()


def ensure_schema():
    with connect() as conn:
        c = conn.cursor()
        c.execute("PRAGMA foreign_keys = ON")

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_nguoi_dung TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role INTEGER NOT NULL,
                ho_ten TEXT NOT NULL,
                ngay_sinh TEXT,
                gioi_tinh TEXT,
                email TEXT UNIQUE,
                so_dien_thoai TEXT,
                anh_dai_dien TEXT DEFAULT 'data/avatars/default.png',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status INTEGER DEFAULT 1
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Buildings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_toa TEXT UNIQUE NOT NULL,
                is_deleted INTEGER DEFAULT 0
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                building_id INTEGER,
                ten_phong TEXT NOT NULL,
                is_deleted INTEGER DEFAULT 0,
                FOREIGN KEY(building_id) REFERENCES Buildings(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Cameras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id INTEGER,
                vi_tri_goc TEXT NOT NULL,
                video_source TEXT,
                status INTEGER DEFAULT 1,
                FOREIGN KEY(room_id) REFERENCES Rooms(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Violation_Logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id INTEGER,
                loai_vi_pham TEXT NOT NULL,
                thoi_gian DATETIME,
                image_path TEXT,
                confidence REAL,
                is_confirmed INTEGER DEFAULT 0,
                mode INTEGER DEFAULT 0,
                teacher_note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(camera_id) REFERENCES Cameras(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS System_Requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                loai_yeu_cau TEXT,
                noi_dung TEXT,
                trang_thai INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                approved_until TEXT,
                FOREIGN KEY(user_id) REFERENCES Users(id)
            )
            """
        )

        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Violation_Types (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_vi_pham TEXT NOT NULL,
                mode INTEGER NOT NULL,
                muc_do TEXT DEFAULT 'Trung bình',
                is_active INTEGER DEFAULT 1,
                UNIQUE(ten_vi_pham, mode)
            )
            """
        )
        c.execute("CREATE TABLE IF NOT EXISTS Subjects (id INTEGER PRIMARY KEY AUTOINCREMENT, ten_mon TEXT UNIQUE, ma_mon TEXT, khoa_vien TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS Faculties (id INTEGER PRIMARY KEY AUTOINCREMENT, ten_khoa TEXT UNIQUE)")
        c.execute("CREATE TABLE IF NOT EXISTS Classes (id INTEGER PRIMARY KEY AUTOINCREMENT, ten_lop TEXT UNIQUE, faculty_id INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS Students (id INTEGER PRIMARY KEY AUTOINCREMENT, ma_sinh_vien TEXT UNIQUE, ho_ten TEXT, class_id INTEGER, faculty_id INTEGER)")
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS Exam_Schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER,
                room_id INTEGER,
                teacher_id INTEGER,
                exam_date TEXT,
                start_time TEXT,
                end_time TEXT,
                shift_name TEXT,
                schedule_type TEXT DEFAULT 'exam'
            )
            """
        )
        c.execute("CREATE TABLE IF NOT EXISTS Exam_Reports (id INTEGER PRIMARY KEY AUTOINCREMENT, report_code TEXT UNIQUE, schedule_id INTEGER, teacher_id INTEGER, pdf_path TEXT, excel_path TEXT, teacher_notes TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS AI_Models (id INTEGER PRIMARY KEY AUTOINCREMENT, model_name TEXT, model_type TEXT DEFAULT 'YOLO', model_path TEXT, dataset_path TEXT, accuracy REAL, map_score REAL, is_active INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS Training_Jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, job_name TEXT, model_type TEXT DEFAULT 'YOLO', dataset_path TEXT, target_classes TEXT, status TEXT DEFAULT 'Chờ huấn luyện', progress INTEGER DEFAULT 0, loss REAL, accuracy REAL, map_score REAL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS System_Settings (id INTEGER PRIMARY KEY AUTOINCREMENT, setting_key TEXT UNIQUE, setting_value TEXT)")

        def columns(table: str) -> set[str]:
            return {row["name"] for row in c.execute(f"PRAGMA table_info({table})").fetchall()}

        def add_column(table: str, column: str, ddl: str) -> None:
            if column not in columns(table):
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

        add_column("Users", "ma_nguoi_dung", "TEXT")
        add_column("Users", "anh_dai_dien", "TEXT DEFAULT 'data/avatars/default.png'")
        if "ma_giang_vien" in columns("Users"):
            c.execute("UPDATE Users SET ma_nguoi_dung = ma_giang_vien WHERE ma_nguoi_dung IS NULL OR ma_nguoi_dung = ''")
        add_column("Buildings", "is_deleted", "INTEGER DEFAULT 0")
        add_column("Rooms", "building_id", "INTEGER")
        add_column("Rooms", "is_deleted", "INTEGER DEFAULT 0")
        add_column("Cameras", "video_source", "TEXT")
        if "source_url" in columns("Cameras"):
            c.execute("UPDATE Cameras SET video_source = source_url WHERE video_source IS NULL OR video_source = ''")
        add_column("Violation_Logs", "camera_id", "INTEGER")
        add_column("Violation_Logs", "loai_vi_pham", "TEXT")
        add_column("Violation_Logs", "thoi_gian", "DATETIME")
        add_column("Violation_Logs", "image_path", "TEXT")
        add_column("Violation_Logs", "confidence", "REAL")
        add_column("Violation_Logs", "is_confirmed", "INTEGER DEFAULT 0")
        add_column("Violation_Logs", "mode", "INTEGER DEFAULT 0")
        add_column("Violation_Logs", "teacher_note", "TEXT")
        add_column("System_Requests", "approved_until", "TEXT")

        users = [
            ("AD001", hash_password("admin123"), 0, "Admin VNUA", "admin@vnua.edu.vn", "0900000001"),
            ("GV123", hash_password("gv123"), 1, "Nguyễn Văn A", "gv123@vnua.edu.vn", "0900000002"),
            ("BV001", hash_password("bv123"), 2, "Bảo vệ Nguyễn Đăng", "bv001@vnua.edu.vn", "0900000003"),
        ]
        c.executemany(
            """
            INSERT OR IGNORE INTO Users
            (ma_nguoi_dung, password, role, ho_ten, email, so_dien_thoai)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        for building in BUILDINGS:
            if not c.execute("SELECT id FROM Buildings WHERE ten_toa=?", (building,)).fetchone():
                c.execute("INSERT INTO Buildings (ten_toa) VALUES (?)", (building,))

        for building in c.execute("SELECT id, ten_toa FROM Buildings WHERE is_deleted=0").fetchall():
            for room_name in ROOMS[:2]:
                exists = c.execute(
                    "SELECT id FROM Rooms WHERE building_id=? AND ten_phong=?",
                    (building["id"], room_name),
                ).fetchone()
                if not exists:
                    c.execute(
                        "INSERT INTO Rooms (building_id, ten_phong) VALUES (?, ?)",
                        (building["id"], room_name),
                    )
        for room in c.execute("SELECT id, ten_phong FROM Rooms").fetchall():
            for index, pos in enumerate(CAMERA_POSITIONS, start=1):
                source = f"rtsp://vnua.local/{room['ten_phong']}/cam{index}" if index <= 4 else f"data/video/{room['ten_phong']}_360.mp4"
                exists = c.execute(
                    "SELECT id FROM Cameras WHERE room_id=? AND vi_tri_goc=?",
                    (room["id"], pos),
                ).fetchone()
                if not exists:
                    c.execute(
                        "INSERT INTO Cameras (room_id, vi_tri_goc, video_source, status) VALUES (?, ?, ?, ?)",
                        (room["id"], pos, source, 1 if index != 4 else 0),
                    )

        c.executemany(
            "INSERT OR IGNORE INTO Violation_Types (ten_vi_pham, mode, muc_do) VALUES (?, ?, ?)",
            VIOLATION_TYPES,
        )

        first_camera = c.execute("SELECT id FROM Cameras LIMIT 1").fetchone()
        if first_camera:
            for code, name, time_text, confidence, mode in SAMPLE_VIOLATIONS:
                exists = c.execute(
                    "SELECT id FROM Violation_Logs WHERE loai_vi_pham=? AND thoi_gian=?",
                    (name, time_text),
                ).fetchone()
                if not exists:
                    c.execute(
                        """
                        INSERT INTO Violation_Logs
                        (camera_id, loai_vi_pham, thoi_gian, image_path, confidence, is_confirmed, mode)
                        VALUES (?, ?, ?, ?, ?, 0, ?)
                        """,
                        (first_camera["id"], name, time_text, f"data/captures/{code}.jpg", confidence, mode),
                    )

        c.execute(
            """
            INSERT OR IGNORE INTO AI_Models
            (model_name, model_type, model_path, dataset_path, accuracy, map_score, is_active)
            VALUES ('YOLO EduWatch v1', 'YOLO', 'AI_model/yolo_eduwatch.pt', ?, 0.985, 0.921, 1)
            """,
            (str(YOLO_DATASET_DIR),),
        )
        conn.commit()


def role_name(user: dict) -> str:
    return ROLES.get(int(user.get("role", 1)), "Giảng viên/Giám thị")


def default_route_for_role(role: int) -> str:
    if role == ROLE_ADMIN:
        return "/admin"
    if role == ROLE_GUARD:
        return "/security"
    return "/monitoring"


def current_user():
    return app.storage.user.get("current_user")


def require_login(allowed_roles: list[int] | None = None):
    user = current_user()
    if not user:
        ui.notify("Vui lòng đăng nhập để truy cập hệ thống", color="warning")
        ui.navigate.to("/signin")
        return None
    if allowed_roles is not None and int(user.get("role", 1)) not in allowed_roles:
        ui.notify("Tài khoản không có quyền truy cập màn hình này", color="negative")
        ui.navigate.to(default_route_for_role(int(user.get("role", 1))))
        return None
    return user


def add_styles():
    ui.add_head_html("<link href='https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Public+Sans:wght@400;500;600;700;800&display=swap' rel='stylesheet'>")
    ui.add_css(
        """
        :root { --green:#58c573; --dark:#269a4b; --soft:#e6f8ed; --page:#f5f8f6; --line:#e5ece8; --text:#18231e; }
        body { margin:0; background:var(--page); color:var(--text); font-family:'Public Sans',sans-serif; }
        .brand-font { font-family:'Manrope',sans-serif; }
        .app-shell { min-height:100vh; display:grid; grid-template-columns:236px minmax(0,1fr); }
        .side-nav { height:100vh; position:sticky; top:0; display:flex; flex-direction:column; padding:24px 18px; background:#f0fbf5; border-right:1px solid var(--line); }
        .main-panel { min-width:0; padding:24px 28px; }
        .nav-item { min-height:42px; display:flex; align-items:center; gap:11px; padding:0 13px; border-radius:12px; color:#52625a; font-size:13px; font-weight:800; cursor:pointer; }
        .nav-item.active { background:#d6f5e2; color:var(--dark); }
        .soft-card { background:#fff; border:1px solid var(--line); border-radius:18px; box-shadow:0 14px 32px rgba(40,83,55,.06); }
        .metric-card { min-height:116px; padding:20px; background:#fff; border:1px solid var(--line); border-radius:18px; box-shadow:0 14px 28px rgba(41,83,57,.06); }
        .topbar { display:grid; grid-template-columns:minmax(260px,1fr) auto auto; align-items:center; gap:18px; margin-bottom:22px; }
        .search-box { max-width:430px; height:38px; display:flex; align-items:center; gap:10px; padding:0 14px; border-radius:999px; background:#e7ebe9; color:#738079; }
        .camera-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; }
        .camera-tile { position:relative; min-height:230px; overflow:hidden; border-radius:18px; background:linear-gradient(180deg,rgba(0,0,0,.12),rgba(0,0,0,.26)),repeating-linear-gradient(90deg,#9b8050 0 48px,#816945 48px 54px),linear-gradient(#b58f54 0 20%,#d0b06f 20% 52%,#725333 52% 100%); }
        .camera-tile.alt { background:linear-gradient(180deg,rgba(0,0,0,.10),rgba(0,0,0,.18)),linear-gradient(90deg,#d8e0dc 0 34%,#f4f5f2 34% 66%,#c6d0cb 66%); }
        .camera-tile.dark { background:linear-gradient(180deg,rgba(0,0,0,.15),rgba(0,0,0,.45)),linear-gradient(135deg,#221810,#81582f 55%,#291c14); }
        .camera-tile.ink { background:radial-gradient(circle at 42% 42%,rgba(255,255,255,.22),transparent 16%),linear-gradient(135deg,#12211d,#3f5b52); }
        .detect-ok { position:absolute; left:32%; top:22%; width:24%; height:45%; border:2px solid #42d36f; border-radius:6px; }
        .detect-bad { position:absolute; right:14%; top:30%; width:25%; height:34%; border:2px solid #e63838; border-radius:6px; }
        .pill { display:inline-flex; align-items:center; justify-content:center; min-height:30px; padding:0 14px; border-radius:999px; background:#eef3f0; color:#4f5c55; font-size:12px; font-weight:800; }
        .green-pill { background:var(--green); color:#fff; }
        .table-head,.table-row { display:grid; grid-template-columns:.8fr 1.5fr 1.3fr 1fr 1.4fr; gap:14px; align-items:center; }
        .table-head { min-height:50px; padding:0 18px; background:#edf2ef; border-radius:14px 14px 0 0; color:#718079; font-size:11px; font-weight:800; text-transform:uppercase; }
        .table-row { min-height:88px; padding:14px 18px; border-bottom:1px solid #edf2ef; background:#fff; font-size:13px; }
        .thumb { width:64px; height:36px; border-radius:11px; background:radial-gradient(circle,#334941,#050807); }
        .bar-chart { height:230px; display:grid; grid-template-columns:repeat(7,1fr); align-items:end; gap:18px; padding:22px 16px 10px; background:#f0f4f2; border-radius:14px; }
        .bar { border-radius:6px 6px 0 0; background:var(--green); opacity:.88; }
        .donut { width:160px; height:160px; border-radius:50%; display:grid; place-items:center; background:conic-gradient(#256d42 0 45%,#58c573 45% 70%,#dfe9e3 70% 100%); }
        .donut-inner { width:104px; height:104px; border-radius:50%; display:grid; place-items:center; background:#fff; text-align:center; }
        .form-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
        @media(max-width:1000px){ .app-shell{grid-template-columns:1fr}.side-nav{position:static;height:auto}.topbar{grid-template-columns:1fr}.camera-grid,.form-grid{grid-template-columns:1fr} }
        """
    )


def notify_action(message: str):
    ui.notify(message, color="positive")


def logout():
    app.storage.user.clear()
    ui.navigate.to("/signin")


def menu_for_role(role: int):
    if role == ROLE_ADMIN:
        return [
            ("dashboard", "Tổng quan", "/admin", "admin"),
            ("videocam", "Giám sát trực tiếp", "/monitoring", "monitor"),
            ("history", "Nhật ký vi phạm", "/violations", "violations"),
            ("bar_chart", "Thống kê báo cáo", "/reports", "reports"),
            ("manage_accounts", "Quản lý tài khoản", "/accounts", "accounts"),
            ("domain", "Quản lý danh mục", "/catalog", "catalog"),
            ("linked_camera", "Quản lý camera", "/cameras", "cameras"),
            ("model_training", "Huấn luyện AI", "/ai-training", "training"),
            ("approval", "Yêu cầu truy cập", "/access-requests", "access"),
            ("settings", "Cài đặt hệ thống", "/settings", "settings"),
        ]
    if role == ROLE_GUARD:
        return [
            ("security", "Giám sát an ninh", "/security", "security"),
            ("devices", "Trạng thái thiết bị", "/device-status", "devices"),
            ("report_problem", "Báo cáo sự cố", "/incidents", "incidents"),
            ("person", "Hồ sơ cá nhân", "/settings", "settings"),
        ]
    return [
        ("videocam", "Giám sát trực tiếp", "/monitoring", "monitor"),
        ("history", "Nhật ký vi phạm", "/violations", "violations"),
        ("assignment", "Xuất biên bản", "/exam-report", "exam_report"),
        ("event", "Lịch coi thi", "/schedule", "schedule"),
        ("person", "Hồ sơ cá nhân", "/settings", "settings"),
    ]


def sidebar(active: str, user: dict):
    role = int(user.get("role", ROLE_TEACHER))
    with ui.element("aside").classes("side-nav"):
        ui.label("EduWatch VNUA").classes("brand-font text-[18px] font-extrabold text-[#269a4b]")
        ui.label(role_name(user).upper()).classes("text-[9px] font-extrabold text-gray-400 tracking-wider mb-8")
        with ui.column().classes("gap-2"):
            for icon, text, route, key in menu_for_role(role):
                item_class = "nav-item active" if key == active else "nav-item"
                with ui.element("div").classes(item_class).on("click", lambda _, r=route: ui.navigate.to(r)):
                    ui.icon(icon).classes("text-[18px]")
                    ui.label(text)
        with ui.column().classes("mt-auto gap-2"):
            ui.label(user.get("teacher_id") or user.get("ma_nguoi_dung") or "AD001").classes("font-extrabold text-xs")
            ui.label(user.get("full_name", "Admin VNUA")).classes("text-[10px] text-gray-400")
            with ui.element("div").classes("nav-item").on("click", lambda _: logout()):
                ui.icon("logout").classes("text-[18px]")
                ui.label("Đăng xuất")


def topbar(active_tab: str = "Tổng quan"):
    with ui.element("div").classes("topbar"):
        with ui.element("div").classes("search-box"):
            ui.icon("search").classes("text-[18px]")
            ui.label("Tìm kiếm tòa nhà, phòng học...").classes("text-xs")
        with ui.row().classes("items-center gap-6 justify-center"):
            for label in ["Tổng quan", "Phân tích"]:
                ui.label(label).classes("text-sm font-extrabold pb-1 " + ("text-[#269a4b] border-b-2 border-[#58c573]" if label == active_tab else "text-gray-400"))
        with ui.row().classes("items-center gap-3 justify-end"):
            ui.badge("System Online", color="green")
            ui.icon("notifications").classes("text-gray-500")
            ui.icon("settings").classes("text-gray-500")


def page_shell(active: str, allowed_roles: list[int] | None, content_fn):
    ensure_schema()
    user = require_login(allowed_roles)
    if not user:
        return
    add_styles()
    with ui.element("main").classes("app-shell"):
        sidebar(active, user)
        with ui.element("section").classes("main-panel"):
            content_fn(user)


def count_table(table: str) -> int:
    row = fetch_one(f"SELECT COUNT(*) AS total FROM {table}")
    return int(row["total"]) if row else 0


def violation_rows(include_rejected: bool = False):
    where = "" if include_rejected else "WHERE v.is_confirmed != -1"
    return fetch_all(
        f"""
        SELECT v.id, v.loai_vi_pham, v.thoi_gian, v.image_path, v.confidence, v.is_confirmed, v.mode,
               c.vi_tri_goc, r.ten_phong, b.ten_toa
        FROM Violation_Logs v
        LEFT JOIN Cameras c ON c.id = v.camera_id
        LEFT JOIN Rooms r ON r.id = c.room_id
        LEFT JOIN Buildings b ON b.id = r.building_id
        {where}
        ORDER BY v.id DESC
        LIMIT 50
        """
    )


def make_pdf(path: Path, title: str, lines: list[str]):
    content = "\n".join([title, "=" * len(title), *lines])
    path.write_text(content, encoding="utf-8")


def make_xlsx(path: Path, sheet_name: str, headers: list[str], rows: list[list]):
    def col_letter(index: int) -> str:
        result = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            result = chr(65 + remainder) + result
        return result
    all_rows = [headers, *rows]
    sheet_rows = []
    for r, row in enumerate(all_rows, start=1):
        cells = []
        for c, value in enumerate(row, start=1):
            ref = f"{col_letter(c)}{r}"
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>')
        sheet_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    sheet_xml = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    workbook_xml = f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    workbook_rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    content_types = '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook_xml)
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def export_file(kind: str, report_type: str):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    headers = ["ID", "Loại vi phạm", "Tòa nhà", "Phòng", "Camera", "Thời gian", "Độ tin cậy", "Trạng thái", "Mode"]
    rows = []
    for row in violation_rows():
        rows.append([
            row["id"], row["loai_vi_pham"], row["ten_toa"] or "", row["ten_phong"] or "",
            row["vi_tri_goc"] or "", row["thoi_gian"] or "", f"{(row['confidence'] or 0):.0%}",
            row["is_confirmed"], "Phòng thi" if row["mode"] == 1 else "Phòng học",
        ])
    if kind == "pdf":
        path = REPORT_DIR / f"{report_type}_{timestamp}.pdf"
        make_pdf(path, "BIÊN BẢN / BÁO CÁO EDUWATCH", [", ".join(map(str, r)) for r in rows])
    elif kind == "xlsx":
        path = REPORT_DIR / f"{report_type}_{timestamp}.xlsx"
        make_xlsx(path, "EduWatch", headers, rows)
    else:
        path = REPORT_DIR / f"{report_type}_{timestamp}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)
    ui.download(str(path))
    ui.notify(f"Đã tạo file: {path.name}", color="positive")


def approve_violation(row_id: int, name: str):
    with ui.dialog() as dialog, ui.card().classes("w-[520px] p-5"):
        ui.label("Duyệt vi phạm").classes("brand-font text-xl font-extrabold")
        ui.label(name).classes("text-gray-500")
        note = ui.textarea("Ghi chú của giáo viên").props("outlined").classes("w-full")
        def submit():
            execute("UPDATE Violation_Logs SET is_confirmed=1, teacher_note=? WHERE id=?", (note.value or "", row_id))
            dialog.close()
            ui.notify("Đã duyệt, thêm vào biên bản và gửi thông báo cho Admin", color="positive")
        with ui.row().classes("justify-end gap-2"):
            ui.button("Hủy", on_click=dialog.close).props("flat")
            ui.button("Duyệt vi phạm", on_click=submit).classes("bg-[#58c573] text-white")
    dialog.open()


def reject_false_ai(row_id: int):
    execute("UPDATE Violation_Logs SET is_confirmed=-1 WHERE id=?", (row_id,))
    ui.notify("Đã báo sai AI; bản ghi được ẩn khỏi nhật ký chính và giữ để cải thiện AI", color="warning")


def camera_card(index: int, security_mode: bool = False, extra: str = ""):
    with ui.element("div").classes(f"camera-tile {extra}").on("dblclick", lambda _: ui.notify("Focus Mode: phóng to camera để tăng độ phân giải AI")):
        ui.badge(f"Cam {index:02d} - {CAMERA_POSITIONS[index - 1]}", color="black").classes("absolute top-3 left-3")
        ui.badge("LIVE", color="red").classes("absolute top-3 right-3")
        if not security_mode:
            ui.element("div").classes("detect-ok")
            if index == 2:
                ui.element("div").classes("detect-bad")
                ui.badge("Vi phạm 0.89", color="red").classes("absolute right-[14%] top-[24%]")
        with ui.row().classes("absolute bottom-3 left-3 right-3 justify-between text-white text-[10px] font-bold"):
            ui.label("FPS: 30")
            ui.label("Latency: 120ms")


def monitoring_content(security_mode: bool = False):
    topbar()
    with ui.row().classes("items-start justify-between mb-4"):
        with ui.column().classes("gap-1"):
            ui.label("Giám sát trực tiếp" if not security_mode else "Giám sát an ninh").classes("brand-font text-3xl font-extrabold")
            ui.label("Giảng đường Nguyễn Đăng - Phòng ND.202").classes("text-gray-500")
        with ui.row().classes("gap-2"):
            ui.select(BUILDINGS, value="Giảng đường Nguyễn Đăng").props("outlined dense").classes("w-48")
            ui.select(ROOMS, value="ND.202").props("outlined dense").classes("w-32")
            ui.select(["Tất cả góc cam", *CAMERA_POSITIONS], value="Tất cả góc cam").props("outlined dense").classes("w-52")
            ui.button("Chọn nguồn", icon="videocam").classes("bg-[#58c573] text-white")
    with ui.grid(columns=4).classes("gap-5"):
        with ui.element("div").classes("col-span-3"):
            with ui.row().classes("gap-2 mb-4"):
                ui.button("Grid Mode 2x2", icon="grid_view").props("flat").classes("bg-green-50 text-[#269a4b]")
                ui.button("Master View", icon="fullscreen").props("flat")
                ui.button("Xem tất cả", icon="view_module").props("flat")
            with ui.element("div").classes("camera-grid"):
                for index, extra in enumerate(["", "alt", "dark", "ink"], start=1):
                    camera_card(index, security_mode=security_mode, extra=extra)
            with ui.row().classes("items-center justify-between mt-4 soft-card p-4"):
                with ui.row().classes("gap-3"):
                    ui.button("Chụp ảnh", icon="photo_camera", on_click=lambda: notify_action("Đã lưu ảnh bằng chứng mẫu")).props("flat").classes("bg-gray-100 rounded-xl")
                    ui.button("Ghi hình", icon="fiber_manual_record", on_click=lambda: notify_action("Đã bắt đầu ghi clip mẫu")).props("flat").classes("bg-red-50 text-red-600 rounded-xl")
                    ui.button("Click-to-Sync", icon="sync", on_click=lambda: notify_action("Đã đồng bộ các góc camera cùng thời điểm")).props("flat").classes("bg-green-50 text-[#269a4b] rounded-xl")
                with ui.row().classes("items-center gap-3"):
                    ui.label("AI Detection").classes("font-extrabold text-[#269a4b]")
                    ui.switch(value=not security_mode).props("color=green")
        with ui.element("div").classes("soft-card p-4"):
            ui.label("Nhật ký vi phạm mới nhất").classes("font-extrabold mb-4")
            if security_mode:
                ui.label("Chế độ bảo vệ chỉ hiển thị trạng thái an ninh, không hiển thị phân tích hành vi sinh viên.").classes("text-sm text-gray-500")
            else:
                for row in violation_rows()[:2]:
                    with ui.element("div").classes("p-3 rounded-xl bg-gray-50 mb-4"):
                        ui.label(row["vi_tri_goc"] or "Camera").classes("text-[10px] text-gray-400")
                        ui.label(row["loai_vi_pham"]).classes("text-sm font-extrabold text-red-700 mt-1")
                        ui.element("div").classes("thumb my-3")
                        with ui.row().classes("gap-2"):
                            ui.button("Duyệt", on_click=lambda r=row: approve_violation(r["id"], r["loai_vi_pham"])).classes("bg-[#58c573] text-white rounded-lg text-xs flex-1")
                            ui.button("Báo sai AI", on_click=lambda r=row: reject_false_ai(r["id"])).classes("bg-gray-100 text-gray-500 rounded-lg text-xs flex-1")


def show_monitoring():
    page_shell("monitor", [ROLE_ADMIN, ROLE_TEACHER], lambda _: monitoring_content(False))


def show_security():
    def content(_: dict):
        active = fetch_one(
            "SELECT * FROM System_Requests WHERE user_id=? AND loai_yeu_cau='Cấp quyền xem camera' AND trang_thai=1 AND approved_until > ? ORDER BY id DESC LIMIT 1",
            (current_user().get("id"), datetime.now().isoformat(timespec="minutes")),
        )
        if active:
            monitoring_content(True)
        else:
            topbar()
            with ui.element("div").classes("soft-card p-6 max-w-2xl"):
                ui.label("Cần quyền xem camera").classes("brand-font text-2xl font-extrabold")
                ui.label("Bảo vệ/Kỹ thuật cần Admin cấp quyền xem camera trong 1 giờ.").classes("text-gray-500 mt-2")
                building = ui.select(BUILDINGS, value="Giảng đường Nguyễn Đăng", label="Tòa nhà").props("outlined").classes("w-full mt-4")
                room = ui.select(ROOMS, value="ND.202", label="Phòng").props("outlined").classes("w-full mt-3")
                reason = ui.textarea("Lý do xin quyền").props("outlined").classes("w-full mt-3")
                def request_access():
                    execute(
                        "INSERT INTO System_Requests (user_id, loai_yeu_cau, noi_dung) VALUES (?, ?, ?)",
                        (current_user().get("id"), "Cấp quyền xem camera", f"{building.value} - {room.value}: {reason.value or 'Giám sát an ninh'}"),
                    )
                    ui.notify("Đã gửi yêu cầu quyền xem camera tới Admin", color="positive")
                ui.button("Gửi yêu cầu", icon="send", on_click=request_access).classes("bg-[#58c573] text-white mt-4")
    page_shell("security", [ROLE_GUARD], content)


def show_admin_dashboard():
    def content(_: dict):
        topbar()
        ui.label("Dashboard Tổng quan").classes("brand-font text-3xl font-extrabold mb-1")
        ui.label("Toàn bộ chỉ số vi phạm, camera và trạng thái hệ thống EduWatch VNUA.").classes("text-gray-500 mb-5")
        with ui.grid(columns=4).classes("gap-4 mb-5"):
            for label, value, note in [
                ("Tổng vi phạm", count_table("Violation_Logs"), "+12% so với kỳ trước"),
                ("Camera hoạt động", count_table("Cameras"), "Có camera offline"),
                ("Người dùng", count_table("Users"), "Admin/Giảng viên/Bảo vệ"),
                ("Loại vi phạm", count_table("Violation_Types"), "Phòng học và phòng thi"),
            ]:
                with ui.element("div").classes("metric-card"):
                    ui.label(label).classes("text-xs text-gray-500 font-extrabold uppercase")
                    ui.label(str(value)).classes("brand-font text-3xl font-extrabold text-[#269a4b] mt-2")
                    ui.label(note).classes("text-xs text-gray-400 mt-1")
    page_shell("admin", [ROLE_ADMIN], content)


def show_violations():
    def content(_: dict):
        with ui.row().classes("items-start justify-between mb-6"):
            with ui.column().classes("gap-1"):
                ui.label("Nhật ký vi phạm").classes("brand-font text-3xl font-extrabold")
                ui.label("Lọc, xem chi tiết, duyệt, báo sai AI, xóa và xuất dữ liệu vi phạm.").classes("text-gray-500")
            with ui.row().classes("gap-2"):
                ui.button("Xuất CSV", icon="table_view", on_click=lambda: export_file("csv", "nhat_ky_vi_pham")).props("flat").classes("text-[#269a4b]")
                ui.button("Xuất PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "nhat_ky_vi_pham")).props("flat").classes("text-[#269a4b]")
                ui.button("Xuất Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "nhat_ky_vi_pham")).classes("bg-[#58c573] text-white")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.grid(columns=5).classes("gap-4"):
                ui.input("Tìm kiếm").props("outlined dense")
                ui.select(["Hôm nay", "7 ngày qua", "Tháng này", "Học kỳ"], value="Hôm nay", label="Thời gian").props("outlined dense")
                ui.select(BUILDINGS, value="Giảng đường Nguyễn Đăng", label="Tòa nhà").props("outlined dense")
                ui.select(ROOMS, value="ND.202", label="Phòng").props("outlined dense")
                ui.select(["Tất cả", *[v[0] for v in VIOLATION_TYPES]], value="Tất cả", label="Loại vi phạm").props("outlined dense")
        with ui.element("div").classes("soft-card overflow-hidden"):
            with ui.element("div").classes("table-head"):
                for text in ["ID", "Thông tin vi phạm", "Thời gian & vị trí", "Bằng chứng", "Xác nhận"]:
                    ui.label(text)
            for row in violation_rows():
                with ui.element("div").classes("table-row"):
                    ui.label(str(row["id"])).classes("font-mono text-xs text-gray-500")
                    with ui.column().classes("gap-1"):
                        ui.label(row["loai_vi_pham"]).classes("font-extrabold")
                        ui.label("Phòng thi" if row["mode"] == 1 else "Phòng học").classes("text-xs text-gray-500")
                    with ui.column().classes("gap-1"):
                        ui.label(row["thoi_gian"] or "").classes("font-bold")
                        ui.label(f"{row['ten_toa'] or ''} - {row['ten_phong'] or ''}").classes("text-xs text-gray-500")
                    with ui.row().classes("items-center gap-3"):
                        ui.element("div").classes("thumb")
                        ui.label(f"{(row['confidence'] or 0):.0%}").classes("text-xs text-[#269a4b] font-bold")
                    with ui.row().classes("gap-2"):
                        ui.button("Duyệt", on_click=lambda r=row: approve_violation(r["id"], r["loai_vi_pham"])).props("flat dense").classes("bg-green-50 text-[#269a4b]")
                        ui.button("Báo sai", on_click=lambda r=row: reject_false_ai(r["id"])).props("flat dense").classes("bg-red-50 text-red-600")
    page_shell("violations", [ROLE_ADMIN, ROLE_TEACHER], content)


def show_reports():
    def content(_: dict):
        topbar("Phân tích")
        with ui.row().classes("items-start justify-between mb-6"):
            ui.label("Thống kê báo cáo").classes("brand-font text-3xl font-extrabold")
            with ui.row().classes("gap-2"):
                ui.button("Xuất PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "bao_cao_thong_ke")).classes("bg-[#58c573] text-white")
                ui.button("Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "bao_cao_thong_ke")).props("outline")
        with ui.grid(columns=4).classes("gap-4 mb-5"):
            for label, value, note in [
                ("Tổng số vi phạm", count_table("Violation_Logs"), "+12% so với kỳ trước"),
                ("Vi phạm phổ biến", "Sử dụng điện thoại", "42% tổng số trường hợp"),
                ("Độ chính xác hệ thống", "98.5%", "Đã qua kiểm định"),
                ("Thời gian giám sát", "3.5k giờ", "Camera hoạt động 96%"),
            ]:
                with ui.element("div").classes("metric-card"):
                    ui.label(label).classes("text-xs text-gray-500 font-extrabold uppercase")
                    ui.label(str(value)).classes("brand-font text-2xl font-extrabold text-[#269a4b] mt-2")
                    ui.label(note).classes("text-xs text-gray-400 mt-1")
        with ui.element("div").classes("soft-card p-5"):
            ui.label("Xu hướng vi phạm theo thời gian").classes("font-extrabold mb-4")
            with ui.element("div").classes("bar-chart"):
                for value in [56, 72, 61, 78, 64, 83, 37]:
                    ui.element("div").classes("bar").style(f"height:{value}%")
    page_shell("reports", [ROLE_ADMIN], content)


def show_accounts():
    def content(_: dict):
        ui.label("Quản lý tài khoản").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.element("div").classes("form-grid"):
                ui.input("Mã người dùng").props("outlined")
                ui.input("Họ tên").props("outlined")
                ui.select(["Admin", "Giảng viên/Giám thị", "Bảo vệ"], value="Giảng viên/Giám thị", label="Vai trò").props("outlined")
                ui.input("Email").props("outlined")
            ui.button("Thêm tài khoản", icon="person_add", on_click=lambda: notify_action("Đã thêm tài khoản mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("accounts", [ROLE_ADMIN], content)


def show_catalog():
    def content(_: dict):
        ui.label("Quản lý danh mục").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Tòa nhà / phòng học").classes("font-extrabold mb-4")
                ui.input("Tên tòa nhà", value="Giảng đường Nguyễn Đăng").props("outlined")
                ui.input("Tên phòng", value="ND.202").props("outlined").classes("mt-3")
                ui.button("Lưu danh mục", on_click=lambda: notify_action("Đã lưu danh mục mẫu")).classes("bg-[#58c573] text-white mt-4")
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Loại vi phạm").classes("font-extrabold mb-4")
                ui.select(["Phòng học", "Phòng thi"], value="Phòng học", label="Chế độ").props("outlined")
                ui.input("Tên vi phạm").props("outlined").classes("mt-3")
                ui.button("Thêm loại vi phạm", on_click=lambda: notify_action("Đã thêm loại vi phạm mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("catalog", [ROLE_ADMIN], content)


def show_cameras():
    def content(_: dict):
        ui.label("Quản lý camera").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.element("div").classes("soft-card p-5 mb-5"):
            with ui.element("div").classes("form-grid"):
                ui.select(BUILDINGS, value="Giảng đường Nguyễn Đăng", label="Tòa nhà").props("outlined")
                ui.select(ROOMS, value="ND.202", label="Phòng").props("outlined")
                ui.select(CAMERA_POSITIONS, value=CAMERA_POSITIONS[0], label="Vị trí góc").props("outlined")
                ui.input("Nguồn video", value="rtsp://vnua.local/ND.202/cam01").props("outlined")
            ui.button("Lưu cấu hình", icon="save", on_click=lambda: notify_action("Đã lưu camera mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("cameras", [ROLE_ADMIN], content)


def show_ai_training():
    def content(_: dict):
        ui.label("Huấn luyện AI").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.label("Dataset YOLO").classes("font-extrabold mb-4")
                ui.label(str(YOLO_DATASET_DIR)).classes("text-xs text-gray-500 break-all")
                for subdir in ["images/train", "images/val", "labels/train", "labels/val", "data.yaml"]:
                    ui.label(subdir).classes("pill mt-2")
                ui.upload(label="Upload dataset/model", auto_upload=True, on_upload=lambda e: ui.notify(f"Đã nhận file: {e.name}")).classes("w-full mt-4")
            with ui.element("div").classes("soft-card p-5"):
                ui.input("Tên phiên", value="YOLO EduWatch v2").props("outlined")
                ui.select([v[0] for v in VIOLATION_TYPES], multiple=True, value=[VIOLATION_TYPES[0][0]], label="Lớp nhận diện").props("outlined").classes("mt-3")
                ui.button("Bắt đầu huấn luyện", icon="play_arrow", on_click=lambda: notify_action("Đã tạo job huấn luyện mẫu")).classes("bg-[#58c573] text-white mt-4")
    page_shell("training", [ROLE_ADMIN], content)


def show_access_requests():
    def content(_: dict):
        ui.label("Yêu cầu phê duyệt").classes("brand-font text-3xl font-extrabold mb-2")
        requests = fetch_all("SELECT * FROM System_Requests ORDER BY created_at DESC LIMIT 20")
        for req in requests:
            with ui.row().classes("soft-card p-4 items-center justify-between mb-3"):
                ui.label(req["loai_yeu_cau"] or "Yêu cầu").classes("font-extrabold")
                ui.label(req["noi_dung"] or "").classes("text-gray-500")
                ui.badge(["Chờ xét duyệt", "Đã chấp nhận", "Bị từ chối", "Đang xử lý"][req["trang_thai"]], color="orange" if req["trang_thai"] == 0 else "green")
                def approve(rid=req["id"]):
                    until = (datetime.now() + timedelta(hours=1)).isoformat(timespec="minutes")
                    execute("UPDATE System_Requests SET trang_thai=1, approved_until=? WHERE id=?", (until, rid))
                    notify_action("Đã duyệt yêu cầu")
                ui.button("Duyệt", on_click=approve).classes("bg-[#58c573] text-white")
    page_shell("access", [ROLE_ADMIN], content)


def show_device_status():
    def content(_: dict):
        ui.label("Trạng thái thiết bị").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.grid(columns=3).classes("gap-4"):
            for name, state, color in [("Camera ND.202 Cửa phụ", "Mất kết nối", "red"), ("Hệ thống đèn ND.202", "Bật", "green"), ("Khóa cửa ND.202", "Mở", "orange")]:
                with ui.element("div").classes("metric-card"):
                    ui.label(name).classes("font-extrabold")
                    ui.badge(state, color=color).classes("mt-3")
    page_shell("devices", [ROLE_GUARD], content)


def show_incidents():
    def content(_: dict):
        ui.label("Báo cáo sự cố").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.element("div").classes("soft-card p-5 max-w-3xl"):
            building = ui.select(BUILDINGS, value="Giảng đường Nguyễn Đăng", label="Tòa nhà").props("outlined").classes("w-full")
            room = ui.select(ROOMS, value="ND.202", label="Phòng").props("outlined").classes("w-full mt-3")
            issue = ui.select(["Camera offline", "Mất tín hiệu RTSP", "Thiết bị bị tác động", "Đèn/quạt lỗi", "Khác"], value="Camera offline", label="Loại sự cố").props("outlined").classes("w-full mt-3")
            desc = ui.textarea("Mô tả sự cố").props("outlined").classes("w-full mt-3")
            def submit():
                execute("INSERT INTO System_Requests (user_id, loai_yeu_cau, noi_dung, trang_thai) VALUES (?, ?, ?, 0)", (current_user().get("id"), "Báo cáo sự cố", f"{building.value} - {room.value} - {issue.value}: {desc.value or ''}"))
                notify_action("Đã gửi báo cáo sự cố cho Admin")
            ui.button("Gửi báo cáo", icon="send", on_click=submit).classes("bg-[#58c573] text-white mt-4")
    page_shell("incidents", [ROLE_GUARD], content)


def show_exam_report():
    def content(_: dict):
        ui.label("Xuất biên bản ca thi").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.element("div").classes("soft-card p-5"):
            ui.input("Môn thi", value="Tin học đại cương").props("outlined")
            ui.input("Phòng thi", value="Giảng đường Nguyễn Đăng - ND.202").props("outlined").classes("mt-3")
            ui.textarea("Ghi chú giáo viên", value="Danh sách vi phạm do giáo viên ghi nhận và xác nhận trong ca thi.").props("outlined").classes("mt-3 w-full")
            with ui.row().classes("gap-3 mt-4"):
                ui.button("Xuất biên bản PDF", icon="picture_as_pdf", on_click=lambda: export_file("pdf", "bien_ban_ca_thi")).classes("bg-[#58c573] text-white")
                ui.button("Xuất Excel", icon="grid_on", on_click=lambda: export_file("xlsx", "bien_ban_ca_thi")).props("outline")
    page_shell("exam_report", [ROLE_TEACHER], content)


def show_schedule():
    def content(_: dict):
        ui.label("Lịch coi thi").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.element("div").classes("soft-card p-5"):
            for subject, room, time in [("Tin học đại cương", "ND.202", "09:30-11:30"), ("Kinh tế học", "A.101", "14:00-16:00")]:
                with ui.row().classes("items-center justify-between p-3 border-b border-gray-100"):
                    ui.label(subject).classes("font-extrabold")
                    ui.label(room).classes("font-mono")
                    ui.label(time).classes("text-gray-500")
                    ui.button("Vào giám sát", on_click=lambda: ui.navigate.to("/monitoring")).classes("bg-[#58c573] text-white")
    page_shell("schedule", [ROLE_TEACHER], content)


def show_settings():
    def content(user: dict):
        topbar()
        ui.label("Cài đặt / Hồ sơ").classes("brand-font text-3xl font-extrabold mb-2")
        with ui.grid(columns=2).classes("gap-5"):
            with ui.element("div").classes("soft-card p-5"):
                ui.input("Mã tài khoản", value=user.get("teacher_id") or user.get("ma_nguoi_dung") or "").props("outlined readonly")
                ui.input("Họ tên", value=user.get("full_name", "")).props("outlined readonly").classes("mt-3")
                ui.input("Vai trò", value=role_name(user)).props("outlined readonly").classes("mt-3")
    page_shell("settings", None, content)
