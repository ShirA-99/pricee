import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.access import access_key_middleware
from app.api.images import router as image_router
from app.api.routes import router
from app.api.web import mount_web_app
from app.config import settings
from app.services.container import Services, build_services

# Pricee's own log lines (reviews unavailable, AI writer outcomes, checks) next to uvicorn's
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


def create_app(services: Services | None = None, access_key: str | None = None,
               web_dir: Path | None = None) -> FastAPI:
    services = services or build_services(settings)
    access_key = settings.access_key if access_key is None else access_key

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Load the ML models in the background so the first comparison doesn't pay for it.
        warm_up = asyncio.create_task(asyncio.to_thread(services.warm_up)) if services.warm_up else None
        # Resumes a marketplace once a person has solved its verification check in Pricee's Chrome.
        watcher = asyncio.create_task(services.checks.run()) if services.checks else None
        yield
        for task in (warm_up, watcher):
            if task:
                task.cancel()
        await services.close()

    app = FastAPI(
        title="Pricee API",
        version="0.1.0",
        description="Cross-platform product matching and landed-cost comparison for Malaysian e-commerce.",
        lifespan=lifespan,
    )
    app.state.services = services
    # Added before CORS so CORS stays outermost and the browser still sees CORS headers on a 401.
    app.middleware("http")(access_key_middleware(access_key))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(image_router)  # /img, before the web app's catch-all route
    mount_web_app(app, web_dir if web_dir is not None else settings.web_dir)  # after the API routes
    return app


app = create_app()
