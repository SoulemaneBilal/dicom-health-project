FROM python:3.13-slim

# Copy uv binary directly from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Install dependencies first (better Docker layer caching)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source and install the project itself
COPY src/ ./src/
COPY README.md ./
RUN uv sync --frozen --no-dev

# Expose FastAPI port
EXPOSE 8000

CMD ["uv", "run", "--no-dev", "uvicorn", "dicom_health_project.main:app", "--host", "0.0.0.0", "--port", "8000"]
