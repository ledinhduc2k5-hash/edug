# EduWatch VNUA

EduWatch is a NiceGUI-based monitoring system for classroom and exam supervision.

## Run

```powershell
cd C:\Users\Admin\Desktop\EduWatch
python app.py
```

Open:

```text
http://127.0.0.1:8081/signin
```

## Demo Accounts

```text
Admin: AD001 / admin123
Giảng viên/Giám thị: GV123 / gv123
Bảo vệ/Kỹ thuật: BV001 / bv123
```

## Structure

```text
EduWatch/
├── data/
│   ├── eduwatch.db
│   ├── avatars/
│   ├── video/
│   └── captures/
├── AI_model/
│   └── yolo_eduwatch.pt
├── src/
│   ├── database_query/
│   ├── ai_core/
│   ├── services/
│   ├── utils/
│   └── app_router.py
├── view/
│   ├── pages/
│   ├── admin/
│   ├── component/
│   ├── dashboard.py
│   ├── profile.py
│   └── settings.py
├── requirement.txt
├── README.md
├── init_db.py
└── app.py
```

## Main Database Tables

- `Users`
- `Buildings`
- `Rooms`
- `Cameras`
- `Violation_Logs`
- `System_Requests`
- `Violation_Types`

## Violation Modes

- `mode = 0`: phòng học
- `mode = 1`: phòng thi

## YOLO Dataset Structure

```text
AI_model/datasets/eduwatch_yolo/
├── images/train
├── images/val
├── labels/train
├── labels/val
└── data.yaml
```

