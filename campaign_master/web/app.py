from contextlib import asynccontextmanager

import fastapi
import uvicorn
from fastapi.staticfiles import StaticFiles

from ..content import database as content_api
from ..util import get_resource_path, get_uvicorn_log_config
from .auth import router as auth_router
from .settings import Settings, resolve_server_options


@asynccontextmanager
async def setter_and_cleaner(app: fastapi.FastAPI):
    # Initialize tables
    content_api.create_db_and_tables()
    # Ensure admin AuthUser exists for the default admin ProtoUser (id=0)
    from .auth import ensure_admin_user

    ensure_admin_user()
    yield
    # Cleanup resources here


settings: Settings = Settings()
engine = content_api.engine
app = fastapi.FastAPI(lifespan=setter_and_cleaner)
# app


def initialize_app(settings_: Settings):
    """
    Initialize the FastAPI application with necessary configurations.
    """
    global app, engine, settings
    settings = settings_
    engine = content_api.engine

    # Import and register API routers
    from .ai_api import router as ai_router
    from .api import router as api_router

    app.include_router(api_router, prefix="/api")
    app.include_router(ai_router, prefix="/api")
    app.include_router(auth_router, prefix="/api/auth")

    # Upload directory is still needed for local storage, but files are
    # served through the authenticated /api/auth/uploads/ endpoint.
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    app.mount("/static", StaticFiles(directory=get_resource_path("dist/static")), name="static")
    app.add_api_route("/", index, methods=["GET"])
    app.add_api_route("/{full_path:path}", spa_router, methods=["GET"])


def run_dev(host: str | None = None, port: int | None = None, debug: bool | None = None):
    """
    Runs the development server.

    When debug=True, logs are written to both console and a log file
    (default: logs/fastapi_debug.log). Configure via CM_log_dir and CM_log_filename.
    """
    host, port, debug = resolve_server_options(host, port, debug, settings)
    initialize_app(settings)

    uvicorn_kwargs = {
        "host": host,
        "port": port,
        "log_level": "debug" if debug else "info",
    }

    if debug:
        log_file_path = settings.log_dir / settings.log_filename
        uvicorn_kwargs["log_config"] = get_uvicorn_log_config(str(log_file_path))
        print(f"Debug mode enabled. Logging to: {log_file_path.resolve()}")

    try:
        uvicorn.run(app, **uvicorn_kwargs)
    except Exception as e:
        print(f"Error starting development server: {e}")


# Base case, first serve. Rest is handled by the frontend router.
# To conceptualize, this establishes the applet session, while endpoints and static files are requested as needed.
# In production, serve built files from 'dist' directory using Nginx or some other CDN.
# @app.get("/")
async def index():
    try:
        return fastapi.responses.FileResponse(get_resource_path("dist/index.html"))
    except Exception as e:
        return fastapi.responses.PlainTextResponse(str(e), status_code=500)


# Any case that does not match an API route should return the index.html for SPA routing.
# @app.get("/{full_path:path}")
async def spa_router(full_path: str):
    # An /api path that got here matched no endpoint: answer as the API does, not with the app's page.
    if full_path == "api" or full_path.startswith("api/"):
        raise fastapi.HTTPException(status_code=404, detail="Not Found")
    try:
        return fastapi.responses.FileResponse(get_resource_path("dist/index.html"))
    except Exception as e:
        return fastapi.responses.PlainTextResponse(str(e), status_code=500)
