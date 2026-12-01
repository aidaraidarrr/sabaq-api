import os
import time
import hmac
import hashlib
import sqlite3
import secrets
import base64

from fastapi import FastAPI, HTTPException, Header, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ADMIN_LOGIN = os.getenv("ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
SECRET = os.getenv("SECRET_KEY", "change-me-please")

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.getenv("DB_PATH", os.path.join(BASE, "sabaq.db"))

app = FastAPI(title="Сабақ кестесі")


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with db() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            grp TEXT,
            room TEXT,
            teacher TEXT,
            day INTEGER,
            start TEXT,
            end TEXT,
            color TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            login TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TEXT
        )
        """)

        columns = [
            r["name"] for r in
            c.execute("PRAGMA table_info(users)").fetchall()
        ]

        if "created_at" not in columns:
            c.execute("ALTER TABLE users ADD COLUMN created_at TEXT")

        c.execute("""
        UPDATE users
        SET created_at = CURRENT_TIMESTAMP
        WHERE created_at IS NULL
        """)

        if c.execute("SELECT COUNT(*) FROM lessons").fetchone()[0] == 0:
            demo = [
                ("Математика", "ИС-21", "305", "Әлиев А.", 0, "09:00", "10:30", "#0b7a75"),
                ("Бағдарламалау", "ИС-21", "214", "Нұрбекова С.", 0, "11:00", "12:30", "#3b5bdb"),
                ("Ағылшын тілі", "ИС-21", "118", "Смит Дж.", 2, "09:00", "10:30", "#c2410c"),
                ("Дерекқорлар", "ИС-22", "220", "Қасымов Е.", 1, "10:00", "11:30", "#7c3aed"),
                ("Физика", "ИС-22", "401", "Омарова Г.", 3, "13:00", "14:30", "#b45309")
            ]

            c.executemany("""
            INSERT INTO lessons
            (subject, grp, room, teacher, day, start, end, color)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, demo)


init()


class Register(BaseModel):
    fullname: str = Field(min_length=2, max_length=100)
    login: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=8, max_length=100)


class Login(BaseModel):
    login: str
    password: str


class Lesson(BaseModel):
    subject: str = Field(min_length=1, max_length=60)
    group: str = Field(min_length=1, max_length=20)
    room: str = Field(default="", max_length=20)
    teacher: str = Field(default="", max_length=60)
    day: int = Field(ge=0, le=6)
    start: str = Field(pattern=r"^\d\d:\d\d$")
    end: str = Field(pattern=r"^\d\d:\d\d$")
    color: str = Field(
        default="#0b7a75",
        pattern=r"^#[0-9a-fA-F]{6}$"
    )


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8, max_length=100)


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()


def make_token(uid, role):
    exp = str(int(time.time()) + 8 * 3600)
    payload = f"{uid}:{role}:{exp}"

    encoded = base64.urlsafe_b64encode(
        payload.encode()
    ).decode().rstrip("=")

    sig = hmac.new(
        SECRET.encode(),
        encoded.encode(),
        hashlib.sha256
    ).hexdigest()

    return encoded + "." + sig


def valid(token):
    try:
        encoded, sig = token.split(".")

        expected = hmac.new(
            SECRET.encode(),
            encoded.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(sig, expected):
            return None

        decoded = base64.urlsafe_b64decode(
            encoded + "=" * (-len(encoded) % 4)
        ).decode()

        uid, role, exp = decoded.split(":")

        if int(exp) <= time.time():
            return None

        if role not in ("admin", "student"):
            return None

        return {"uid": int(uid), "role": role}

    except Exception:
        return None


def current_user(authorization):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Жүйеге кіру керек")

    user = valid(authorization[7:])

    if not user:
        raise HTTPException(401, "Қайта кіріңіз")

    return user


def need_admin(authorization):
    user = current_user(authorization)

    if user["role"] != "admin":
        raise HTTPException(403, "Тек әкімшіге арналған")


def row(r):
    return {
        "id": r["id"],
        "subject": r["subject"],
        "group": r["grp"],
        "room": r["room"],
        "teacher": r["teacher"],
        "day": r["day"],
        "start": r["start"],
        "end": r["end"],
        "color": r["color"]
    }


def check_time(d):
    if d.end <= d.start:
        raise HTTPException(
            422,
            "Аяқталу уақыты басталу уақытынан кейін болуы керек"
        )


@app.post("/api/register")
def register(d: Register):
    fullname = d.fullname.strip()
    username = d.login.strip().lower()

    if not fullname or not username:
        raise HTTPException(400, "Барлық өрісті толтырыңыз")

    salt = secrets.token_hex(16)
    hashed = password_hash(d.password, salt)

    try:
        with db() as c:
            cur = c.execute("""
            INSERT INTO users
            (fullname, login, password_hash, salt, created_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (fullname, username, hashed, salt))

            uid = cur.lastrowid

    except sqlite3.IntegrityError:
        raise HTTPException(409, "Бұл логин бұрын тіркелген")

    return {
        "token": make_token(uid, "student"),
        "role": "student"
    }


@app.post("/api/login")
def login(d: Login):
    if (
        hmac.compare_digest(d.login, ADMIN_LOGIN)
        and hmac.compare_digest(d.password, ADMIN_PASSWORD)
    ):
        return {
            "token": make_token(0, "admin"),
            "role": "admin"
        }

    with db() as c:
        user = c.execute(
            "SELECT * FROM users WHERE login = ?",
            (d.login.strip().lower(),)
        ).fetchone()

    if not user:
        raise HTTPException(401, "Логин немесе құпиясөз қате")

    hashed = password_hash(d.password, user["salt"])

    if not hmac.compare_digest(hashed, user["password_hash"]):
        raise HTTPException(401, "Логин немесе құпиясөз қате")

    return {
        "token": make_token(user["id"], "student"),
        "role": "student"
    }


@app.get("/api/lessons")
def list_lessons():
    with db() as c:
        lessons = c.execute(
            "SELECT * FROM lessons ORDER BY day, start"
        ).fetchall()

    return [row(r) for r in lessons]


@app.post("/api/lessons")
def add_lesson(
    d: Lesson,
    authorization: str = Header(default="")
):
    need_admin(authorization)
    check_time(d)

    with db() as c:
        cur = c.execute("""
        INSERT INTO lessons
        (subject, grp, room, teacher, day, start, end, color)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            d.subject, d.group, d.room, d.teacher,
            d.day, d.start, d.end, d.color
        ))

        result = c.execute(
            "SELECT * FROM lessons WHERE id = ?",
            (cur.lastrowid,)
        ).fetchone()

    return row(result)


@app.put("/api/lessons/{lid}")
def edit_lesson(
    lid: int,
    d: Lesson,
    authorization: str = Header(default="")
):
    need_admin(authorization)
    check_time(d)

    with db() as c:
        cur = c.execute("""
        UPDATE lessons
        SET subject=?, grp=?, room=?, teacher=?,
            day=?, start=?, end=?, color=?
        WHERE id=?
        """, (
            d.subject, d.group, d.room, d.teacher,
            d.day, d.start, d.end, d.color, lid
        ))

        if cur.rowcount == 0:
            raise HTTPException(404, "Сабақ табылмады")

        result = c.execute(
            "SELECT * FROM lessons WHERE id=?",
            (lid,)
        ).fetchone()

    return row(result)


@app.delete("/api/lessons/{lid}")
def delete_lesson(
    lid: int,
    authorization: str = Header(default="")
):
    need_admin(authorization)

    with db() as c:
        cur = c.execute(
            "DELETE FROM lessons WHERE id=?",
            (lid,)
        )

        if cur.rowcount == 0:
            raise HTTPException(404, "Сабақ табылмады")

    return Response(status_code=204)


@app.get("/api/admin/students")
def get_students(authorization: str = Header(default="")):
    need_admin(authorization)

    with db() as c:
        students = c.execute("""
        SELECT id, fullname, login, created_at
        FROM users
        ORDER BY id DESC
        """).fetchall()

    return {
        "total": len(students),
        "students": [
            {
                "id": s["id"],
                "fullname": s["fullname"],
                "login": s["login"],
                "created_at": s["created_at"]
            }
            for s in students
        ]
    }


@app.put("/api/admin/students/{uid}/password")
def reset_student_password(
    uid: int,
    d: PasswordReset,
    authorization: str = Header(default="")
):
    need_admin(authorization)

    salt = secrets.token_hex(16)
    hashed = password_hash(d.new_password, salt)

    with db() as c:
        cur = c.execute("""
        UPDATE users
        SET password_hash=?, salt=?
        WHERE id=?
        """, (hashed, salt, uid))

        if cur.rowcount == 0:
            raise HTTPException(404, "Студент табылмады")

    return {"message": "Құпиясөз жаңартылды"}


app.mount(
    "/",
    StaticFiles(
        directory=os.path.join(BASE, "static"),
        html=True
    ),
    name="static"
)
