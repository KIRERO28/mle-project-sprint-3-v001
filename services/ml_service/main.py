import json
import logging
import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import mlflow.sklearn
import pandas as pd
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from sklearn.pipeline import Pipeline


SERVICE_DIR = Path(__file__).resolve().parent
MODEL_DIR = SERVICE_DIR.parent / "models" / "apartment-price-regressor-v4"
REQUEST_EXAMPLE = json.loads((SERVICE_DIR / "predict_example.json").read_text(encoding="utf-8"))
LOGGER = logging.getLogger(__name__)
INFERENCE_ATTEMPTS = Counter(
    "model_inference_attempts", "Вызовы модели по результату выполнения", ["outcome"]
)
INFERENCE_DURATION = Histogram(
    "model_inference_duration_seconds",
    "Длительность вызова модели в секундах",
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
Int64 = Annotated[int, Field(ge=-(2**63), le=2**63 - 1)]
UserId = int | Annotated[str, Field(min_length=1)]


class ApartmentFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    floor: Int64
    kitchen_area: FiniteFloat
    living_area: FiniteFloat
    rooms: Int64
    is_apartment: bool
    studio: bool
    total_area: FiniteFloat
    build_year: Int64
    building_type_int: Int64
    latitude: FiniteFloat
    longitude: FiniteFloat
    ceiling_height: FiniteFloat
    flats_count: Int64
    floors_total: Int64
    has_elevator: bool


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    user_id: UserId
    features: ApartmentFeatures


class PredictionResponse(BaseModel):
    user_id: UserId
    prediction: FiniteFloat


class PredictionHandler:
    def __init__(self, model: Pipeline):
        self.model = model

    def predict(self, payload: PredictionRequest) -> PredictionResponse:
        # Pydantic проверяет типы до вызова, признаки преобразует сохранённый пайплайн.
        features = pd.DataFrame([payload.features.model_dump()])
        prediction = float(self.model.predict(features)[0])
        if not math.isfinite(prediction):
            raise ValueError("Модель вернула неконечное значение")
        return PredictionResponse(user_id=payload.user_id, prediction=prediction)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.prediction_handler = PredictionHandler(mlflow.sklearn.load_model(str(MODEL_DIR)))
    yield


app = FastAPI(title="Оценка стоимости квартиры", version="1.0", lifespan=lifespan)
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(app, include_in_schema=False)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    details = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.post("/predict", response_model=PredictionResponse, summary="Оценить стоимость квартиры в рублях")
def predict(
    request: Request,
    payload: Annotated[PredictionRequest, Body(openapi_examples={"apartment": {"value": REQUEST_EXAMPLE}})],
) -> PredictionResponse:
    try:
        with INFERENCE_DURATION.time():
            result = request.app.state.prediction_handler.predict(payload)
    except Exception as error:
        INFERENCE_ATTEMPTS.labels(outcome="error").inc()
        LOGGER.exception("Ошибка при расчёте прогноза")
        raise HTTPException(status_code=500, detail="Не удалось рассчитать прогноз") from error
    INFERENCE_ATTEMPTS.labels(outcome="success").inc()
    return result
