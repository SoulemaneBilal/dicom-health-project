import httpx
from fastapi import APIRouter, HTTPException

from dicom_health_project.services.fhir_client import get_imaging_study

router = APIRouter(prefix="/fhir", tags=["FHIR"])


@router.get("/imaging-studies/{fhir_id}")
async def fetch_imaging_study(fhir_id: str) -> dict:
    """Retrieve a previously published ImagingStudy from HAPI FHIR."""
    try:
        return await get_imaging_study(fhir_id)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"HAPI FHIR returned {exc.response.status_code}",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"HAPI FHIR communication error: {exc}"
        ) from exc
