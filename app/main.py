from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.database import Base, create_database, migrate_legacy_rsvp_schema
from app import models


def create_app(database_url: str | None = None) -> FastAPI:
    engine, session_factory = create_database(database_url)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            Base.metadata.create_all(bind=engine)
            migrate_legacy_rsvp_schema(engine, models.RSVP.__table__)
            yield
        finally:
            engine.dispose()

    application = FastAPI(title="Undangan API", version="1.0.0", lifespan=lifespan)
    application.state.session_factory = session_factory
    configured_origins = os.getenv("CORS_ORIGINS")
    origins = (
        [origin.strip() for origin in configured_origins.split(",") if origin.strip()]
        if configured_origins
        else ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(router)
    return application


app = create_app()


@app.get("/health")
def health_check():
    return {"status": "ok"}
