from typing import Any

import httpx

from dicom_health_project.core.config import settings


async def upload_instance(dcm_bytes: bytes) -> dict[str, Any]:
    """Upload a DICOM file (bytes) to Orthanc via its REST API."""
    url = f"{settings.orthanc_url.rstrip('/')}/instances"
    auth = (settings.orthanc_username, settings.orthanc_password)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            url,
            content=dcm_bytes,
            headers={"Content-Type": "application/dicom"},
            auth=auth,
        )
        response.raise_for_status()
        return response.json()


async def list_studies() -> list[dict[str, Any]]:
    """Return expanded metadata for all studies stored in Orthanc."""
    url = f"{settings.orthanc_url.rstrip('/')}/studies?expand"
    auth = (settings.orthanc_username, settings.orthanc_password)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, auth=auth)
        response.raise_for_status()
        return response.json()
