"""Standalone HTTP entrypoint for the 6 OpsSentinel AI local demonstration microservices."""

from fastapi import FastAPI

app = FastAPI(title="OpsSentinel Demo Microservices Mesh", version="0.2.0")

SERVICES = [
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "mock-payment-service",
    "notification-service",
]


@app.get("/health")
def mesh_health():
    return {"status": "ok", "services": SERVICES}


@app.get("/services/{service_name}/health")
def service_health(service_name: str):
    if service_name not in SERVICES:
        return {"status": "unknown", "service": service_name}
    return {"status": "healthy", "service": service_name}
