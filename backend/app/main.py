"""HireFlow AI - FastAPI application entry point. Swagger UI at /docs."""
import logging
import warnings
from contextlib import asynccontextmanager

warnings.filterwarnings("ignore", message=".*allowed_objects.*")

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from .config import settings  # noqa: E402
from .routers import auth, candidates, insights, jobs, resumes, workflow  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .seed.sample_data import ensure_seeded

    ensure_seeded()
    yield


app = FastAPI(
    title="HireFlow AI API",
    version="1.0.0",
    description="Autonomous multi-agent recruitment platform. Seven specialised agents orchestrated with LangGraph; "
    "all processing runs locally. Recruiters keep final authority over every consequential decision.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    msg = "; ".join(f"{e['field']}: {e['message']}" for e in errors)
    return JSONResponse(status_code=422, content={"detail": msg or "Invalid request", "errors": errors})


for r in (auth, jobs, candidates, resumes, workflow, insights):
    app.include_router(r.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": "1.0.0"}
