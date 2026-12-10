from contextlib import asynccontextmanager
import os
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.database import Base, create_database, migrate_legacy_rsvp_schema
from app import models


def create_app(
    database_url: str | None = None,
    invitation_base_url: str | None = None,
) -> FastAPI:
    engine, session_factory = create_database(database_url)
    configured_invitation_base_url = (
        invitation_base_url
        if invitation_base_url is not None
        else os.getenv("INVITATION_BASE_URL", "http://localhost:5173")
    )
    invitation_base_url = configured_invitation_base_url.strip().rstrip("/")
    parsed_invitation_base_url = urlsplit(invitation_base_url)
    if (
        parsed_invitation_base_url.scheme not in {"http", "https"}
        or not parsed_invitation_base_url.netloc
        or parsed_invitation_base_url.query
        or parsed_invitation_base_url.fragment
    ):
        raise ValueError("INVITATION_BASE_URL harus berupa URL HTTP(S) yang valid.")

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
    application.state.invitation_base_url = invitation_base_url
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
