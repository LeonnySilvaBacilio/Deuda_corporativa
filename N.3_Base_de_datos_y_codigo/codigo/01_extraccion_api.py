# LEONNY YUVELI SILVA BACILIO
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28

"""
Script de extracción de datos macroeconómicos desde la API del BCRP.
Descarga series diarias (año por año para evitar caídas del servidor) y mensuales.
"""

import csv, logging, os, time
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --- PARÁMETROS CONGELADOS ---
ANIO_INICIO, ANIO_FIN = 2010, 2025
# Series Diarias
SERIES_DIARIAS = {"tasa_referencia_d": "PD12301MD", "bono_10y_d": "PD31893DD"}
# Series Mensuales (¡Estas nos servirán para el modelo final!)
SERIES_MENSUALES = {"tasa_referencia_m": "PD04722MM", "bono_10y_m": "PD31895MM"}

# --- CONFIGURACIÓN DE RUTAS (Google Drive) ---
# Asumiendo que el script está en: LEONNY_SILVA.../N.3_Base.../codigo/
RAIZ = Path(__file__).resolve().parents[1]
CRUDOS = RAIZ / "datos_crudos"
CRUDOS.mkdir(exist_ok=True)
LOG_FILE = RAIZ / "log_ejecucion.txt"

# Configurar el log
logging.basicConfig(filename=LOG_FILE, level=logging.INFO,
                    format="%(asctime)s | %(message)s")
# También imprimir en consola
console = logging.StreamHandler()
console.setLevel(logging.INFO)
logging.getLogger('').addHandler(console)

# Configurar la sesión HTTP
s = requests.Session()
s.headers["User-Agent"] = "Investigacion-academica-UNCP (leonny.silva@uncp.edu.pe)"
s.mount("https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=2,
                                status_forcelist=[429, 500, 502, 503])))

BASE_API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"

def pedir_datos(codigo, tramo, etiqueta):
    """Descarga un tramo, guarda la respuesta original y devuelve el JSON."""
    url = f"{BASE_API}/{codigo}/json/{tramo}/esp"
    r = s.get(url, timeout=60)
    
    # Guardar el archivo crudo original (tal cual viene de la API)
    archivo_crudo = CRUDOS / f"bcrp_{codigo}_{etiqueta}_raw.json"
    archivo_crudo.write_text(r.text, encoding="utf-8")
    
    logging.info(f"Descargado {codigo} | Tramo: {tramo} | HTTP {r.status_code}")
    r.raise_for_status()
    time.sleep(1.5) # Pausa ética entre solicitudes
    return r.json()

filas = []

def procesar_datos(variable, codigo, frecuencia, datos_json):
    """Extrae los datos del JSON y los agrega a la lista general."""
    if not datos_json.get("periods"):
        logging.warning(f"⚠️ La serie {variable} no devolvió periodos.")
        return
        
    nombre_serie = datos_json["config"]["series"][0]["name"]
    for p in datos_json["periods"]:
        fecha = p["name"]
        valor = p["values"][0] if p["values"] else None
        filas.append([fecha, variable, codigo, frecuencia, valor, nombre_serie])
        
    logging.info(f"✅ {variable} ({frecuencia}): {len(datos_json['periods'])} registros. Nombre API: {nombre_serie}")

# --- 1. EXTRACCIÓN DE SERIES DIARIAS (Año por año) ---
logging.info("=== INICIANDO EXTRACCIÓN DIARIA ===")
for variable, codigo in SERIES_DIARIAS.items():
    for anio in range(ANIO_INICIO, ANIO_FIN + 1):
        try:
            datos = pedir_datos(codigo, f"{anio}-1-1/{anio}-12-31", str(anio))
            procesar_datos(variable, codigo, "diaria", datos)
        except Exception as e:
            logging.error(f"Error en {variable} año {anio}: {e}")

# --- 2. EXTRACCIÓN DE SERIES MENSUALES ---
logging.info("=== INICIANDO EXTRACCIÓN MENSUAL ===")
for variable, codigo in SERIES_MENSUALES.items():
    try:
        datos = pedir_datos(codigo, f"{ANIO_INICIO}-1/{ANIO_FIN}-12", "mensual")
        procesar_datos(variable, codigo, "mensual", datos)
    except Exception as e:
        logging.error(f"Error en {variable} mensual: {e}")

# --- 3. GUARDAR CONSOLIDADO FINAL ---
archivo_consolidado = CRUDOS / "datos_crudos_bcrp_consolidado.csv"
with open(archivo_consolidado, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["fecha", "variable", "codigo_serie", "frecuencia", "valor", "nombre_oficial_serie"])
    w.writerows(filas)

logging.info(f"=== EXTRACCIÓN FINALIZADA. Total filas: {len(filas)} ===")
print(f"\n✅ Proceso terminado. Archivo guardado en: {archivo_consolidado}")
