# Estación Meteorológica BIU — Backend

API construida con FastAPI, SQLAlchemy y MySQL. La estructura de datos existente está descrita en `schema.sql`.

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
