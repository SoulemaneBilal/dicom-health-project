import io
import uuid

import pydicom
from pydicom.uid import generate_uid

PHI_TAGS_TO_CLEAR = [
    "PatientName",
    "PatientBirthDate",
    "PatientAddress",
    "PatientTelephoneNumbers",
    "InstitutionName",
    "ReferringPhysicianName",
    "PerformingPhysicianName",
]


def anonymize_dicom(dcm_bytes: bytes, pseudo_id: str | None = None) -> bytes:
    """Remove common identifying PHI tags, set pseudo PatientID, and regenerate UIDs."""
    ds = pydicom.dcmread(io.BytesIO(dcm_bytes))

    for tag_name in PHI_TAGS_TO_CLEAR:
        if tag_name in ds:
            setattr(ds, tag_name, "")

    ds.PatientID = pseudo_id or f"ANON-{uuid.uuid4().hex[:8].upper()}"

    # Regenerate UIDs to prevent WADO-RS collisions in Orthanc
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()
    ds.SOPInstanceUID = generate_uid()
    if hasattr(ds, "file_meta") and ds.file_meta is not None:
        ds.file_meta.MediaStorageSOPInstanceUID = ds.SOPInstanceUID

    output = io.BytesIO()
    ds.save_as(output, enforce_file_format=True)
    return output.getvalue()
