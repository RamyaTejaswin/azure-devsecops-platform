# Stage 1: install the packages
FROM python:3.11-slim AS builder
RUN pip install --no-cache-dir --prefix=/install fastapi uvicorn

# Stage 2: only what the app needs to run
FROM python:3.11-slim
RUN pip uninstall -y setuptools wheel
WORKDIR /app
COPY --from=builder /install /usr/local
COPY main.py .
EXPOSE 8002
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"]
