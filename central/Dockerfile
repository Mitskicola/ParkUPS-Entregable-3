
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY central/ ./central/
COPY comun/ ./comun/

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 5000/tcp
EXPOSE 5001/tcp
EXPOSE 6000/udp

CMD ["python", "-m", "central.servidor"]
