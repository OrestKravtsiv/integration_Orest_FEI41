from prometheus_client import Counter, Histogram

orders_total = Counter(
    "orders_total",
    "Orders that reached a terminal pricing status.",
    labelnames=("status",),
)

pricing_seconds = Histogram(
    "pricing_seconds",
    "Wall time spent pricing one order, in seconds.",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5.0, 10.0),
)

for _status in ("priced", "failed"):
    orders_total.labels(status=_status)
