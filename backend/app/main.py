from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from .api import router
from .core.config import get_settings
from .core.db import engine
from .core.errors import DomainError
from .core.migrations import require_current_schema

@asynccontextmanager
async def lifespan(_: FastAPI):
    require_current_schema(engine)
    yield


app = FastAPI(title="AINexusOps FinEdge API", version="0.1.0", lifespan=lifespan)
app.include_router(router)

if get_settings().cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, exc: RequestValidationError):
    # Pydantic's input/ctx may contain an entire submitted form, including credentials.
    return JSONResponse({"detail": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}, status_code=422)


@app.exception_handler(DomainError)
def domain_error(_: Request, exc: DomainError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


@app.exception_handler(StaleDataError)
@app.exception_handler(IntegrityError)
def conflict(_: Request, __: Exception):
    return JSONResponse({"detail": "This record changed or already exists. Refresh and try again."}, status_code=409)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health", tags=["ops"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}
