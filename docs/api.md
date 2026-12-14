# API reference

FastAPI publishes interactive OpenAPI docs at `/docs`. See the endpoint table in the root README. Validation errors return HTTP 422; unsupported/empty receipt extraction returns HTTP 422; oversized receipt uploads return HTTP 422 with a clear message. Health and version endpoints are `/health` and `/version`.
