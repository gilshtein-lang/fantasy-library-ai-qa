from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .db import Base, engine
from .routers import auth, catalog, levels, loans, sessions, status

Base.metadata.create_all(engine)  # tables from models at start, no migrations

app = FastAPI(title="Fantasy Library")
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(levels.router)
app.include_router(loans.router)
app.include_router(sessions.router)
app.include_router(status.router)


STATIC_DIR = Path(__file__).parent / "static"


@app.get("/", include_in_schema=False)  # the page is not part of the API contract (openapi.yaml)
def page():
    return FileResponse(STATIC_DIR / "index.html")
