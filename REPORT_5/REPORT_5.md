# Laboratory Work 5 Report

## Environment

- Date shown in the verification logs: 01.11.2026
- Project: House Price Forecast & Orders API
- Operating system: Windows
- Runtime: Docker Compose
- Python: 3.13
- Prometheus: 3.3.1
- Grafana: 11.6.0
- Evidence: capture the screenshots listed at the end of this report; no Lab 5 screenshots have been added to this folder yet

## Objectives

1. Emit structured JSON events throughout the pricing flow.
2. Measure terminal order outcomes and pricing duration.
3. Expose metrics from Orders API, the Celery worker, and Forecast API.
4. Scrape and evaluate metrics every five seconds with Prometheus.
5. Provision a Grafana dashboard and a pricing-failure alert.

## Implementation summary

The shared `observability/` package provides JSON event logging and Prometheus
metrics. Orders API and the Celery worker record pricing start, success, and
failure events. Forecast API records prediction events with latency and model
version. Events include a timestamp, log level, and event name.

Orders API, the worker, and Forecast API each expose `/metrics`. The domain
metrics are `orders_total{status="priced|failed"}` and the `pricing_seconds`
histogram, which includes an explicit `5.0`-second bucket. The counter records
only transitions from `pending` to a terminal state. The worker uses Celery's
single-process pool so its metrics endpoint and task counters share a process.

Prometheus scrapes all three services and evaluates rules every five seconds.
Grafana provisions the Prometheus datasource and an `Orders Observability`
dashboard with panels for terminal orders per second, p95 pricing latency, and
the share of pricing operations within five seconds. The `PricingFailures`
alert fires when the failed-order counter increases within five minutes.

Prometheus and Grafana are bound to `127.0.0.1`; worker and Forecast API metrics
remain internal to the Compose network. Grafana's admin password is stored in
the ignored local file `secrets/grafana_password.txt`; it is not included in
this report.

## Verification results

| Check | Observed result | Status |
|---|---|---|
| Compose configuration and startup | `docker compose config -q` and `docker compose up -d --build` completed successfully. | Pass |
| Service health | PostgreSQL, Redis, Prometheus, Grafana, and Forecast API reported healthy; Orders API and worker were running. | Pass |
| Prometheus targets | `orders-api`, `orders-worker`, and `forecast-api` all reported `up`. | Pass |
| Successful single-order pricing | Authenticated `POST /orders` returned `202` and `Location`; GET returned `priced`, a numeric prediction, and model version 4. | Pass |
| Structured pricing events | Logs contained JSON `pricing_started`, `pricing_succeeded`, `pricing_failed`, and Forecast `predict` events. | Pass |
| Metric exposition | `orders_total` and `pricing_seconds_bucket{le="5.0"}` were exposed; worker and Orders API metrics were scraped by Prometheus. | Pass |
| Batch pricing | A two-item batch returned two `priced` results. A 51-item batch returned `422`. | Pass |
| Authentication | An order request without a bearer token returned `401`. | Pass |
| Failure and recovery | With Forecast API stopped, a new order reached `failed`. Forecast API was restarted and all three Prometheus targets returned to `up`. | Pass |
| Failure alert | Prometheus reported `PricingFailures` as `firing` after the failed-order metric was scraped. | Pass |
| Grafana provisioning | The dashboard `Orders Observability` was found through the Grafana API; the Prometheus datasource health returned `OK`. | Pass |
| Static checks | `uv lock --check`, Python `compileall`, `git diff --check`, and workspace Pylance diagnostics completed without errors. | Pass |

The alert expression uses a five-minute range, so it can remain firing for up
to five minutes after Forecast API recovers. No PostgreSQL or Redis volumes
were deleted. Temporary test users and orders remain in the existing database.

## Step-by-step run and verification

1. Start Docker Desktop, open PowerShell in the repository folder, and start
   the stack:

   ```powershell
   docker compose up -d --build
   docker compose ps
   ```

2. Open Orders Swagger at `http://localhost:8000/docs`. Register a test user
   through `POST /auth/register`, then click **Authorize** and sign in with
   that user's credentials.

3. Submit the following JSON to `POST /orders`:

   ```json
   {
     "client_name": "Lab Five Test",
     "gr_liv_area": 2000,
     "total_bsmt_sf": 1200,
     "garage_area": 550,
     "year_built": 2000,
     "overall_qual": 8,
     "ms_zoning": "RL"
   }
   ```

   Capture the `202 Accepted` response, `pending` status, null prediction, and
   `Location` header. Then use the returned order ID in `GET /orders/{oid}`;
   wait for `priced` and capture the numeric prediction.

4. Open Prometheus at `http://localhost:9090/targets` and confirm all three
   targets are `UP`. Open Grafana at `http://localhost:3000`, sign in as
   `admin`, and open the provisioned **Orders Observability** dashboard. The
   local password is in `secrets/grafana_password.txt`; do not include it in a
   screenshot.

5. To verify the failure alert, stop Forecast API:

   ```powershell
   docker compose stop forecast-api
   ```

   Submit another authenticated `POST /orders` and check its status with
   `GET /orders/{oid}` until it becomes `failed`. In Prometheus, open
   `http://localhost:9090/alerts` and wait for `PricingFailures` to fire.

6. Restore Forecast API and verify recovery:

   ```powershell
   docker compose start forecast-api
   docker compose ps
   ```

   Wait until Forecast API is healthy and its Prometheus target is `UP`. The
   alert may remain firing until the failure leaves the five-minute query
   window.

## Screenshot evidence checklist

Save screenshots in this folder. Never include a bearer token, password,
secret-file contents, or an unredacted authorization header.

1. `1.png` — `docker compose ps`: all services running, database and monitoring
   services healthy.
2. `2.png` — Swagger `POST /orders`: `202`, `pending`, null prediction, and the
   `Location` header.
3. `3.png` — Swagger `GET /orders/{oid}` after completion: `priced` and a
   numeric prediction.
4. `4.png` — Prometheus Targets page showing all three jobs as `UP`.
5. `5.png` — Grafana **Orders Observability** dashboard with all three panels
   visible and populated.
6. `6.png` — Prometheus or Grafana alert page showing `PricingFailures` firing
   after the failed-order experiment.
7. `7.png` — Terminal showing the failure experiment and JSON
   `pricing_failed` event; do not show credentials.
8. `8.png` — Recovery evidence: Forecast API healthy and all Prometheus
   targets `UP`. If captured within five minutes, explain that the alert is
   still active because of its range window.
9. `9.png` — Batch response with two priced items; optionally include the
   oversized batch `422` and unauthenticated request `401` in a separate
   terminal capture.

## Notes

The list of control questions was not available with the project files used
for this implementation. Add their answers once the questions are provided.
