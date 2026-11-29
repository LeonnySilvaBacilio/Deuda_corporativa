# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28
"""
Script 01: Extracción de series macroeconómicas desde la API del BCRP (2010-2025).
Descarga series diarias (año por año) y mensuales, guarda los JSON crudos sin editar
y genera el consolidado con el código de matrícula en 'datos_crudos/'.
Incluye las tasas activas en MN por segmento y plazo (variable dependiente del panel).
"""

import csv
import json
import logging
import time
from datetime import date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---------- Parámetros congelados (numeral 2.4.5) ----------
FECHA_INICIO = date(2010, 1, 1)
FECHA_CORTE = date(2025, 12, 31)
ANIO_INICIO = FECHA_INICIO.year
ANIO_FIN = FECHA_CORTE.year
PAUSA_SEGUNDOS = 1.5  # Pausa ética entre solicitudes (mínimo 1 s según numeral 2.4.8)

SERIES_DIARIAS = {
    "tasa_referencia_d": "PD12301MD",
    "bono_10y_d": "PD31893DD",
}
SERIES_MENSUALES = {
    "tasa_referencia_m": "PD04722MM",
    "bono_10y_m": "PD31895MM",
}
# Tasas activas promedio de las empresas bancarias en MN (TEA), por segmento y plazo.
# Se publican desde agosto de 2010: 6 series x 185 meses = 1 110 observaciones.
SERIES_CORPORATIVAS = {
    "tasa_corporativos_hasta360": "PN07801NM",
    "tasa_grandes_hasta360": "PN07802NM",
    "tasa_medianas_hasta360": "PN07803NM",
    "tasa_corporativos_mas360": "PN07804NM",
    "tasa_grandes_mas360": "PN07805NM",
    "tasa_medianas_mas360": "PN07806NM",
}
MINIMO_OBSERVACIONES = 1000

BASE_API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"
NOMBRE_ESTUDIANTE = "Leonny Yuveli Silva Bacilio"
CODIGO_MATRICULA = "2024200528"

# ---------- Rutas relativas al proyecto (este archivo vive en .../codigo/) ----------
if "__file__" in globals():
    RAIZ = Path(__file__).resolve().parents[1]
elif "RUTAS_PROYECTO" in globals():
    RAIZ = Path(RUTAS_PROYECTO["carpeta_3"])
else:
    RAIZ = Path(
        "/content/drive/MyDrive/LEONNY YUVELI SILVA BACILIO/"
        "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO"
    )

CRUDOS = RAIZ / "datos_crudos"
CRUDOS.mkdir(parents=True, exist_ok=True)
LOG_FILE = RAIZ / "log_ejecucion.txt"


def configurar_logger() -> logging.Logger:
    """Configura un logger único para archivo y consola sin duplicar salidas."""
    logger = logging.getLogger("extraccion_bcrp_2024200528")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        handler_archivo = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler_archivo.setFormatter(formato)
        handler_consola = logging.StreamHandler()
        handler_consola.setFormatter(formato)
        logger.addHandler(handler_archivo)
        logger.addHandler(handler_consola)
    return logger


logger = configurar_logger()


def crear_sesion() -> requests.Session:
    """Crea una sesión HTTP con User-Agent identificable y reintentos."""
    sesion = requests.Session()
    sesion.headers.update({
        "User-Agent": f"UNCP-FinanzasI-{CODIGO_MATRICULA} (leonny.silva@uncp.edu.pe)"
    })
    politica_reintentos = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503],
        allowed_methods=["GET"],
    )
    sesion.mount("https://", HTTPAdapter(max_retries=politica_reintentos))
    return sesion


def pedir_datos(sesion: requests.Session, codigo: str, tramo: str, etiqueta: str) -> dict:
    """Consulta la API del BCRP, guarda el JSON crudo intacto y retorna el JSON."""
    url = f"{BASE_API}/{codigo}/json/{tramo}/esp"
    respuesta = sesion.get(url, timeout=60)

    archivo_crudo = CRUDOS / f"bcrp_{codigo}_{etiqueta}_raw.json"
    archivo_crudo.write_text(respuesta.text, encoding="utf-8")

    respuesta.raise_for_status()
    # La API puede anteponer caracteres al JSON: se lee desde la primera llave.
    texto = respuesta.content.decode("utf-8-sig", errors="replace")
    datos_json, _ = json.JSONDecoder(strict=False).raw_decode(texto[max(texto.find("{"), 0):])
    n_periodos = len(datos_json.get("periods") or [])

    logger.info(
        f"API BCRP | serie={codigo} | tramo={tramo} | HTTP={respuesta.status_code} | filas={n_periodos}"
    )
    time.sleep(PAUSA_SEGUNDOS)
    return datos_json


def procesar_datos(
    variable: str,
    codigo: str,
    frecuencia: str,
    datos_json: dict,
    filas_acumuladas: list,
) -> None:
    """Extrae los registros del JSON del BCRP y los agrega a la lista consolidada."""
    periodos = datos_json.get("periods") or []
    if not periodos:
        logger.warning(f"Serie sin datos en el tramo | variable={variable} | codigo={codigo}")
        return

    series_cfg = datos_json.get("config", {}).get("series", [])
    nombre_serie = series_cfg[0].get("name", codigo) if series_cfg else codigo

    for periodo in periodos:
        fecha = periodo.get("name")
        valores = periodo.get("values") or []
        valor = valores[0] if valores else None
        filas_acumuladas.append([fecha, variable, codigo, frecuencia, valor, nombre_serie])

    logger.info(
        f"Procesada {variable} ({codigo}, {frecuencia}): {len(periodos)} filas | serie_oficial='{nombre_serie}'"
    )


def ejecutar_extraccion() -> Path:
    """Ejecuta de principio a fin la descarga diaria y mensual y guarda el consolidado."""
    logger.info(
        f"Inicio extracción BCRP | autor={NOMBRE_ESTUDIANTE} ({CODIGO_MATRICULA}) | "
        f"periodo={FECHA_INICIO.isoformat()} a {FECHA_CORTE.isoformat()}"
    )

    sesion = crear_sesion()
    filas = []

    logger.info("=== EXTRACCIÓN DE SERIES DIARIAS ===")
    for variable, codigo in SERIES_DIARIAS.items():
        for anio in range(ANIO_INICIO, ANIO_FIN + 1):
            tramo = f"{anio}-1-1/{anio}-12-31"
            try:
                datos = pedir_datos(sesion, codigo, tramo, str(anio))
                procesar_datos(variable, codigo, "diaria", datos, filas)
            except Exception as exc:
                logger.error(f"Fallo en {variable} ({codigo}) tramo={tramo}: {exc}")

    logger.info("=== EXTRACCIÓN DE SERIES MENSUALES ===")
    tramo_mensual = f"{ANIO_INICIO}-1/{ANIO_FIN}-12"
    for variable, codigo in {**SERIES_MENSUALES, **SERIES_CORPORATIVAS}.items():
        try:
            datos = pedir_datos(sesion, codigo, tramo_mensual, "mensual")
            procesar_datos(variable, codigo, "mensual", datos, filas)
        except Exception as exc:
            logger.error(f"Fallo en {variable} ({codigo}) tramo={tramo_mensual}: {exc}")

    # Control del tamaño mínimo (numeral 2.4.1): solo valores publicados, sin "n.d."
    n_corp = sum(
        1 for fila in filas
        if fila[1] in SERIES_CORPORATIVAS and fila[4] not in (None, "", "n.d.")
    )
    logger.info(f"Observaciones del panel (segmento-plazo x mes) = {n_corp}")
    if n_corp < MINIMO_OBSERVACIONES:
        logger.warning(f"Menos de {MINIMO_OBSERVACIONES} observaciones: revise las series corporativas")

    archivo_consolidado = CRUDOS / f"datos_crudos_{CODIGO_MATRICULA}.csv"
    with open(archivo_consolidado, "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(
            ["fecha", "variable", "codigo_serie", "frecuencia", "valor", "nombre_oficial_serie"]
        )
        escritor.writerows(filas)

    logger.info(
        f"Extracción BCRP finalizada | total_filas={len(filas)} | archivo={archivo_consolidado.name}"
    )
    print(f"Listo. Consolidado guardado en: {archivo_consolidado}")
    return archivo_consolidado


if __name__ == "__main__":
    ejecutar_extraccion()
