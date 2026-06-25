FROM python:3.11-slim

LABEL maintainer="Projeto Academico - Cifra de Playfair"
LABEL container.role="Eve (Atacante)"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5001

ENV PYTHONUNBUFFERED=1

CMD ["python", "app.py"]
