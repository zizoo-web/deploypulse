# DeployPulse container image, built in two stages.
#
# Stage 1 ("builder") installs the Python libraries into a virtual environment.
# Stage 2 copies only that environment and the app code into a clean image,
# so pip, its cache and build leftovers never end up in the final image.

# ---------- Stage 1: install the libraries ----------
FROM python:3.14-slim AS builder
WORKDIR /build
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# ---------- Stage 2: the image that actually runs ----------
FROM python:3.14-slim
# Create an unprivileged user: the app does not need root.
RUN useradd --create-home --uid 10001 pulse
WORKDIR /srv
COPY --from=builder /venv /venv
COPY app ./app

ENV PATH="/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER pulse
EXPOSE 8000

# Docker asks /health every 20 s; 3 failures in a row = "unhealthy".
# The slim image has no curl, so Python itself makes the request.
HEALTHCHECK --interval=20s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

# --no-access-log: the app writes its own JSON line per request.
# --log-level warning: hide uvicorn's plain-text start-up lines, so every log line is JSON.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-level", "warning"]
