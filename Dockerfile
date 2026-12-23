# The screens: built here, so the laptop needs no Node.
FROM node:24-alpine AS screens
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM screens AS screens-test
RUN npm test

FROM python:3.12-slim AS app
ARG LEROBOT_VERSION=0.7.0
RUN apt-get update && apt-get install -y --no-install-recommends \
      gcc libc6-dev linux-libc-dev \
      ffmpeg libgl1 libglib2.0-0 usbutils v4l-utils psmisc \
  && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN uv pip install --system --torch-backend=cpu \
      "lerobot[feetech,core-scripts,training,remote]==${LEROBOT_VERSION}" \
      fastapi uvicorn pyudev typer pydantic pyyaml pytest httpx2
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN uv pip install --system --no-deps -e .
COPY --from=screens /frontend/dist ./screens
RUN useradd --create-home --uid 1000 rp
USER rp
CMD ["rp", "serve"]
