import os
import resource
import time
import psutil
import pyodbc
from fastapi import FastAPI, File, HTTPException, UploadFile

app = FastAPI(title="Spike Técnico FastAPI - ING-0.4")

MASTER_CONN_STR = os.getenv("MASTER_CONN_STR")
SQL_CONN_STR = os.getenv("SQL_CONN_STR")
STAGING_DIR = "/tmp/staging"
CHUNK_SIZE = 1024 * 1024  # 1 MB


def get_memory_metrics() -> dict:
    """ Obtiene la actual y maxima cantidad de memoria usada"""
    process = psutil.Process(os.getpid())
    current_rss_mb = process.memory_info().rss / (1024 * 1024)
    # En Linux ru_maxrss se devuelve en KiB
    peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    return {
        "ram_actual_mb": round(current_rss_mb, 2),
        "pico_ram_mb": round(peak_rss_mb, 2),
    }


@app.post("/spike/upload")
async def spike_upload_streaming(file: UploadFile = File(...)):
    """Recibe un archivo pesado por bloques (chunks) evitando saturar la RAM."""
    start_time = time.perf_counter()
    mem_inicio = get_memory_metrics()

    dest_path = os.path.join(STAGING_DIR, file.filename or "upload.bin")
    total_bytes = 0

    try:
        with open(dest_path, "wb") as out_file:
            while chunk := await file.read(CHUNK_SIZE):
                out_file.write(chunk)
                total_bytes += len(chunk)
    finally:
        await file.close()

    elapsed = time.perf_counter() - start_time
    mem_fin = get_memory_metrics()

    return {
        "prueba": "Upload por streaming",
        "archivo": file.filename,
        "tamano_mb": round(total_bytes / (1024 * 1024), 2),
        "tiempo_segundos": round(elapsed, 2),
        "memoria_inicio": mem_inicio,
        "memoria_fin": mem_fin,
    }


@app.post("/spike/seed-sql")
def seed_sql_table(filas: int = 1_000_000):
    """Crea la base SpikeDB y genera 1M de filas dummy de forma rápida."""
    start_time = time.perf_counter()

    with pyodbc.connect(MASTER_CONN_STR, autocommit=True) as conn:
        cursor = conn.cursor()
        cursor.execute("IF DB_ID('SpikeDB') IS NULL CREATE DATABASE SpikeDB;")

    with pyodbc.connect(SQL_CONN_STR, autocommit=True) as conn:
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS dbo.VentasPrueba;")
        cursor.execute("""
            CREATE TABLE dbo.VentasPrueba (
                id INT IDENTITY(1,1) PRIMARY KEY,
                fecha DATETIME2 NOT NULL,
                cliente VARCHAR(100) NOT NULL,
                monto DECIMAL(12,2) NOT NULL,
                estado VARCHAR(20) NOT NULL,
                detalle VARCHAR(200) NOT NULL
            );
        """)
        cursor.execute(f"""
            INSERT INTO dbo.VentasPrueba (fecha, cliente, monto, estado, detalle)
            SELECT TOP ({filas})
                DATEADD(MINUTE, -ROW_NUMBER() OVER (ORDER BY (SELECT NULL)), SYSDATETIME()),
                CONCAT('Cliente_', ABS(CHECKSUM(NEWID())) % 5000),
                CAST((ABS(CHECKSUM(NEWID())) % 100000) / 100.0 AS DECIMAL(12,2)),
                CASE WHEN ABS(CHECKSUM(NEWID())) % 2 = 0 THEN 'COMPLETADO' ELSE 'PENDIENTE' END,
                'Registro de prueba para validación de extracción paginada en ING-0.4'
            FROM sys.all_columns a
            CROSS JOIN sys.all_columns b;
        """)

    elapsed = time.perf_counter() - start_time
    return {
        "mensaje": f"Tabla poblada con {filas} filas",
        "tiempo_segundos": round(elapsed, 2),
    }


@app.get("/spike/read-sql")
def spike_read_paginated(batch_size: int = 10_000):
    """Lee la tabla de 1M de filas usando cursor.fetchmany() por lotes."""
    start_time = time.perf_counter()
    mem_inicio = get_memory_metrics()

    filas_leidas = 0
    lotes = 0

    try:
        with pyodbc.connect(SQL_CONN_STR) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, fecha, cliente, monto, estado, detalle
                FROM dbo.VentasPrueba
                ORDER BY id ASC;
            """)

            while True:
                rows = cursor.fetchmany(batch_size)
                if not rows:
                    break
                # Simula procesamiento ligero del lote sin acumular todo en memoria
                filas_leidas += len(rows)
                lotes += 1
    except pyodbc.Error as exc:
        raise HTTPException(status_code=500, detail=f"Error ODBC: {exc}")

    elapsed = time.perf_counter() - start_time
    mem_fin = get_memory_metrics()

    return {
        "prueba": "Lectura paginada SQL Server",
        "batch_size": batch_size,
        "filas_leidas": filas_leidas,
        "lotes_procesados": lotes,
        "tiempo_segundos": round(elapsed, 2),
        "memoria_inicio": mem_inicio,
        "memoria_fin": mem_fin,
    }