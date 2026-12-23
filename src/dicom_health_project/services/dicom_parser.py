import io
from typing import Any

import numpy as np
import pydicom
from PIL import Image


def extract_metadata(dcm_bytes: bytes) -> dict[str, Any]:
    """Extract key non-pixel metadata tags from a DICOM file."""
    ds = pydicom.dcmread(io.BytesIO(dcm_bytes), stop_before_pixels=True)

    return {
        "patient_id": str(getattr(ds, "PatientID", "")),
        "patient_name": str(getattr(ds, "PatientName", "")),
        "study_instance_uid": str(getattr(ds, "StudyInstanceUID", "")),
        "series_instance_uid": str(getattr(ds, "SeriesInstanceUID", "")),
        "sop_instance_uid": str(getattr(ds, "SOPInstanceUID", "")),
        "modality": str(getattr(ds, "Modality", "")),
        "study_date": str(getattr(ds, "StudyDate", "")),
        "rows": int(getattr(ds, "Rows", 0)),
        "columns": int(getattr(ds, "Columns", 0)),
        "pixel_spacing": [float(x) for x in getattr(ds, "PixelSpacing", [])],
    }


def dicom_to_png_bytes(dcm_bytes: bytes) -> bytes:
    """Convert the pixel array of a DICOM file to a normalized PNG image."""
    ds = pydicom.dcmread(io.BytesIO(dcm_bytes))
    pixel_array = ds.pixel_array.astype(np.float32)

    # Apply rescale slope/intercept if present (common in CT/DX)
    slope = float(getattr(ds, "RescaleSlope", 1.0))
    intercept = float(getattr(ds, "RescaleIntercept", 0.0))
    pixel_array = pixel_array * slope + intercept

    # Min-max normalization to 0-255 for web preview
    min_val, max_val = np.min(pixel_array), np.max(pixel_array)
    if max_val > min_val:
        normalized = (pixel_array - min_val) / (max_val - min_val) * 255.0
    else:
        normalized = np.zeros_like(pixel_array)

    image = Image.fromarray(normalized.astype(np.uint8))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
