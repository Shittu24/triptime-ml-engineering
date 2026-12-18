"""Validated HTTP inference for a single trusted, frozen TripTime model."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import time
from typing import Annotated, Callable
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, field_validator
from threadpoolctl import threadpool_limits

from triptime.data import dst_dates

LOGGER = logging.getLogger("triptime.api")
API_VERSION = "0.1.0"
MAX_BATCH_SIZE = 100
MAX_BODY_BYTES = 256 * 1024
Zone = Annotated[int, Field(strict=True, ge=1, le=263)]


class TripRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pickup_zone: Zone
    dropoff_zone: Zone = Field(description="Intended destination, supplied by the caller")
    pickup_at: NaiveDatetime = Field(description="NYC local ISO timestamp without timezone, e.g. 2024-04-15T08:30:00")

    @field_validator("pickup_at", mode="before")
    @classmethod
    def require_iso_timestamp(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO local timestamp with a T separator; numeric epochs are not accepted")
        return value

    @field_validator("pickup_at")
    @classmethod
    def supported_timestamp(cls, value: datetime):
        if not 2007 <= value.year <= 2099:
            raise ValueError("Supported departure years are 2007 through 2099")
        if value.date() in dst_dates(value.year):
            raise ValueError("DST transition dates are outside this model's scope")
        return value


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trips: list[TripRequest] = Field(min_length=1, max_length=MAX_BATCH_SIZE)


class Prediction(BaseModel):
    duration_minutes: float = Field(allow_inf_nan=False)
    model_name: str
    model_version: str = Field(description="SHA-256 of the frozen model artifact")
    request_id: str


class BatchPrediction(BaseModel):
    duration_minutes: list[float]
    count: int
    model_name: str
    model_version: str
    request_id: str


def default_loader(path):
    # Import the training stack only at startup, not for schema discovery.
    from triptime.training import load_selected
    return load_selected(path)


def create_app(experiment_dir: Path | None = None, *, loader: Callable = default_loader,
               max_pending: int = 4) -> FastAPI:
    """One worker, serialized CPU inference, and bounded outstanding requests.

    A failed artifact load leaves liveness available but readiness/prediction
    unavailable. Configuration is read once; restart to replace the model.
    """
    if max_pending < 1:
        raise ValueError("max_pending must be positive")
    if not LOGGER.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False

    @asynccontextmanager
    async def lifespan(app):
        app.state.model = None
        app.state.selection = None
        app.state.pending = set()
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="triptime-inference")
        app.state.executor = executor
        thread_limit = None
        try:
            configured = experiment_dir or os.environ.get("TRIPTIME_EXPERIMENT_DIR")
            if not configured:
                raise ValueError("TRIPTIME_EXPERIMENT_DIR is required")
            model, selection = loader(Path(configured).resolve())
            # Set native limits for startup and the serving lifetime. The one
            # executor thread also sets its OpenMP limit before each prediction.
            thread_limit = threadpool_limits(limits=2)
            warmup = np.asarray(model.predict([{"pickup_zone": 161, "dropoff_zone": 236,
                                                "pickup_at": "2024-04-15T08:30:00"}]), dtype=float)
            if warmup.shape != (1,) or not np.isfinite(warmup).all():
                raise ValueError("Model startup smoke check failed")
            app.state.model, app.state.selection = model, selection
            LOGGER.info("model_ready name=%s version=%s", selection["selected_model"], selection["selected_model_sha256"])
        except Exception:
            LOGGER.exception("Model unavailable during startup")
        try:
            yield
        finally:
            app.state.model = None
            if app.state.pending:
                await asyncio.gather(*app.state.pending, return_exceptions=True)
            executor.shutdown(wait=True, cancel_futures=True)
            if thread_limit is not None:
                thread_limit.restore_original_limits()

    app = FastAPI(title="TripTime prediction service", version=API_VERSION, lifespan=lifespan,
                  max_body_size=MAX_BODY_BYTES,
                  description="Offline-trained taxi duration estimates. NYC local timestamps; 1-120 minute evaluation scope. Not a live traffic service.")

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = uuid4().hex
        started = time.perf_counter()
        response = await call_next(request)
        elapsed = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed:.3f}"
        route = request.scope.get("route")
        LOGGER.info(json.dumps({"event": "request", "request_id": request.state.request_id,
                                "method": request.method, "route": getattr(route, "path", "unmatched"),
                                "status": response.status_code, "elapsed_ms": round(elapsed, 3)}))
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        # Do not echo request bodies or internal exception context in errors/logs.
        details = [{"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
                   for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details, "request_id": request.state.request_id})

    def require_ready():
        if app.state.model is None:
            raise HTTPException(503, detail="Model unavailable; check service readiness")

    async def infer(trips):
        require_ready()
        if len(app.state.pending) >= max_pending:
            raise HTTPException(503, detail="Inference capacity is busy; retry later", headers={"Retry-After": "1"})
        model = app.state.model
        payload = [trip.model_dump(mode="json") for trip in trips]

        def predict():
            try:
                with threadpool_limits(limits=2):
                    result = np.asarray(model.predict(payload), dtype=float)
                if result.shape != (len(payload),) or not np.isfinite(result).all():
                    raise ValueError("Model returned invalid predictions")
                return result.tolist()
            except Exception:
                LOGGER.exception("Inference failed")
                raise

        future = asyncio.get_running_loop().run_in_executor(app.state.executor, predict)
        app.state.pending.add(future)

        def completed(done):
            app.state.pending.discard(done)
            # Retrieve failures even if the HTTP caller disconnected. In that case
            # the CPU job still occupies its slot until it actually finishes.
            if not done.cancelled() and done.exception() is not None:
                app.state.model = None

        future.add_done_callback(completed)
        try:
            return await asyncio.shield(future)
        except Exception:
            raise HTTPException(500, detail="Prediction failed; model marked unavailable") from None

    @app.get("/health", tags=["operations"])
    async def health():
        return {"status": "alive", "api_version": API_VERSION}

    @app.get("/ready", tags=["operations"], responses={503: {"description": "Model unavailable"}})
    async def ready():
        require_ready()
        return {"status": "ready", "model_version": app.state.selection["selected_model_sha256"]}

    @app.get("/model", tags=["operations"], responses={503: {"description": "Model unavailable"}})
    async def model_metadata():
        require_ready()
        selection = app.state.selection
        return {"model_name": selection["selected_model"], "model_version": selection["selected_model_sha256"],
                "frozen_at_utc": selection["frozen_at_utc"], "api_version": API_VERSION,
                "input_fields": ["pickup_zone", "dropoff_zone", "pickup_at"],
                "timezone": "America/New_York local wall time; no offset accepted",
                "supported_departure_years": [2007, 2099], "excluded_dates": "NYC DST transition dates",
                "evaluated_duration_range_minutes": [1, 120], "max_batch_size": MAX_BATCH_SIZE,
                "max_body_bytes": MAX_BODY_BYTES, "max_pending_requests": max_pending,
                "limitations": "Historical 2024 data; no live traffic or uncertainty interval; unseen routes have higher error"}

    error_responses = {422: {"description": "Invalid request"}, 413: {"description": "Body exceeds 256 KiB"},
                       500: {"description": "Inference failure"}, 503: {"description": "Model unavailable or capacity busy"}}

    @app.post("/predict", response_model=Prediction, tags=["predictions"], responses=error_responses)
    async def predict(trip: TripRequest, request: Request):
        values = await infer([trip])
        return Prediction(duration_minutes=values[0], model_name=app.state.selection["selected_model"],
                          model_version=app.state.selection["selected_model_sha256"], request_id=request.state.request_id)

    @app.post("/predict/batch", response_model=BatchPrediction, tags=["predictions"], responses=error_responses)
    async def predict_batch(batch: BatchRequest, request: Request):
        values = await infer(batch.trips)
        return BatchPrediction(duration_minutes=values, count=len(values), model_name=app.state.selection["selected_model"],
                               model_version=app.state.selection["selected_model_sha256"], request_id=request.state.request_id)

    return app
