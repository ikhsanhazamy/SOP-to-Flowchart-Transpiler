"""FastAPI application entry point for SOP-to-Flowchart Transpiler."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_datasets import router as datasets_router
from app.api.routes_health import router as health_router
from app.api.routes_llm import router as llm_router
from app.api.routes_nlp import router as nlp_router
from app.api.routes_parser import router as parser_router
from app.api.routes_transpile import router as transpile_router
from app.core.config import Settings, get_settings
from app.core.exceptions import ModelNotAvailableError, TranspilerError
from app.core.logging import setup_logging
from app.llm.ollama_client import OllamaClient
from app.llm.structurer import LLMSOPStructurer
from app.mermaid.generator import MermaidGenerator
from app.mermaid.validator import MermaidSyntaxValidator
from app.nlp.registry import NLPModelRegistry
from app.parser.graph_validator import FlowchartIRValidator
from app.parser.logical_parser import SOPLogicalParser
from app.services.nlp_service import NLPClassificationService
from app.services.transpiler_service import TranspilerService

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    ollama_client: OllamaClient | None = None,
) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    cfg = settings or get_settings()
    setup_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        registry = NLPModelRegistry(cfg)
        client = ollama_client or OllamaClient(
            base_url=cfg.ollama_base_url,
            model=cfg.ollama_model,
            timeout_seconds=cfg.ollama_timeout_seconds,
        )
        nlp_service = NLPClassificationService(cfg, registry)
        logical_parser = SOPLogicalParser()
        graph_validator = FlowchartIRValidator()
        llm_structurer = LLMSOPStructurer(
            client,
            validator=graph_validator,
            max_retries=cfg.ollama_max_retries,
        )
        mermaid_validator = MermaidSyntaxValidator()
        mermaid_generator = MermaidGenerator(
            graph_validator=graph_validator,
            syntax_validator=mermaid_validator,
        )
        transpiler_service = TranspilerService(
            nlp_service=nlp_service,
            logical_parser=logical_parser,
            llm_structurer=llm_structurer,
            graph_validator=graph_validator,
            mermaid_generator=mermaid_generator,
            mermaid_validator=mermaid_validator,
        )

        application.state.settings = cfg
        application.state.nlp_registry = registry
        application.state.nlp_service = nlp_service
        application.state.logical_parser = logical_parser
        application.state.graph_validator = graph_validator
        application.state.ollama_client = client
        application.state.llm_structurer = llm_structurer
        application.state.mermaid_validator = mermaid_validator
        application.state.mermaid_generator = mermaid_generator
        application.state.transpiler_service = transpiler_service

        try:
            clf = registry.get_classifier()
            logger.info(
                "NLP Engine siap: %s (type=%s)", clf.model_name, clf.model_type
            )
        except ModelNotAvailableError as exc:
            logger.warning(
                "Model NLP belum termuat saat startup: %s", exc.message
            )
        yield

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "Backend API untuk mengonversi teks SOP berbahasa Indonesia menjadi "
            "flowchart interaktif Mermaid.js menggunakan NLP, Logical Parser, dan LLM."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(TranspilerError)
    async def transpiler_error_handler(
        _request: Request, exc: TranspilerError
    ) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error_code": "INVALID_SOP_INPUT",
                "message": "Format request tidak valid.",
                "details": {"errors": exc.errors()},
            },
        )

    app.include_router(health_router)
    app.include_router(datasets_router)
    app.include_router(nlp_router)
    app.include_router(parser_router)
    app.include_router(llm_router)
    app.include_router(transpile_router)

    frontend_path = cfg.resolve_path(cfg.frontend_dir)
    if frontend_path.exists() and (frontend_path / "index.html").exists():
        assets_dir = frontend_path / "assets"
        if assets_dir.exists():
            app.mount(
                "/assets",
                StaticFiles(directory=str(assets_dir)),
                name="frontend_assets",
            )

        @app.get("/", include_in_schema=False)
        async def serve_frontend_index() -> FileResponse:
            return FileResponse(str(frontend_path / "index.html"))

    return app


app = create_app()
