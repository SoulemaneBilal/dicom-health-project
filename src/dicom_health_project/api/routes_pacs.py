import httpx
from fastapi import APIRouter, HTTPException

from dicom_health_project.services.orthanc_client import list_studies

router = APIRouter(prefix="/pacs", tags=["PACS"])


@router.get("/studies")
async def get_pacs_studies() -> list[dict]:
    """List all studies currently stored in Orthanc."""
    try:
        return await list_studies()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"Orthanc communication error: {exc}"
        ) from exc
