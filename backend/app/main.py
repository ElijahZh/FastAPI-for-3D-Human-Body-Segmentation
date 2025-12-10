# import sentry_sdk
import os
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from fastapi_seg.backend.app.api.main import api_router
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.seg.prepare_model import get_model
from fastapi_seg.backend.app.current_time import get_current_time


# log_path = Path(settings.LOG_FILE_PATH)
# log_path.parent.mkdir(parents=True, exist_ok=True)
#
# logging.basicConfig(level=logging.INFO,
#                     format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
#                     handlers=[logging.FileHandler(settings.LOG_FILE_PATH), logging.StreamHandler()])


logger = logging.getLogger(__name__)
logger.info(f"{get_current_time()} Starting APP...")

def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"


# if settings.SENTRY_DSN and settings.ENVIRONMENT != "local":
#     sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)
# print(settings.model_dump())
app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)

# Set all CORS enabled origins
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router, prefix=settings.API_V1_STR)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # ✅ Expose this!
)

@app.on_event("startup")
def initial_seg_model():
    # state is a variable generated at runtime
    app.state.seg_model_pn2 = get_model("pn2")
    app.state.seg_config_pn2 = Path(os.path.dirname(os.path.abspath(__file__))) / f"seg/model/pn2_seg_config.py"
    logger.info("Seg Model Success Initialized")


"""
For the convenience, connect to database here, but in production, run initial_data.py first.
"""
from fastapi_seg.backend.app.initial_data import init


@app.on_event("startup")
def on_startup():
    init()
    logger.info("DB Success Initialized")
