from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydicom.data import get_testdata_file

from dicom_health_project.main import app


@pytest.fixture(scope="session")
def sample_dicom_bytes() -> bytes:
    """Return raw bytes of pydicom's built-in CT_small.dcm test file."""
    path = Path(get_testdata_file("CT_small.dcm"))
    return path.read_bytes()


@pytest.fixture
def client() -> TestClient:
    """Provide a FastAPI TestClient instance."""
    return TestClient(app)
