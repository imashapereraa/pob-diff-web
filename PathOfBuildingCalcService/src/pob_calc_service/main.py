from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .build_code import decode_build_code
from .engine import CalculationEngine, PythonEngine
from .errors import CalculationError, CalculatorUnavailableError, ServiceError
from .fetcher import BuildCodeFetcher
from .game_data import GameDataError
from .models import CalculationRequest, CalculationResponse, ErrorResponse, HealthResponse
from .providers import resolve_build_url
from .settings import Settings


def create_app(
    *,
    engine: CalculationEngine | None = None,
    fetcher: BuildCodeFetcher | None = None,
) -> FastAPI:
    settings = Settings.from_environment()
    calculation_engine = engine or PythonEngine()
    build_code_fetcher = fetcher or BuildCodeFetcher(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await calculation_engine.start()
        try:
            yield
        finally:
            await calculation_engine.stop()

    app = FastAPI(
        title="Path of Building Calculation Service",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.engine = calculation_engine
    app.state.fetcher = build_code_fetcher

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = request.headers.get("x-request-id") or str(uuid4())
        response = await call_next(request)
        response.headers["x-request-id"] = request.state.request_id
        return response

    @app.exception_handler(ServiceError)
    async def service_error_handler(request: Request, exc: ServiceError) -> JSONResponse:
        request_id = request.state.request_id
        body = ErrorResponse(error=exc.to_payload(request_id)).model_dump()
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.exception_handler(GameDataError)
    async def game_data_error_handler(request: Request, _: GameDataError) -> JSONResponse:
        request_id = request.state.request_id
        error = CalculationError("The build references unsupported game data.")
        body = ErrorResponse(error=error.to_payload(request_id)).model_dump()
        return JSONResponse(status_code=error.status_code, content=body)

    @app.get("/healthz", response_model=HealthResponse)
    async def health_check() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/readyz", response_model=HealthResponse)
    async def readiness_check() -> HealthResponse:
        return HealthResponse(status="ok" if calculation_engine.ready else "starting")

    @app.post(
        "/v1/calculations",
        response_model=CalculationResponse,
        responses={
            400: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            502: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
            504: {"model": ErrorResponse},
        },
    )
    async def calculate(request: Request, calculation: CalculationRequest) -> CalculationResponse:
        request_id = request.state.request_id
        if not calculation_engine.ready:
            raise CalculatorUnavailableError()
        provider_url = resolve_build_url(calculation.build_url)
        encoded_build = await build_code_fetcher.fetch(provider_url)
        xml_text = decode_build_code(
            encoded_build,
            max_compressed_bytes=settings.max_compressed_bytes,
            max_xml_bytes=settings.max_xml_bytes,
        )
        result = await calculation_engine.calculate(
            xml_text,
            request_id=request_id,
            physical_hit_damage=calculation.physical_hit_damage,
        )
        return CalculationResponse.model_validate(result)

    return app


app = create_app()