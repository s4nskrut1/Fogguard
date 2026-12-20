"""AWS Lambda entrypoints for FogGuard serverless architecture.

Handlers:
- api_handler.handler       -> API Gateway HTTP API (via Mangum wrapping FastAPI)
- ingest_handler.handler    -> EventBridge scheduled weather ingestion + scoring + alerts
- score_handler.handler     -> On-demand risk reassessment for a single corridor
- forecast_handler.handler  -> Refresh forecast trend summaries across all corridors
"""
