from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import BigInteger, Boolean, ForeignKey, JSON, Numeric, String, text
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


def utc_now_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Sensor(Base):
    __tablename__ = "sensores"

    sensor_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    tipo_sensor: Mapped[str | None] = mapped_column(String(30))
    descripcion: Mapped[str | None] = mapped_column(String(255))
    clave_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False)
    permisos: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class DatosSensor(Base):
    __tablename__ = "datos_sensores"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sensor_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("sensores.sensor_id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False
    )
    temperatura: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    humedad: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    fecha_hora: Mapped[datetime] = mapped_column(DATETIME, nullable=False, default=utc_now_naive)
    fecha_modificacion: Mapped[datetime | None] = mapped_column(
        DATETIME, nullable=True, onupdate=utc_now_naive
    )


class MedicionBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("temperatura", "humedad", mode="before", check_fields=False)
    @classmethod
    def solo_valores_numericos(cls, valor: object) -> object:
        if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
            raise ValueError("Debe ser un valor numérico finito")
        return valor


class MedicionCrear(MedicionBase):
    temperatura: float = Field(ge=-40, le=80, allow_inf_nan=False)
    humedad: float = Field(ge=0, le=100, allow_inf_nan=False)


class MedicionActualizar(MedicionBase):
    temperatura: float | None = Field(default=None, ge=-40, le=80, allow_inf_nan=False)
    humedad: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)

    @model_validator(mode="after")
    def validar_campos(self):
        if not self.model_fields_set:
            raise ValueError("Indique al menos un campo para actualizar")
        if any(getattr(self, campo) is None for campo in self.model_fields_set):
            raise ValueError("Los valores nulos no están permitidos")
        return self


class MedicionRespuesta(MedicionBase):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    sensor_id: str
    temperatura: float = Field(ge=-40, le=80, allow_inf_nan=False)
    humedad: float = Field(ge=0, le=100, allow_inf_nan=False)
    fecha_hora: datetime
    fecha_modificacion: datetime | None
