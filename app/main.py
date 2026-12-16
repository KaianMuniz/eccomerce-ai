from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Engine

from app.api.routes.conversations import router as conversations_router
from app.api.routes.health import router as health_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import create_database_engine, create_session_factory
from app.models import Conversation as _Conversation, Message as _Message  # Register ORM tables.

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


async def unexpected_exception_handler(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    """Registra detalhes internamente e retorna uma mensagem segura ao cliente."""
    logger.error(
        "Erro inesperado ao processar a requisição",
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Ocorreu um erro inesperado."},
    )


def create_app(
    *,
    database_path: str | Path | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    """Cria a aplicação HTTP e registra as rotas e o tratamento global."""
    if engine is not None and database_path is not None:
        raise ValueError("Informe engine ou database_path, não ambos")

    owns_engine = engine is None
    database_engine = (
        engine
        if engine is not None
        else create_database_engine(database_path or settings.sqlite_database_path)
    )

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
        try:
            Base.metadata.create_all(bind=database_engine)
            yield
        finally:
            if owns_engine:
                database_engine.dispose()

    application = FastAPI(title=settings.app_name, lifespan=lifespan)
    application.state.engine = database_engine
    application.state.session_factory = create_session_factory(database_engine)
    application.include_router(health_router)
    application.include_router(conversations_router)
    application.add_exception_handler(Exception, unexpected_exception_handler)
    return application


app = create_app()
