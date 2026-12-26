from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from apscheduler.schedulers.background import BackgroundScheduler
import db, detector

def run_due():
    with db.connect() as c:
        due = c.execute("SELECT id FROM watches WHERE last_checked IS NULL OR "
                        "last_checked < now() - make_interval(mins => frequency)").fetchall()
    for w in due:
        try:
            detector.check(w["id"])
        except Exception:
            pass

@asynccontextmanager
async def lifespan(app):
    db.init()
    s = BackgroundScheduler()
    s.add_job(run_due, "interval", minutes=1, max_instances=1, coalesce=True)
    s.start()
    yield
    s.shutdown()

app = FastAPI(title="WebWatch AI", lifespan=lifespan)

class Watch(BaseModel):
    type: Literal["topic", "url"]
    query_or_url: str = Field(max_length=500)
    frequency: int = Field(1440, ge=1)

    @model_validator(mode="after")
    def validate_target(self):
        value = self.query_or_url.strip()
        if len(value) < 3:
            raise ValueError("Enter at least 3 characters.")
        if self.type == "url" and value != "demo":
            parsed = urlsplit(value)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError("Page URL must start with http:// or https:// (or be 'demo').")
        self.query_or_url = value
        return self

@app.post("/api/watches")
def create(w: Watch):
    with db.connect() as c:
        return c.execute("INSERT INTO watches(type, query_or_url, frequency) VALUES(%s,%s,%s) RETURNING id",
                         (w.type, w.query_or_url, w.frequency)).fetchone()

@app.get("/api/watches")
def watches():
    with db.connect() as c:
        return c.execute("SELECT id, type, query_or_url, frequency, last_checked, last_error "
                         "FROM watches ORDER BY id DESC").fetchall()

@app.post("/api/watches/{wid}/check")
def check(wid: int):
    res = detector.check(wid)
    if res is None:
        raise HTTPException(404, "Watch not found.")
    if "error" in res:
        raise HTTPException(502, res["error"])
    return res

@app.delete("/api/watches/{wid}")
def delete(wid: int):
    with db.connect() as c:
        row = c.execute("DELETE FROM watches WHERE id=%s RETURNING id", (wid,)).fetchone()
    if not row:
        raise HTTPException(404, "Watch not found.")
    return {"deleted": wid}

@app.get("/api/alerts")
def alerts():
    with db.connect() as c:
        return c.execute("SELECT * FROM alerts ORDER BY created_at DESC LIMIT 100").fetchall()

@app.post("/api/alerts/{aid}/read")
def read(aid: int):
    with db.connect() as c:
        row = c.execute("UPDATE alerts SET read_status=TRUE WHERE id=%s RETURNING id", (aid,)).fetchone()
    if not row:
        raise HTTPException(404, "Alert not found.")
    return {"id": aid, "read_status": True}

app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True))
