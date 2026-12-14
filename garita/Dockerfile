
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY garita/ ./garita/
COPY comun/ ./comun/

RUN chown -R appuser:appuser /app

USER appuser

CMD ["python", "-m", "garita.garita"]
