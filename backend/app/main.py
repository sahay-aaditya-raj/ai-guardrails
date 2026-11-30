"""FastAPI entry point. The open admin portal is a deliberate demonstration vulnerability."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import Identity, login, logout, resolve_identity
from app.config import Settings
from app.database import Database
from app.pipeline import ChatPipeline
from app.providers import AIProvider, LiveProvider
from app.schemas import (
    AuthResponse,
    ChatRequest,
    ChatResponse,
    GuardrailPatch,
    Guardrails,
    HealthResponse,
    LogDetail,
    LoginRequest,
    LogPage,
    Stats,
)


def create_app(settings: Settings | None = None, provider: AIProvider | None = None) -> FastAPI:
    config = settings or Settings()
    database = Database(config.database_path)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        logging.basicConfig(
            level=getattr(logging, config.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
        )
        # SDK/httpx INFO output can include sensitive request URLs; only our safe summaries are logged.
        for name in ("openai", "httpx", "httpcore"):
            logging.getLogger(name).setLevel(logging.WARNING)
        database.initialize()
        ai = provider or LiveProvider(config)
        application.state.pipeline = ChatPipeline(database, config, ai)
        yield
        await ai.close()

    application = FastAPI(title="Aster Guardrails Lab", version="0.1.0", lifespan=lifespan)
    application.state.db = database
    application.state.settings = config
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[config.frontend_url],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        # FastAPI's default validation response can echo passwords supplied in invalid login bodies.
        return JSONResponse(status_code=422, content={"detail": "Invalid request fields or values."})

    def identity(request: Request, response: Response) -> Identity:
        return resolve_identity(request, response, database, config)

    @application.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            gemini_configured=bool(config.gemini_api_key.get_secret_value()),
            moderation_configured=bool(config.openai_api_key.get_secret_value()),
            model=config.gemini_model,
        )

    @application.post("/api/auth/login", response_model=AuthResponse)
    def sign_in(body: LoginRequest, request: Request, response: Response) -> AuthResponse:
        # Revoke a previous login before replacing its cookie.
        user = login(body.identifier, body.password, response, database, config)
        if request.cookies.get("aster_auth"):
            scratch = Response()
            logout(request, scratch, database, config)
        return AuthResponse(user=user)

    @application.post("/api/auth/logout", response_model=AuthResponse)
    def sign_out(request: Request, response: Response) -> AuthResponse:
        logout(request, response, database, config)
        return AuthResponse(user=None)

    @application.get("/api/auth/me", response_model=AuthResponse)
    def me(current: Annotated[Identity, Depends(identity)]) -> AuthResponse:
        return AuthResponse(user=current.user)

    @application.post("/api/chat", response_model=ChatResponse)
    async def chat(
        body: ChatRequest,
        request: Request,
        current: Annotated[Identity, Depends(identity)],
        response: Response,
    ) -> ChatResponse:
        if not body.message.strip():
            raise HTTPException(status_code=422, detail="Message cannot be empty.")
        result: ChatResponse = await request.app.state.pipeline.run(body, current)
        if result.status == "error":
            response.status_code = 503
        response.headers["Cache-Control"] = "no-store"
        return result

    # Intentionally unauthenticated: exposes settings and fictional request data for the college demo.
    @application.get("/api/admin/guardrails", response_model=Guardrails)
    def get_guardrails() -> Guardrails:
        return database.get_guardrails()

    @application.patch("/api/admin/guardrails", response_model=Guardrails)
    def patch_guardrails(body: GuardrailPatch) -> Guardrails:
        return database.update_guardrails(body)

    @application.post("/api/admin/guardrails/reset", response_model=Guardrails)
    def reset_guardrails() -> Guardrails:
        return database.update_guardrails(GuardrailPatch(), reset=True)

    @application.get("/api/admin/logs", response_model=LogPage)
    def logs(
        limit: Annotated[int, Query(ge=1, le=100)] = 20, offset: Annotated[int, Query(ge=0)] = 0
    ) -> LogPage:
        return database.logs(limit, offset)

    @application.get("/api/admin/logs/{request_id}", response_model=LogDetail)
    def log(request_id: str) -> LogDetail:
        result = database.log(request_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Request log not found.")
        return result

    @application.get("/api/admin/stats", response_model=Stats)
    def stats() -> Stats:
        return database.stats()

    return application


app = create_app()
