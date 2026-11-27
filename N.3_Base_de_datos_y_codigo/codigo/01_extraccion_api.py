# LEONNY YUVELI SILVA BACILIO
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-26

import requests
import pandas as pd
import os
import time
from datetime import datetime

# --- RUTAS RELATIVAS (No usar C:\Users\...) ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS_CRUDOS = os.path.join(BASE_DIR, 'datos_crudos')
LOG_FILE = os.path.join(BASE_DIR, 'log_ejecucion.txt')

# Crear carpeta por si no existe
os.makedirs(DATOS_CRUDOS, exist_ok=True)

# Función para escribir en el log
def registrar_log(mensaje):
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {mensaje}\n")

registrar_log("--- INICIO EXTRACCIÓN API BCRP ---")

# --- PARÁMETROS CONGELADOS ---
# Usaremos la Tasa de Referencia del BCRP (Serie PN01270PM) - Ejemplo
# DEBES BUSCAR EL CÓDIGO EXACTO DE LA SERIE EN BCRPData
CODIGO_SERIE = "PN01270PM" 
FECHA_INICIO = "2010-1"
FECHA_CORTE = "2025-12"
URL_API = f"https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{CODIGO_SERIE}/json/{FECHA_INICIO}/{FECHA_CORTE}/ing"

try:
    print(f"Descargando serie: {CODIGO_SERIE}...")
    headers = {'User-Agent': 'Mozilla/5.0 (Academico UNCP)'}
    
    # Pausa ética
    time.sleep(1)
    
    respuesta = requests.get(URL_API, headers=headers, timeout=30)
    respuesta.raise_for_status()
    
    datos_json = respuesta.json()
    
    # Guardar el crudo exactamente como viene
    nombre_archivo = os.path.join(DATOS_CRUDOS, f"bcrp_{CODIGO_SERIE}_raw.json")
    with open(nombre_archivo, 'w', encoding='utf-8') as f:
        f.write(respuesta.text)
        
    registrar_log(f"EXITO: {CODIGO_SERIE} | {len(datos_json['periods'])} filas | HTTP 200")
    print(f"✅ Datos guardados en: {nombre_archivo}")

except Exception as e:
    registrar_log(f"ERROR: {CODIGO_SERIE} | {str(e)}")
    print(f"❌ Error: {e}")
