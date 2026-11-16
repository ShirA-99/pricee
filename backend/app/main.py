from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings
from app.services.container import Services, build_services


def create_app(services: Services | None = None) -> FastAPI:
    app = FastAPI(
        title="Pricee API",
        version="0.1.0",
        description="Cross-platform product matching and landed-cost comparison for Malaysian e-commerce.",
    )
    app.state.services = services or build_services(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
