# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28
"""
Script 02: descarga programática de la morosidad de la banca múltiple (SBS, cuadro B-220512).

Cada archivo XLS se solicita a su dirección oficial, se guarda sin editar y se anota en un
manifiesto (HTTP, filas, SHA-256, fecha). Los archivos ya descargados no se vuelven a pedir.

Nota: la extracción de tasas activas por banco desde el portal de consulta de la SBS fue
rechazada por la fuente; ver incidencias_fuente.md. La tasa corporativa proviene del BCRP (Script 01).
"""
import csv
import hashlib
import io
import logging
import time
from datetime import date, datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests

# ---------- Parámetros congelados ----------
FECHA_INICIO = date(2010, 1, 1)
FECHA_CORTE = date(2025, 12, 31)
PAUSA = 2.0  # segundos entre solicitudes (mínimo 1 s)
USER_AGENT = "UNCP-FinanzasI-2024200528 (trabajo academico; Python requests)"
CODIGO_MATRICULA = "2024200528"
CUADRO = "B-220512"  # ratios de morosidad por empresa bancaria
URL_ARCHIVO = ("https://intranet2.sbs.gob.pe/estadistica/financiera/"
               "{anio}/{carpeta}/{cuadro}-{abr}{anio}.XLS")
MESES = [("Enero", "en"), ("Febrero", "fe"), ("Marzo", "ma"), ("Abril", "ab"),
         ("Mayo", "my"), ("Junio", "jn"), ("Julio", "jl"), ("Agosto", "ag"),
         ("Setiembre", "se"), ("Octubre", "oc"), ("Noviembre", "no"), ("Diciembre", "di")]

# ---------- Rutas relativas al proyecto ----------
if "__file__" in globals():
    BASE = Path(__file__).resolve().parents[1]
else:
    BASE = Path("drive/MyDrive/LEONNY YUVELI SILVA BACILIO/"
                "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO")
CRUDOS = BASE / "datos_crudos" / "sbs_morosidad"
MANIFIESTO = CRUDOS / "_manifiesto.csv"

logger = logging.getLogger("scraping_02")


def configurar_log():
    CRUDOS.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        for h in (logging.FileHandler(BASE / "log_ejecucion.txt", encoding="utf-8"),
                  logging.StreamHandler()):
            h.setFormatter(formato)
            logger.addHandler(h)


def formato_excel(contenido):
    """La extensión no es confiable: se mira la firma de los primeros bytes."""
    if contenido[:4] == b"\xd0\xcf\x11\xe0":
        return "xls"
    if contenido[:2] == b"PK":
        return "xlsx"
    return None


def contar_filas(contenido):
    libro = pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None, engine="calamine")
    return sum(len(h.dropna(how="all")) for h in libro.values())


def permitido_por_robots(sesion, url):
    raiz = "/".join(url.split("/")[:3])
    time.sleep(PAUSA)
    r = sesion.get(raiz + "/robots.txt", timeout=60)
    if r.status_code in (401, 403, 429):
        return False
    if r.status_code != 200 or "<html" in r.text.lower():
        logger.info(f"Sin robots.txt válido (HTTP {r.status_code}) | {raiz}")
        return True
    reglas = RobotFileParser()
    reglas.parse(r.text.splitlines())
    return reglas.can_fetch(USER_AGENT, url)


def url_de(anio, mes):
    carpeta, abr = MESES[mes - 1]
    return URL_ARCHIVO.format(anio=anio, carpeta=carpeta, cuadro=CUADRO, abr=abr)


def descargar_mes(sesion, anio, mes):
    if list(CRUDOS.glob(f"{CUADRO}_{anio}{mes:02d}*.xls*")):
        return "ya_existe"
    url = url_de(anio, mes)
    time.sleep(PAUSA)
    r = sesion.get(url, timeout=60)
    if r.status_code in (401, 403, 429):
        return "rechazado"
    formato = formato_excel(r.content)
    estado, filas, huella = ("no_publicado" if r.status_code == 404 else "respuesta_no_excel"), 0, ""
    if r.status_code == 200 and formato:
        (CRUDOS / f"{CUADRO}_{anio}{mes:02d}_{CODIGO_MATRICULA}.{formato}").write_bytes(r.content)
        estado, filas, huella = "ok", contar_filas(r.content), hashlib.sha256(r.content).hexdigest()
    logger.info(f"{CUADRO} {anio}-{mes:02d} | HTTP {r.status_code} | filas={filas} | {estado}")
    nuevo = not MANIFIESTO.exists()
    fila = {"cuadro": CUADRO, "periodo": f"{anio}-{mes:02d}", "url": url, "http": r.status_code,
            "estado": estado, "filas": filas, "sha256": huella,
            "descargado_en": datetime.now().isoformat(timespec="seconds")}
    with MANIFIESTO.open("a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(fila))
        if nuevo:
            escritor.writeheader()
        escritor.writerow(fila)
    return estado


def main():
    configurar_log()
    logger.info(f"Inicio 02_scraping_web | {FECHA_INICIO} a {FECHA_CORTE}")
    sesion = requests.Session()
    sesion.headers.update({"User-Agent": USER_AGENT})
    periodos = pd.period_range(FECHA_INICIO, FECHA_CORTE, freq="M")
    conteo, fallas = {}, 0
    revisado = False
    for p in periodos:
        try:
            pendiente = not list(CRUDOS.glob(f"{CUADRO}_{p.year}{p.month:02d}*.xls*"))
            if pendiente and not revisado:
                if not permitido_por_robots(sesion, url_de(p.year, p.month)):
                    logger.info("DETENIDO: robots.txt no permite o rechaza el acceso")
                    return
                revisado = True
            estado = descargar_mes(sesion, p.year, p.month)
        except requests.RequestException as e:
            estado = "error_red"
            logger.info(f"{CUADRO} {p} | {type(e).__name__}")
        conteo[estado] = conteo.get(estado, 0) + 1
        fallas = fallas + 1 if estado in ("error_red", "respuesta_no_excel") else 0
        if estado == "rechazado" or fallas >= 5:
            logger.info("DETENIDO: la fuente rechaza o falla repetidamente")
            break
    logger.info(f"Resumen morosidad: {conteo} | meses esperados={len(periodos)}")


if __name__ == "__main__":
    main()
