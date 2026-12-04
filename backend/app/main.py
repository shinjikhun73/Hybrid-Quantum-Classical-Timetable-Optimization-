import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import router
from backend.app.services.configuration import ConfigurationStore
from backend.app.services.experiments import ExperimentStore
from backend.app.services.jobs import JobStore


def create_app(dataset: str | None = None) -> FastAPI:
    app = FastAPI(title="Hybrid Quantum-Classical Timetable API", version="0.1.0")
    app.state.configuration = ConfigurationStore(dataset)
    app.state.experiments = ExperimentStore()
    app.state.jobs = JobStore()
    origins = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8443,http://127.0.0.1:8443").split(",") if origin.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    return app


app = create_app()

