import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.access import access_key_middleware
from app.api.routes import router
from app.config import settings
from app.services.container import Services, build_services


def create_app(services: Services | None = None, access_key: str | None = None) -> FastAPI:
    services = services or build_services(settings)
    access_key = settings.access_key if access_key is None else access_key

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Load the ML models in the background so the first comparison doesn't pay for it.
        warm_up = asyncio.create_task(asyncio.to_thread(services.warm_up)) if services.warm_up else None
        yield
        if warm_up:
            warm_up.cancel()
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
    return app


app = create_app()
