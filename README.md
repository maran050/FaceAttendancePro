# FaceAttendancePro (Sigma Ponche)

نظام حضور وانصراف بالبصمة الوجهية مبني بلغة Python وTkinter وOpenCV و`face_recognition` وSQLite وفق مبادئ **Clean Architecture** و**Separation of Concerns** و**SOLID**.

## البنية المعمارية للمشروع

```text
FaceAttendancePro/
├── main.py                       # نقطة تشغيل التطبيق
├── requirements.txt              # الاعتماديات الأساسية
├── attendance.db                 # قاعدة بيانات SQLite (محفوظة كما هي)
├── employee_faces/               # صور عينات وجوه الموظفين
├── logs/                         # ملفات السجل (app.log)
├── assets/                       # الصور والأيقونات
│   ├── images/
│   └── icons/
├── config/
│   ├── __init__.py
│   └── settings.py               # الإعدادات الافتراضية والمسارات والألوان
├── core/
│   ├── __init__.py
│   ├── constants.py              # الثوابت والتعدادات (Roles, Actions, BGR Colors)
│   ├── exceptions.py             # الاستثناءات المخصصة لكل طبقة
│   ├── logger.py                 # إعداد نظام Logging المركزي
│   ├── security.py               # تجزئة والتحقق من كلمات المرور (PBKDF2)
│   └── utils.py                  # دوال مساعدة عامة (التواريخ، تشفير المتجهات)
├── models/
│   ├── __init__.py
│   ├── attendance.py             # نماذج AttendanceRecord وDashboardSummary
│   ├── employee.py               # نماذج Employee وFaceMatch وFrameRecognitionResult
│   └── user.py                   # نماذج User وAuditLogEntry
├── database/
│   ├── __init__.py
│   ├── connection.py             # DatabaseManager (WAL, Transactions, Retry on Lock)
│   ├── initialization.py         # تهيئة الجداول وإنشاء حساب admin الافتراضي
│   └── migrations/
│       ├── __init__.py
│       └── manager.py            # ترحيلات المخطط الآمنة والمتوافقة مع النسخ القديمة
├── repositories/
│   ├── __init__.py
│   ├── base_repository.py
│   ├── employee_repository.py    # استعلامات SQL للموظفين وصور الوجوه
│   ├── attendance_repository.py  # استعلامات SQL للحضور والتقارير
│   ├── user_repository.py        # استعلامات SQL للمستخدمين
│   ├── audit_repository.py       # استعلامات SQL لسجل التدقيق
│   └── settings_repository.py    # استعلامات SQL للإعدادات
├── services/
│   ├── __init__.py
│   ├── auth_service.py           # المصادقة والصلاحيات وسجل التدقيق
│   ├── employee_service.py       # إدارة الموظفين والبحث عنهم
│   ├── attendance_service.py     # تسجيل الحضور/الانصراف والتقارير وتصدير Excel
│   ├── camera_service.py         # إدارة OpenCV VideoCapture بأمان
│   ├── face_recognition_service.py # تسجيل الوجوه والتعرف المتعدد وإدارة الخيوط
│   └── settings_service.py       # إدارة إعدادات التشغيل
├── ui/
│   ├── __init__.py
│   ├── app.py                    # AppContainer (DI) وAttendanceApp
│   ├── styles/
│   │   └── theme.py              # الألوان والخطوط وتنسيق ttk
│   ├── components/
│   │   ├── header.py
│   │   ├── sidebar.py
│   │   └── widgets.py
│   └── pages/
│       ├── login.py
│       ├── dashboard.py
│       ├── employees.py
│       ├── attendance.py
│       ├── face_search.py
│       └── settings.py
└── tests/
    ├── conftest.py
    ├── test_database.py
    ├── test_employees.py
    ├── test_attendance.py
    ├── test_face_recognition.py
    └── test_ui_smoke.py
```

## فصل المسؤوليات

- **Presentation Layer (`ui/`)**: عرض الواجهات والتفاعل مع المستخدم فقط، ولا تحتوي على أي استعلامات SQL أو استدعاءات `cv2`/`face_recognition` مباشرة، ويتم تحديثها من خيط الواجهة الرئيسي عبر `after()`.
- **Business Logic Layer (`services/`)**: منطق العمل مستقل تماماً عن `tkinter` ويمكن اختباره وتشغيله بدون واجهة رسومية.
- **Data Access Layer (`repositories/`)**: جميع استعلامات SQL معزولة هنا وتتعامل مع نماذج `models/`.
- **Database Layer (`database/`)**: إدارة دورة حياة الاتصالات، تفعيل `WAL` و`foreign_keys`، معاملات `BEGIN IMMEDIATE / COMMIT / ROLLBACK`، ومعالجة أخطاء `database is locked`، مع ترحيلات غير هدامة تحافظ على البيانات الحالية.
- **Core & Config (`core/`, `config/`)**: الثوابت، الاستثناءات، التشفير، السجلات، والإعدادات المركزية.

## التشغيل

```bash
python main.py
```

## تشغيل الاختبارات

```bash
pytest -v
# أو مع شاشة افتراضية لتشغيل اختبارات واجهة Tkinter أيضاً:
xvfb-run -a pytest -v
```
