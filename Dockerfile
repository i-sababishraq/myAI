FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=3100

WORKDIR /app

COPY services/api/requirements.txt /app/services/api/requirements.txt
RUN pip install --no-cache-dir -r /app/services/api/requirements.txt

COPY services /app/services
COPY web /app/web

EXPOSE 3100

CMD ["sh", "-c", "uvicorn services.api.app:app --host 0.0.0.0 --port ${PORT:-3100}"]
