import io
import uuid

import pydicom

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
    """Remove common identifying PHI tags and replace PatientID."""
    ds = pydicom.dcmread(io.BytesIO(dcm_bytes))

    for tag_name in PHI_TAGS_TO_CLEAR:
        if tag_name in ds:
            setattr(ds, tag_name, "")

    ds.PatientID = pseudo_id or f"ANON-{uuid.uuid4().hex[:8].upper()}"

    output = io.BytesIO()
    ds.save_as(output, write_like_original=False)
    return output.getvalue()
