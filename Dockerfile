FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN pip install --no-cache-dir uv

# Copy dependency definitions first for better layer caching
COPY pyproject.toml uv.lock README.md ./

# Install production dependencies without development tools
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source
COPY . .

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]