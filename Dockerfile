FROM python:3.12 AS builder
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim AS runtime
WORKDIR /project
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY --from=builder /opt/venv /opt/venv
COPY app/ app/
COPY scripts/ scripts/
RUN useradd --create-home delivery
USER delivery
CMD ["python", "-m", "scripts.create_schema"]
