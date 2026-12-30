from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.api import analysis
from tools.build import build


@asynccontextmanager
async def lifespan(app):
    app.state.page = build().encode("utf8")
    app.state.queue = analysis.initialize()
    try:
        yield
    finally:
        app.state.queue.shutdown(wait=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail": "この端末のアプリから操作してください。"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def studio(request: Request):
    return HTMLResponse(request.app.state.page)


@app.get("/api/health")
def health():
    return {"app": "mx61-studio", "status": "ok"}


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


app.include_router(analysis.router)
