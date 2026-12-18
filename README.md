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

2. Copia `.env.example` como `.env` y configura `DB_PASSWORD` para el usuario `estacion_app`. Para MySQL local deja `DB_SSL_CA` vacío. Para RDS, configura `DB_SSL_CA` con la ruta al bundle CA de confianza de RDS; al configurarla, PyMySQL exige certificado válido y verifica que el hostname de `DB_HOST` coincida con el certificado.
3. Inicia la API:

   ```sh
   uvicorn main:app --reload
   ```

La ruta raíz está en `/` y Swagger en `/docs`. Las tablas deben existir previamente; la aplicación no crea ni modifica el esquema.

### HTTPS en Elastic Beanstalk

La configuración versionada sirve `/.well-known/acme-challenge/` desde `/var/www/certbot` mediante `.platform/nginx/conf.d/elasticbeanstalk/01_acme.conf`. El hook `.platform/hooks/postdeploy/10-configure-https.sh` asegura que exista el webroot y solo instala `/etc/nginx/conf.d/https.conf` cuando existen el certificado y la clave en `/etc/letsencrypt/live/16.59.194.13/`. La plantilla del bloque TLS está en `deploy/nginx/https.conf`, fuera de `.platform/nginx` para evitar que EB la cargue antes de comprobar los certificados.

Si falta cualquiera de los archivos, el hook elimina el bloque HTTPS administrado por este despliegue y conserva el servicio HTTP de Elastic Beanstalk. Valida el resultado con `nginx -t`; ante error restaura la configuración HTTPS anterior. Cuando la validación pasa, recarga Nginx. HTTPS también requiere que la instancia tenga Certbot, certificado y clave instalados y que las reglas de red permitan el puerto 443.

En la instancia actual, Certbot renueva automáticamente mediante systemd. La renovación debe recargar Nginx para que use el certificado renovado. La configuración de Certbot, su temporizador systemd, el certificado y la clave son estado local de EC2 y no se copian con el paquete de CodePipeline. Si Elastic Beanstalk reemplaza la instancia, HTTP seguirá operativo, pero HTTPS permanecerá desactivado hasta reinstalar Certbot y obtener/configurar el certificado mediante el procedimiento operativo existente. Este repositorio no automatiza la instalación de Certbot ni almacena certificados, claves privadas o credenciales.

## Elastic Beanstalk

`requirements.txt` incluye FastAPI, Uvicorn, SQLAlchemy y PyMySQL; `Procfile` inicia la aplicación web en el puerto 8000, que usa el proxy de Elastic Beanstalk. Para AWS, configura `DB_SSL_CA=certs/global-bundle.pem` y las demás variables de conexión en el entorno EB. El bundle oficial de CA de Amazon RDS está versionado en `certs/global-bundle.pem`. Mantén contraseñas y otros secretos fuera del repositorio.

## Despliegue automatizado con CodePipeline

Configura AWS CodePipeline para tomar el código de la rama `sem6-backend` y desplegarlo en el entorno de Elastic Beanstalk. El paquete de la aplicación debe incluir `Procfile`, `requirements.txt`, los módulos Python y `certs/global-bundle.pem` en la raíz; CodePipeline entrega el paquete al entorno EB en cada ejecución. Define las variables de `.env.example` en la configuración del entorno EB, incluyendo `DB_SSL_CA=certs/global-bundle.pem`; no incluyas archivos `.env` ni credenciales en el repositorio. Para usar Amazon RDS MySQL de forma privada, conecta EB y RDS a la red privada correspondiente y permite el acceso al puerto MySQL desde el grupo de seguridad de EB al de RDS. La aplicación verifica el certificado y la identidad del servidor MySQL mediante el bundle de CA.
