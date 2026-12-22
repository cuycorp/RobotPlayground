FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      curl openssh-client rsync socat netcat-openbsd procps \
  && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN uv pip install --system "skypilot[nebius]==0.15.0"     # add ",runpod" for RunPod
ENV SKYPILOT_DISABLE_USAGE_COLLECTION=1
RUN useradd --create-home --uid 1000 rp
USER rp
RUN mkdir -p /home/rp/.sky
WORKDIR /gpu
COPY prices.py train.yaml ./
CMD ["python", "prices.py"]
