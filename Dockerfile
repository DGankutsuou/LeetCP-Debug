FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        python3 \
        python3-venv \
        gcc \
        libc6-dev \
        nasm \
    && ARCH="$(dpkg --print-architecture)" \
    && if [ "$ARCH" = "arm64" ] || [ "$ARCH" = "aarch64" ]; then \
        apt-get install -y --no-install-recommends \
            gcc-x86-64-linux-gnu \
            libc6-dev-amd64-cross \
            qemu-user-static; \
    fi \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd --create-home --shell /bin/bash runner

WORKDIR /app

# Install Python dependencies inside a virtual environment
COPY requirements.txt /app/requirements.txt
RUN python3 -m venv /app/.venv \
    && /app/.venv/bin/pip install --no-cache-dir -r /app/requirements.txt

# Copy application code
COPY main.py runner.py /app/
COPY challenges /app/challenges
COPY static /app/static

RUN chown -R runner:runner /app

USER runner

EXPOSE 8000

CMD ["/app/.venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
