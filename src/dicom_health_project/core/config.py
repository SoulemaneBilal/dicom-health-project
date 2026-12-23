from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "DICOM Health API"
    orthanc_url: str = "http://localhost:8042"
    orthanc_username: str = "orthanc"
    orthanc_password: str = "orthanc"
    fhir_base_url: str = "https://hapi.fhir.org/baseR4"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
