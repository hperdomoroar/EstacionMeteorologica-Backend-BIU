# Estación Meteorológica BIU — Backend

API construida con FastAPI, SQLAlchemy y MySQL. La estructura de datos existente está descrita en `schema.sql`.

`GET /api/lecturas`, `GET /api/lecturas/ultima` y `GET /api/lecturas/promedios` son públicos y requieren `sensor_id`; el listado conserva `desde`, `hasta`, `limite` y `desplazamiento`. `POST` y `PATCH` requieren JWT, permisos y aislamiento por dispositivo. CORS se configura con `CORS_ORIGINS` (por defecto `http://localhost:5173`). La colección de Semana 5 se conserva; `postman/Semana6-Public-API.postman_collection.json` verifica las consultas públicas y los rechazos de escritura sin JWT.

## Ejecución local

1. Crea y activa el entorno virtual con Python 3.12:

   ```sh
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copia `.env.example` como `.env` y configura `DB_PASSWORD` para el usuario `estacion_app`.
3. Inicia la API:

   ```sh
   uvicorn main:app --reload
   ```

La ruta raíz está en `/` y Swagger en `/docs`. Las tablas deben existir previamente; la aplicación no crea ni modifica el esquema.
