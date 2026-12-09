FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# El contexto de build es la raíz del repo (ver docker-compose.yml).
# Se copia el paquete `backend/` completo para que los imports relativos
# (`from .db import ...`) funcionen con `backend.main:app`.
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend

# /data lo monta docker-compose (BD SQLite + uploads)
ENV DATABASE_URL=sqlite:////data/rutasegura.db \
    UPLOADS_DIR=/data/uploads

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
