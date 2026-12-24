from fastapi import FastAPI

from dicom_health_project.api.routes_dicom import router as dicom_router
from dicom_health_project.api.routes_fhir import router as fhir_router
from dicom_health_project.api.routes_pacs import router as pacs_router
from dicom_health_project.core.config import settings

app = FastAPI(title=settings.app_name, version="0.1.0")

app.include_router(dicom_router)
app.include_router(pacs_router)
app.include_router(fhir_router)


@app.get("/")
def root() -> dict[str, str]:
    """Basic root endpoint pointing to API docs."""
    return {"message": f"{settings.app_name} is running", "docs": "/docs"}


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
