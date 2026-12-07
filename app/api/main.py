import logging
from fastapi import FastAPI
from app.api.routes import router
from app.core.telemetry import init_telemetry

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

app = FastAPI(title="RAG Platform API", version="1.0.0")
app.include_router(router)


@app.on_event("startup")
def on_startup():
    init_telemetry()
