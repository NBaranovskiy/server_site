

import sqlite3
from config import DB_NAME

def get_conn():
    # timeout=20 говорит базе подождать, если она занята, а не выкидывать ошибку
    conn = sqlite3.connect(DB_NAME, timeout=20.0)
    # Включаем режим WAL (Write-Ahead Logging) для параллельного чтения и записи
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

# ... дальше идет def _ensure_column и остальной код db.py, его не трогаем

def _ensure_column(c, table_name, column_name, definition):
    c.execute(f"PRAGMA table_info({table_name})")
    cols = [row[1] for row in c.fetchall()]
    if column_name not in cols:
        c.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")

def init_db():
    conn = get_conn()
    c = conn.cursor()

    # Таблица устройств
    c.execute("""
    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        period INTEGER,
        script_version TEXT,
        sort_order INTEGER DEFAULT 0,
        work_by_schedule INTEGER DEFAULT 1,
        user_work_scheme INTEGER DEFAULT 0,
        use_formula INTEGER DEFAULT 0,
        operator_can_schedule INTEGER DEFAULT 1,
        status_strategy TEXT DEFAULT 'max',
        schedule_mode TEXT DEFAULT 'always',
        timezone TEXT DEFAULT 'Europe/Moscow'
    )
    """)

    # Таблица каналов
    c.execute("""
    CREATE TABLE IF NOT EXISTS channels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER,
        name TEXT,
        unit TEXT,
        color TEXT,
        measure TEXT,
        measure_time_sec INTEGER,
        multiplier REAL DEFAULT 1,
        max_y REAL DEFAULT 1,
        target_value REAL DEFAULT 1,
        height INTEGER DEFAULT 150
    )
    """)

    # Таблица данных
    c.execute("""
    CREATE TABLE IF NOT EXISTS data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER,
        channel_id INTEGER,
        value INTEGER,
        time INTEGER
    )
    """)

    # Таблица статусов
    c.execute("""
    CREATE TABLE IF NOT EXISTS statuses (
        id INTEGER PRIMARY KEY,
        name TEXT,
        color TEXT
    )
    """)

    # Таблица лога статусов
    c.execute("""
    CREATE TABLE IF NOT EXISTS status_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER,
        status_id INTEGER,
        start_time INTEGER,
        end_time INTEGER
    )
    """)

    # НОВАЯ ТАБЛИЦА: расписания работы
    c.execute("""
    CREATE TABLE IF NOT EXISTS work_schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER NOT NULL,
        day_of_week INTEGER,
        date TEXT,
        start_time TEXT,
        end_time TEXT,
        is_active INTEGER DEFAULT 1,
        FOREIGN KEY (device_id) REFERENCES devices (id) ON DELETE CASCADE
    )
    """)

    # НОВАЯ ТАБЛИЦА: формулы для каналов
    c.execute("""
    CREATE TABLE IF NOT EXISTS channel_formulas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel_id INTEGER NOT NULL,
        formula_type TEXT DEFAULT 'linear',
        coefficient_a REAL DEFAULT 1,
        coefficient_b REAL DEFAULT 0,
        expression TEXT,
        FOREIGN KEY (channel_id) REFERENCES channels (id) ON DELETE CASCADE
    )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS system_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER,
            uptime INTEGER,
            cpu_temp REAL,
            v_ram REAL,
            version TEXT,
            time INTEGER
        )
        """)

    # Статусы
    c.execute("INSERT OR IGNORE INTO statuses VALUES (1,'Работа','green')")
    c.execute("INSERT OR IGNORE INTO statuses VALUES (2,'Простой','red')")
    c.execute("INSERT OR IGNORE INTO statuses VALUES (3,'Наладка','orange')")

    # Миграции
    _ensure_column(c, "devices", "script_version", "TEXT")
    _ensure_column(c, "devices", "sort_order", "INTEGER DEFAULT 0")
    _ensure_column(c, "devices", "work_by_schedule", "INTEGER DEFAULT 1")
    _ensure_column(c, "devices", "user_work_scheme", "INTEGER DEFAULT 0")
    _ensure_column(c, "devices", "use_formula", "INTEGER DEFAULT 0")
    _ensure_column(c, "devices", "operator_can_schedule", "INTEGER DEFAULT 1")
    _ensure_column(c, "devices", "status_strategy", "TEXT DEFAULT 'max'")
    _ensure_column(c, "devices", "schedule_mode", "TEXT DEFAULT 'always'")
    _ensure_column(c, "devices", "timezone", "TEXT DEFAULT 'Europe/Moscow'")

    _ensure_column(c, "channels", "measure", "TEXT")
    _ensure_column(c, "channels", "measure_time_sec", "INTEGER")
    _ensure_column(c, "channels", "multiplier", "REAL DEFAULT 1")
    _ensure_column(c, "channels", "max_y", "REAL DEFAULT 1")
    _ensure_column(c, "channels", "target_value", "REAL DEFAULT 1")
    _ensure_column(c, "channels", "height", "INTEGER DEFAULT 150")
    _ensure_column(c, "data", "channel_id", "INTEGER")

    conn.commit()
    conn.close()
    print("✅ База данных инициализирована")