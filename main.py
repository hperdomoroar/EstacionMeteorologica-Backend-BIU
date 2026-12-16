import os
from datetime import UTC, date, datetime

from fastapi import Depends, FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import get_db
from modelo import DatosSensor, MedicionActualizar, MedicionCrear, MedicionRespuesta, Sensor, utc_now_naive
from security import (
    create_access_token,
    jwt_expiration_seconds,
    require_permission,
    verify_key,
)

app = FastAPI(
    title="BIU | Estación Meteorológica",
    version="1.0.0",
    description="API para la estación meteorológica de la Universidad de Ibagué.",
)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/")
def estado():
    return {"estado": "API iniciada", "docs": "/docs"}


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sensor_id: str = Field(min_length=1, max_length=50)
    clave: str = Field(min_length=1, max_length=4096)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


@app.post("/api/auth/token", response_model=TokenResponse, tags=["Autenticación"])
def emitir_token(body: TokenRequest, db: Session = Depends(get_db)):
    sensor = db.get(Sensor, body.sensor_id)
    if sensor is None or not sensor.activo or not verify_key(body.clave, sensor.clave_hash):
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    expires_in = jwt_expiration_seconds()
    access_token = create_access_token(sensor.sensor_id, sensor.permisos, expires_in)
    return TokenResponse(access_token=access_token, expires_in=expires_in)


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


@app.post(
    "/api/lecturas",
    response_model=MedicionRespuesta,
    status_code=201,
    tags=["Lecturas"],
    summary="Registrar una lectura del dispositivo autenticado",
)
def crear_lectura(
    body: MedicionCrear,
    sensor: Sensor = Depends(require_permission("lecturas:crear")),
    db: Session = Depends(get_db),
):
    lectura = DatosSensor(
        sensor_id=sensor.sensor_id,
        temperatura=body.temperatura,
        humedad=body.humedad,
        fecha_hora=utc_now_naive(),
    )
    db.add(lectura)
    db.commit()
    db.refresh(lectura)
    return lectura


@app.get(
    "/api/lecturas",
    response_model=list[MedicionRespuesta],
    tags=["Lecturas"],
    summary="Consultar públicamente el historial de un dispositivo",
)
def listar_lecturas(
    sensor_id: str = Query(..., min_length=1, max_length=50),
    desde: datetime | None = Query(None, description="Fecha y hora UTC inicial, inclusiva."),
    hasta: datetime | None = Query(None, description="Fecha y hora UTC final, inclusiva."),
    limite: int = Query(20, ge=1, le=200),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    if desde is not None and hasta is not None and _utc_naive(desde) > _utc_naive(hasta):
        raise HTTPException(status_code=422, detail="desde no puede ser posterior a hasta")
    query = select(DatosSensor).where(DatosSensor.sensor_id == sensor_id)
    if desde is not None:
        query = query.where(DatosSensor.fecha_hora >= _utc_naive(desde))
    if hasta is not None:
        query = query.where(DatosSensor.fecha_hora <= _utc_naive(hasta))
    query = query.order_by(DatosSensor.fecha_hora.desc(), DatosSensor.id.desc())
    query = query.limit(limite).offset(desplazamiento)
    return db.scalars(query).all()


@app.get(
    "/api/lecturas/ultima",
    response_model=MedicionRespuesta,
    tags=["Lecturas"],
    summary="Consultar públicamente la última lectura de un dispositivo",
)
def ultima_lectura(
    sensor_id: str = Query(..., min_length=1, max_length=50),
    db: Session = Depends(get_db),
):
    query = (
        select(DatosSensor)
        .where(DatosSensor.sensor_id == sensor_id)
        .order_by(DatosSensor.fecha_hora.desc(), DatosSensor.id.desc())
        .limit(1)
    )
    lectura = db.scalars(query).first()
    if lectura is None:
        raise HTTPException(status_code=404, detail="El dispositivo aún no tiene lecturas")
    return lectura


class PromedioDiario(BaseModel):
    fecha: date
    temperatura_promedio: float
    humedad_promedio: float


@app.get(
    "/api/lecturas/promedios",
    response_model=list[PromedioDiario],
    tags=["Lecturas"],
    summary="Obtener públicamente promedios diarios por dispositivo",
)
def promedios_diarios(
    sensor_id: str = Query(..., min_length=1, max_length=50),
    db: Session = Depends(get_db),
):
    dia = func.date(DatosSensor.fecha_hora)
    query = (
        select(
            dia.label("fecha"),
            func.avg(DatosSensor.temperatura).label("temperatura_promedio"),
            func.avg(DatosSensor.humedad).label("humedad_promedio"),
        )
        .where(DatosSensor.sensor_id == sensor_id)
        .group_by(dia)
        .order_by(dia.desc())
    )
    return [PromedioDiario.model_validate(row._mapping) for row in db.execute(query).all()]


@app.patch(
    "/api/lecturas/{id}",
    response_model=MedicionRespuesta,
    tags=["Lecturas"],
    summary="Actualizar parcialmente una lectura propia",
)
def actualizar_lectura(
    body: MedicionActualizar,
    id: int = Path(gt=0),
    sensor: Sensor = Depends(require_permission("lecturas:actualizar")),
    db: Session = Depends(get_db),
):
    query = select(DatosSensor).where(
        DatosSensor.id == id,
        DatosSensor.sensor_id == sensor.sensor_id,
    )
    lectura = db.scalars(query).first()
    if lectura is None:
        raise HTTPException(status_code=404, detail="Lectura inexistente")
    for campo, valor in body.model_dump(exclude_unset=True).items():
        setattr(lectura, campo, valor)
    lectura.fecha_modificacion = utc_now_naive()
    db.commit()
    db.refresh(lectura)
    return lectura
