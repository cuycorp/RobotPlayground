FROM python:3.12-slim
ARG LEROBOT_VERSION=0.7.0
RUN apt-get update && apt-get install -y --no-install-recommends \
      gcc libc6-dev linux-libc-dev \
      ffmpeg libgl1 libglib2.0-0 usbutils v4l-utils psmisc \
  && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN uv pip install --system --torch-backend=cpu \
      "lerobot[feetech,core-scripts,training,remote]==${LEROBOT_VERSION}" \
      fastapi uvicorn pyudev typer pydantic pyyaml pytest
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN uv pip install --system --no-deps -e .
RUN useradd --create-home --uid 1000 rp
USER rp
