from typing import Any

import httpx

from dicom_health_project.core.config import settings


async def create_imaging_study(resource: dict[str, Any]) -> dict[str, Any]:
    """Send an ImagingStudy resource to a HAPI FHIR server and return its ID and payload."""
    url = f"{settings.fhir_base_url.rstrip('/')}/ImagingStudy"
    headers = {
        "Content-Type": "application/fhir+json",
        "Accept": "application/fhir+json",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, json=resource, headers=headers)
        response.raise_for_status()
        data = response.json()

        return {
            "fhir_id": data.get("id"),
            "location": response.headers.get("Content-Location")
            or response.headers.get("Location"),
            "resource": data,
        }


async def get_imaging_study(fhir_id: str) -> dict[str, Any]:
    """Fetch a stored ImagingStudy resource by its FHIR ID."""
    url = f"{settings.fhir_base_url.rstrip('/')}/ImagingStudy/{fhir_id}"
    headers = {"Accept": "application/fhir+json"}

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.json()
