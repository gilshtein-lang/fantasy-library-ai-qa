from fastapi import FastAPI

from .db import Base, engine
from .routers import sessions

Base.metadata.create_all(engine)  # tables from models at start, no migrations

app = FastAPI(title="Fantasy Library")
app.include_router(sessions.router)
