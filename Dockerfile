FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home demo
COPY backend/app ./app
COPY shared /srv/shared
COPY --from=ui /ui/dist /srv/frontend/dist
RUN mkdir data && chown demo data
USER demo
EXPOSE 10000
CMD ["sh","-c","exec python -m uvicorn app.serve:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --limit-concurrency 48"]
