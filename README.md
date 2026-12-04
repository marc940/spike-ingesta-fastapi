# Spike Técnico FastAPI (`ING-0.4`)

Validación de upload por streaming (1 GB) y lectura paginada de SQL Server (1.000.000 de filas) con `pyodbc` y ODBC Driver 18.

## 1. Levantar entorno
```bash
docker compose up --build -d
```

## 2. Generar CSV (1GB) y ejecutar carga de prueba
```bash
yes "1,2026-12-01,ClientePrueba,1500.50,ACTIVO,linea_de_prueba_para_volumen_de_ingesta" | head -c 1073741824 > test_1gb.csv
```
```bash
curl -w "\n" -X POST "http://localhost:8000/spike/upload" \
  -F "file=@test_1gb.csv"
```

## 3. Ejecutar prueba de SQL Server (1.000.000 filas)
```bash
curl -w "\n" -X POST "http://localhost:8000/spike/seed-sql?filas=1000000"
```

```bash
curl -w "\n" -X GET "http://localhost:8000/spike/read-sql?batch_size=10000"
```

## 4. Resultados medidos
### Entorno de Ejecución
- **CPU:** 11th Gen Intel(R) Core(TM) i7-1165G7 @ 2.80GHz (8 hilos)
- **RAM:** 19Gi
- **Almacenamiento:** SAMSUNG MZALQ512HBLU-00BL2 476,9G
- **SO / Runtime:** Ubuntu 22.04.5 LTS
- **Docker**: Docker version 29.1.3, build 29.1.3-0ubuntu3~22.04.2

| Prueba | Volumen | Tiempo (s) | RAM inicial (MB) | Pico RAM (MB) | Cumple SLA (< 300 s) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| ***Upload por streaming*** | 1 GB | 1,77 | 54,84 | 55,68 | Si |
| ***Lectura SQL Server (sin paginar)*** | 1.000.000 filas (`batch=1.000.000`) | 3,11 | 54,71 | 599,34 | Si |
| ***Lectura SQL Server (paginada)*** | 1.000.000 filas (`batch=10.000`) | 3,21 | 65,04 | 65,04 | Sí |

*La memoria residente activa (`ram_actual_mb`) se mantuvo constante en 65,04 MB durante los 100 lotes (el pico histórico del proceso conservó los 599,34 MB de la corrida previa sin reiniciar el contenedor).*
