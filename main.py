import os, time, hmac, hashlib, sqlite3
from fastapi import FastAPI, HTTPException, Header, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ADMIN_LOGIN = os.getenv("ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")  # ӨЗГЕРТІҢІЗ!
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
        c.execute("""CREATE TABLE IF NOT EXISTS lessons(
            id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, grp TEXT,
            room TEXT, teacher TEXT, day INTEGER, start TEXT, end TEXT, color TEXT)""")
        if c.execute("SELECT COUNT(*) FROM lessons").fetchone()[0] == 0:
            demo = [
                ("Математика", "ИС-21", "305", "Әлиев А.", 0, "09:00", "10:30", "#0b7a75"),
                ("Бағдарламалау", "ИС-21", "214", "Нұрбекова С.", 0, "11:00", "12:30", "#3b5bdb"),
                ("Ағылшын тілі", "ИС-21", "118", "Смит Дж.", 2, "09:00", "10:30", "#c2410c"),
                ("Дерекқорлар", "ИС-22", "220", "Қасымов Е.", 1, "10:00", "11:30", "#7c3aed"),
                ("Физика", "ИС-22", "401", "Омарова Г.", 3, "13:00", "14:30", "#b45309"),
            ]
            c.executemany("INSERT INTO lessons(subject,grp,room,teacher,day,start,end,color) VALUES(?,?,?,?,?,?,?,?)", demo)


init()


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
    color: str = Field(default="#0b7a75", pattern=r"^#[0-9a-fA-F]{6}$")


def sign(exp: str) -> str:
    return hmac.new(SECRET.encode(), exp.encode(), hashlib.sha256).hexdigest()


def make_token() -> str:
    exp = str(int(time.time()) + 8 * 3600)
    return exp + "." + sign(exp)


def valid(token: str) -> bool:
    try:
        exp, sig = token.split(".")
        return hmac.compare_digest(sig, sign(exp)) and int(exp) > time.time()
    except Exception:
        return False


def need_admin(authorization: str):
    if not authorization.startswith("Bearer ") or not valid(authorization[7:]):
        raise HTTPException(401, "Кіру керек. Әкімші ретінде кіріңіз.")


def row(r):
    return {"id": r["id"], "subject": r["subject"], "group": r["grp"], "room": r["room"],
            "teacher": r["teacher"], "day": r["day"], "start": r["start"], "end": r["end"], "color": r["color"]}


def check_time(d: Lesson):
    if d.end <= d.start:
        raise HTTPException(422, "Аяқталу уақыты басталудан кейін болуы керек.")


@app.post("/api/login")
def login(d: Login):
    ok = hmac.compare_digest(d.login.encode(), ADMIN_LOGIN.encode()) and \
         hmac.compare_digest(d.password.encode(), ADMIN_PASSWORD.encode())
    if not ok:
        raise HTTPException(401, "Логин немесе құпия сөз қате")
    return {"token": make_token()}


@app.get("/api/lessons")
def list_lessons():
    with db() as c:
        return [row(r) for r in c.execute("SELECT * FROM lessons ORDER BY day,start")]


@app.post("/api/lessons")
def add_lesson(d: Lesson, authorization: str = Header(default="")):
    need_admin(authorization)
    check_time(d)
    with db() as c:
        cur = c.execute("INSERT INTO lessons(subject,grp,room,teacher,day,start,end,color) VALUES(?,?,?,?,?,?,?,?)",
                        (d.subject, d.group, d.room, d.teacher, d.day, d.start, d.end, d.color))
        return row(c.execute("SELECT * FROM lessons WHERE id=?", (cur.lastrowid,)).fetchone())


@app.put("/api/lessons/{lid}")
def edit_lesson(lid: int, d: Lesson, authorization: str = Header(default="")):
    need_admin(authorization)
    check_time(d)
    with db() as c:
        cur = c.execute("UPDATE lessons SET subject=?,grp=?,room=?,teacher=?,day=?,start=?,end=?,color=? WHERE id=?",
                        (d.subject, d.group, d.room, d.teacher, d.day, d.start, d.end, d.color, lid))
        if cur.rowcount == 0:
            raise HTTPException(404, "Сабақ табылмады")
        return row(c.execute("SELECT * FROM lessons WHERE id=?", (lid,)).fetchone())


@app.delete("/api/lessons/{lid}")
def delete_lesson(lid: int, authorization: str = Header(default="")):
    need_admin(authorization)
    with db() as c:
        c.execute("DELETE FROM lessons WHERE id=?", (lid,))
    return Response(status_code=204)


app.mount("/", StaticFiles(directory=os.path.join(BASE, "static"), html=True), name="static")
