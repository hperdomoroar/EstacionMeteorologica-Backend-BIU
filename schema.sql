CREATE DATABASE IF NOT EXISTS estacion_meteorologica
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE estacion_meteorologica;

CREATE TABLE IF NOT EXISTS sensores (
  sensor_id VARCHAR(50) NOT NULL,
  tipo_sensor VARCHAR(30) NULL,
  descripcion VARCHAR(255) NULL,
  clave_hash VARCHAR(255) NOT NULL,
  activo BOOLEAN NOT NULL,
  permisos JSON NOT NULL,
  PRIMARY KEY (sensor_id)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS datos_sensores (
  id BIGINT NOT NULL AUTO_INCREMENT,
  sensor_id VARCHAR(50) NOT NULL,
  temperatura DECIMAL(5,2) NOT NULL,
  humedad DECIMAL(5,2) NOT NULL,
  fecha_hora DATETIME NOT NULL COMMENT 'UTC; supplied by the application',
  fecha_modificacion DATETIME NULL DEFAULT NULL
    COMMENT 'UTC; remains NULL until the application updates the measurement',
  PRIMARY KEY (id),
  CONSTRAINT chk_datos_sensores_temperatura
    CHECK (temperatura >= -40.00 AND temperatura <= 80.00),
  CONSTRAINT chk_datos_sensores_humedad
    CHECK (humedad >= 0.00 AND humedad <= 100.00),
  CONSTRAINT fk_datos_sensores_sensor
    FOREIGN KEY (sensor_id)
    REFERENCES sensores (sensor_id)
    ON UPDATE CASCADE
    ON DELETE RESTRICT,
  INDEX idx_datos_sensores_sensor_fecha (sensor_id, fecha_hora)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
