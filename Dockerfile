FROM python:3.13-slim

# ==========================================================
# WORKING DIRECTORY
# ==========================================================

WORKDIR /app


# ==========================================================
# PYTHON ENVIRONMENT
# ==========================================================

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1


# ==========================================================
# INSTALL PYTHON DEPENDENCIES
# ==========================================================

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


# ==========================================================
# APPLICATION SOURCE
# ==========================================================

# Alembic configuration must be available at /app/alembic.ini
# because Alembic is executed from /app inside the container.

COPY alembic.ini .

COPY backend ./backend


# ==========================================================
# API PORT
# ==========================================================

EXPOSE 8000


# ==========================================================
# START FASTAPI
# ==========================================================

CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8000"]