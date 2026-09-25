from fastapi import FastAPI

from .db import Base, engine
from .routers import auth, sessions

Base.metadata.create_all(engine)  # tables from models at start, no migrations

app = FastAPI(title="Fantasy Library")
app.include_router(auth.router)
app.include_router(sessions.router)
