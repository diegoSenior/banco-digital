# Imagen base ligera de Python 3.11
FROM python:3.11-slim

# Evita archivos .pyc, habilita salida de logs sin búfer y fija la zona horaria CDMX
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Mexico_City

# Instala tzdata para soporte completo de zoneinfo (America/Mexico_City) en imagen slim
RUN apt-get update && \
    apt-get install -y --no-install-recommends tzdata && \
    ln -snf /usr/share/zoneinfo/America/Mexico_City /etc/localtime && \
    echo "America/Mexico_City" > /etc/timezone && \
    rm -rf /var/lib/apt/lists/*

# Directorio de trabajo dentro del contenedor
WORKDIR /app

# Instala primero las dependencias para aprovechar la caché de capas de Docker
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copia el código fuente de la aplicación
COPY app ./app

# Expone el puerto estándar de FastAPI
EXPOSE 8000

# Comando de inicio del servidor ASGI
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
