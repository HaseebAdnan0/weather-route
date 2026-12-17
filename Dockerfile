FROM node:24-slim AS frontend
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 DJANGO_DEBUG=false FRONTEND_DIR=/app/dist
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/dist ./dist
USER nobody
EXPOSE 8000
# One process, so every request shares the in-memory cache. Requests
# spend their time waiting on APIs, which threads handle well.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "16", "--timeout", "90", "--worker-tmp-dir", "/dev/shm"]
