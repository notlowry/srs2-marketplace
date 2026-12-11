FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements.lock.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 120 --retries 5 -r requirements.lock.txt
COPY shared shared
COPY proto proto
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. proto/marketplace.proto
COPY services services
COPY migrations migrations
COPY scripts scripts
COPY tests tests
COPY pytest.ini pytest.ini
COPY docs/schema.json docs/schema.json
RUN useradd --uid 10001 --create-home marketplace
USER marketplace
CMD ["python", "-m", "shared.server"]
