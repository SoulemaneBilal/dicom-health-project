import httpx
from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile

from dicom_health_project.services.fhir_mapper import map_metadata_to_imaging_study
from dicom_health_project.core.config import settings
from dicom_health_project.services.anonymizer import anonymize_dicom
from dicom_health_project.services.dicom_parser import (
    dicom_to_png_bytes,
    extract_metadata,
)
from dicom_health_project.services.fhir_client import (
    create_imaging_study,
    get_imaging_study,
)

from dicom_health_project.services.orthanc_client import list_studies, upload_instance

app = FastAPI(title=settings.app_name, version="0.1.0")


@app.get("/")
def root() -> dict[str, str]:
    """Basic root endpoint pointing to API docs."""
    return {"message": f"{settings.app_name} is running", "docs": "/docs"}


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.post("/dicom/metadata")
async def get_dicom_metadata(file: UploadFile = File(...)) -> dict:
    """Upload a DICOM file and return key metadata tags."""
    try:
        content = await file.read()
        return extract_metadata(content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid DICOM file: {exc}") from exc


@app.post("/dicom/preview")
async def preview_dicom(file: UploadFile = File(...)) -> Response:
    """Upload a DICOM file and return a PNG preview image."""
    try:
        content = await file.read()
        png_bytes = dicom_to_png_bytes(content)
        return Response(content=png_bytes, media_type="image/png")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Preview generation failed: {exc}") from exc


@app.post("/dicom/anonymize")
async def anonymize_dicom_file(file: UploadFile = File(...)) -> Response:
    """Upload a DICOM file and return an anonymized .dcm file."""
    try:
        content = await file.read()
        anon_bytes = anonymize_dicom(content)
        return Response(
            content=anon_bytes,
            media_type="application/dicom",
            headers={"Content-Disposition": "attachment; filename=anonymized.dcm"},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Anonymization failed: {exc}") from exc


@app.post("/dicom/upload-to-pacs")
async def upload_to_pacs(
    file: UploadFile = File(...),
    anonymize: bool = Query(default=True, description="Anonymize PHI tags before uploading"),
) -> dict:
    """Anonymize (optional) and push a DICOM file to the Orthanc PACS server."""
    try:
        content = await file.read()
        payload = anonymize_dicom(content) if anonymize else content
        result = await upload_instance(payload)
        return {
            "status": "uploaded",
            "anonymized": anonymize,
            "orthanc": result,
        }
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Orthanc communication error: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Upload failed: {exc}") from exc


@app.get("/pacs/studies")
async def get_pacs_studies() -> list[dict]:
    """List all studies currently stored in Orthanc."""
    try:
        return await list_studies()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Orthanc communication error: {exc}") from exc

@app.post("/dicom/to-fhir")
async def convert_dicom_to_fhir(
    file: UploadFile = File(...),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Upload a DICOM file and return an HL7 FHIR R4 ImagingStudy resource."""
    try:
        content = await file.read()
        metadata = extract_metadata(content)
        return map_metadata_to_imaging_study(metadata, patient_fhir_ref=patient_ref)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"FHIR conversion failed: {exc}"
        ) from exc

@app.post("/dicom/publish-to-fhir")
async def publish_dicom_to_fhir(
    file: UploadFile = File(...),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Extract DICOM metadata, map to FHIR ImagingStudy, and POST it to HAPI FHIR."""
    try:
        content = await file.read()
        metadata = extract_metadata(content)
        imaging_study = map_metadata_to_imaging_study(
            metadata, patient_fhir_ref=patient_ref
        )
        return await create_imaging_study(imaging_study)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"HAPI FHIR communication error: {exc}"
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"FHIR publish failed: {exc}"
        ) from exc


@app.get("/fhir/imaging-studies/{fhir_id}")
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

@app.post("/dicom/ingest")
async def ingest_dicom_pipeline(
    file: UploadFile = File(...),
    anonymize: bool = Query(
        default=True,
        description="Anonymize PHI tags before uploading to Orthanc and FHIR",
    ),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Full ingestion pipeline: anonymize -> Orthanc PACS -> HAPI FHIR ImagingStudy."""
    try:
        raw_bytes = await file.read()
        processed_bytes = anonymize_dicom(raw_bytes) if anonymize else raw_bytes
        metadata = extract_metadata(processed_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"DICOM processing failed: {exc}"
        ) from exc

    # 1. Push to Orthanc
    try:
        orthanc_result = await upload_instance(processed_bytes)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Orthanc upload failed: {exc}",
        ) from exc

    # 2. Map metadata to FHIR ImagingStudy and publish to HAPI FHIR
    imaging_study = map_metadata_to_imaging_study(
        metadata, patient_fhir_ref=patient_ref
    )
    try:
        fhir_result = await create_imaging_study(imaging_study)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "error": f"HAPI FHIR publish failed: {exc}",
                "note": "DICOM instance was uploaded to Orthanc successfully.",
                "orthanc": orthanc_result,
            },
        ) from exc

    return {
        "status": "ingested",
        "anonymized": anonymize,
        "patient_id_used": metadata.get("patient_id"),
        "orthanc": orthanc_result,
        "fhir": {
            "fhir_id": fhir_result.get("fhir_id"),
            "location": fhir_result.get("location"),
        },
    }
