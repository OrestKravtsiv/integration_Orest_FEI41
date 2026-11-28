import logging
import os
import time

import httpx
from celery.signals import worker_ready
from prometheus_client import start_http_server
from sqlalchemy.exc import SQLAlchemyError

from . import crud
from .celery_app import celery_app
from .database import SessionLocal
from .forecast_client import (
    forecast_error_code,
    request_prediction,
)
from observability.events import log_event
from observability.metrics import orders_total, pricing_seconds

logger = logging.getLogger("orders-worker")
WORKER_METRICS_PORT = int(os.getenv("WORKER_METRICS_PORT", "8002"))

PROPERTY_FIELDS = {
    "gr_liv_area",
    "total_bsmt_sf",
    "garage_area",
    "year_built",
    "overall_qual",
    "ms_zoning",
}


@worker_ready.connect(weak=False)
def start_worker_metrics_server(**_: object) -> None:
    start_http_server(WORKER_METRICS_PORT, addr="0.0.0.0")


@celery_app.task(name="app.tasks.predict_order")
def predict_order(order_id: int) -> None:
    """Calculate a forecast and persist its result on the existing order."""
    with SessionLocal() as db:
        try:
            order = crud.get_order(db, order_id)
            if order is None:
                log_event(
                    logger,
                    logging.INFO,
                    "pricing_skipped",
                    order_id=order_id,
                    reason="order_not_found",
                )
                return

            started_at = time.perf_counter()
            log_event(
                logger,
                logging.INFO,
                "pricing_started",
                order_id=order_id,
            )
            payload = {
                field: getattr(order, field)
                for field in PROPERTY_FIELDS
            }
            try:
                price, model_version = request_prediction(payload)
            except (
                httpx.HTTPError,
                KeyError,
                TypeError,
                ValueError,
            ) as exc:
                completion = crud.complete_order_prediction(
                    db,
                    order_id,
                    None,
                )
                if completion is crud.PredictionCompletion.UPDATED:
                    duration_seconds = time.perf_counter() - started_at
                    orders_total.labels(status="failed").inc()
                    pricing_seconds.observe(duration_seconds)
                    log_event(
                        logger,
                        logging.ERROR,
                        "pricing_failed",
                        order_id=order_id,
                        error=forecast_error_code(exc),
                    )
                elif completion is crud.PredictionCompletion.MISSING:
                    log_event(
                        logger,
                        logging.ERROR,
                        "pricing_failed",
                        order_id=order_id,
                        error="order_not_found",
                    )
                else:
                    log_event(
                        logger,
                        logging.INFO,
                        "pricing_skipped",
                        order_id=order_id,
                        reason="already_terminal",
                    )
                return

            completion = crud.complete_order_prediction(
                db,
                order_id,
                price,
                model_version,
            )
            if completion is crud.PredictionCompletion.UPDATED:
                duration_seconds = time.perf_counter() - started_at
                orders_total.labels(status="priced").inc()
                pricing_seconds.observe(duration_seconds)
                log_event(
                    logger,
                    logging.INFO,
                    "pricing_succeeded",
                    order_id=order_id,
                    duration_ms=round(duration_seconds * 1000, 2),
                    model_version=model_version,
                )
            elif completion is crud.PredictionCompletion.MISSING:
                log_event(
                    logger,
                    logging.ERROR,
                    "pricing_failed",
                    order_id=order_id,
                    error="order_not_found",
                )
            else:
                log_event(
                    logger,
                    logging.INFO,
                    "pricing_skipped",
                    order_id=order_id,
                    reason="already_terminal",
                )
        except SQLAlchemyError:
            db.rollback()
            log_event(
                logger,
                logging.ERROR,
                "pricing_failed",
                order_id=order_id,
                error="database_error",
            )
            raise
