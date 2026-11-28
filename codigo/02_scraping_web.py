# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28
"""
Script 02: Descarga programática desde portales de la SBS (2010-2025).
Por defecto en celda sin argumentos ejecuta 'descargar_todo' (morosidad + tasas),
guardando archivos crudos sin editar, manifiestos y log de ejecución, y registrando
incidencias en incidencias_fuente.md si la fuente rechaza o restringe el acceso.
"""
import calendar
import csv
import hashlib
import io
import json
import logging
import re
import sys
import time
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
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

# Cuadros del boletín de Banca Múltiple (B-220512 = ratios de morosidad por banco).
CUADROS = ["B-220512"]
MES_PRUEBA = (2019, 1)
FECHA_PRUEBA_TASAS = date(2020, 3, 31)
MAX_RETROCESO = 5  # días que se retrocede si el último día del mes no tiene datos

URL_ARCHIVO = (
    "https://intranet2.sbs.gob.pe/estadistica/financiera/"
    "{anio}/{carpeta}/{cuadro}-{abr}{anio}.XLS"
)
URL_TASAS = (
    "https://www.sbs.gob.pe/app/pp/EstadisticasSAEEPortal/Paginas/"
    "TIActivaTipoCreditoEmpresa.aspx?tip=B"
)

MESES = [
    ("Enero", "en"), ("Febrero", "fe"), ("Marzo", "ma"), ("Abril", "ab"),
    ("Mayo", "my"), ("Junio", "jn"), ("Julio", "jl"), ("Agosto", "ag"),
    ("Setiembre", "se"), ("Octubre", "oc"), ("Noviembre", "no"), ("Diciembre", "di"),
]

# ---------- Rutas relativas al proyecto ----------
if "__file__" in globals():
    BASE = Path(__file__).resolve().parents[1]
elif "RUTAS_PROYECTO" in globals():
    BASE = Path(RUTAS_PROYECTO["carpeta_3"])
else:
    BASE = Path(
        "/content/drive/MyDrive/LEONNY YUVELI SILVA BACILIO/"
        "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO"
    )

CRUDOS = BASE / "datos_crudos" / "sbs_morosidad"
CRUDOS_TASAS = BASE / "datos_crudos" / "sbs_tasas"
LOG = BASE / "log_ejecucion.txt"
INCIDENCIAS = BASE / "incidencias_fuente.md"
MANIFIESTO = CRUDOS / "_manifiesto.csv"

MARCAS_BLOQUEO = (
    "solicitud rechazada", "request rejected", "_incapsula_",
    "captcha", "access denied", "please enable javascript",
)


class Bloqueo(Exception):
    """La fuente rechazó o limitó la solicitud automatizada."""


def configurar_log() -> logging.Logger:
    """Configura un logger sin duplicar handlers en reejecuciones."""
    CRUDOS.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("scraping_sbs_2024200528")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        fh = logging.FileHandler(LOG, encoding="utf-8")
        fh.setFormatter(formato)
        ch = logging.StreamHandler()
        ch.setFormatter(formato)
        logger.addHandler(fh)
        logger.addHandler(ch)
    return logger


logger = configurar_log()


def nueva_sesion() -> requests.Session:
    """Crea una sesión HTTP con User-Agent identificable."""
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def pedir(sesion: requests.Session, url: str, intentos: int = 3) -> requests.Response:
    """GET con pausa ética y reintentos ante errores transitorios de red o servidor."""
    for i in range(1, intentos + 1):
        time.sleep(PAUSA * i)
        try:
            r = sesion.get(url, timeout=60)
        except requests.RequestException as e:
            logger.info(f"Error de red ({type(e).__name__}) intento {i} | {url}")
            if i == intentos:
                raise
            continue
        if r.status_code >= 500 and i < intentos:
            logger.info(f"HTTP {r.status_code} intento {i} | {url}")
            continue
        return r


def hay_bloqueo(r: requests.Response) -> bool:
    if r.status_code in (401, 403, 429):
        return True
    inicio = r.content[:5000].decode("utf-8", errors="ignore").lower()
    es_html = "<html" in inicio or "<!doctype" in inicio
    return es_html and any(m in inicio for m in MARCAS_BLOQUEO)


def formato_excel(contenido: bytes):
    """Identifica el formato real por cabecera binaria."""
    if contenido[:4] == b"\xd0\xcf\x11\xe0":
        return "xls"
    if contenido[:2] == b"PK":
        return "xlsx"
    return None


def leer_libro_bytes(contenido: bytes):
    """Lee un libro Excel en memoria usando calamine o motor de respaldo."""
    fmt = formato_excel(contenido)
    motores = ["calamine"]
    if fmt == "xls":
        motores.append("xlrd")
    elif fmt == "xlsx":
        motores.append("openpyxl")
    else:
        motores.extend(["xlrd", "openpyxl"])

    ultimo_error = None
    for motor in motores:
        try:
            return pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None, engine=motor)
        except Exception as e:
            ultimo_error = e
    raise ultimo_error


def revisar_robots(sesion: requests.Session, url: str):
    """Devuelve (permitido, texto de robots.txt)."""
    raiz = "/".join(url.split("/")[:3])
    r = pedir(sesion, raiz + "/robots.txt")
    if r.status_code in (401, 403, 429) or hay_bloqueo(r):
        logger.info(f"robots.txt rechazado: HTTP {r.status_code} | {raiz}")
        return False, f"HTTP {r.status_code}"
    texto = r.text
    if r.status_code != 200 or "<html" in texto.lower():
        logger.info(f"Sin robots.txt válido (HTTP {r.status_code}) | {raiz}")
        return True, f"No disponible (HTTP {r.status_code})"
    rp = RobotFileParser()
    rp.parse(texto.splitlines())
    permitido = rp.can_fetch(USER_AGENT, url)
    logger.info(f"robots.txt de {raiz}: permitido={permitido}")
    return permitido, texto


def registrar_incidencia(url: str, codigo, mensaje: str, robots: str) -> None:
    nuevo = not INCIDENCIAS.exists()
    with INCIDENCIAS.open("a", encoding="utf-8") as f:
        if nuevo:
            f.write("# Incidencias de fuente\n")
        f.write(
            f"\n## {datetime.now():%Y-%m-%d %H:%M:%S}\n"
            f"- URL: {url}\n- Código HTTP: {codigo}\n- Mensaje: {mensaje}\n"
            f"- robots.txt: {robots[:600]}\n"
            f"- Captura de pantalla: (adjuntar)\n"
        )
    logger.info(f"Incidencia registrada en {INCIDENCIAS.name}")


def meses_del_periodo():
    for p in pd.period_range(FECHA_INICIO, FECHA_CORTE, freq="M"):
        yield p.year, p.month


def url_de(cuadro: str, anio: int, mes: int) -> str:
    carpeta, abr = MESES[mes - 1]
    return URL_ARCHIVO.format(anio=anio, carpeta=carpeta, cuadro=cuadro, abr=abr)


def anotar_manifiesto(fila: dict, ruta=None) -> None:
    ruta = ruta or MANIFIESTO
    nuevo = not ruta.exists()
    with ruta.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fila))
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def contar_filas(ruta: Path) -> int:
    """Cuenta filas no vacías sin modificar el archivo crudo."""
    try:
        libro = leer_libro_bytes(ruta.read_bytes())
        return sum(len(h.dropna(how="all")) for h in libro.values())
    except Exception as e:
        logger.info(f"No se pudo leer {ruta.name}: {type(e).__name__}")
        return -1


def descargar_uno(sesion: requests.Session, cuadro: str, anio: int, mes: int):
    """Descarga un archivo de morosidad y lo guarda sin editar."""
    base = f"{cuadro}_{anio}{mes:02d}_{CODIGO_MATRICULA}"
    for ext in ("xls", "xlsx"):
        existente = CRUDOS / f"{base}.{ext}"
        if existente.exists():
            return "ya_existe", existente
    url = url_de(cuadro, anio, mes)
    r = pedir(sesion, url)
    if hay_bloqueo(r):
        registrar_incidencia(url, r.status_code, "Solicitud rechazada por el portal", "ver log")
        raise Bloqueo(url)
    formato = formato_excel(r.content)
    ruta = None
    if r.status_code == 200 and formato:
        ruta = CRUDOS / f"{base}.{formato}"
        ruta.write_bytes(r.content)
        estado = "ok"
    elif r.status_code == 404:
        estado = "no_publicado"
    else:
        estado = "respuesta_no_excel"
    filas = contar_filas(ruta) if ruta else 0
    logger.info(
        f"{cuadro} {anio}-{mes:02d} | filas={filas} | HTTP {r.status_code} | "
        f"{len(r.content)} bytes | {estado}"
    )
    anotar_manifiesto({
        "cuadro": cuadro, "periodo": f"{anio}-{mes:02d}", "url": url,
        "http": r.status_code, "estado": estado, "filas": filas,
        "sha256": hashlib.sha256(r.content).hexdigest() if ruta else "",
        "descargado_en": datetime.now().isoformat(timespec="seconds"),
    })
    return estado, ruta


def mostrar_contenido(ruta: Path) -> None:
    libro = leer_libro_bytes(ruta.read_bytes())
    for nombre, hoja in libro.items():
        print(f"\n===== Hoja: {nombre} | {hoja.shape[0]} filas x {hoja.shape[1]} columnas =====")
        print(hoja.dropna(how="all").dropna(axis=1, how="all").head(40).to_string())


def preparar(sesion: requests.Session) -> None:
    permitido, robots = revisar_robots(sesion, url_de(CUADROS[0], *MES_PRUEBA))
    if not permitido:
        registrar_incidencia(
            url_de(CUADROS[0], *MES_PRUEBA), "robots.txt", "robots.txt no permite la ruta", robots
        )
        raise Bloqueo("robots.txt no permite la ruta")


def probar() -> None:
    sesion = nueva_sesion()
    preparar(sesion)
    for cuadro in CUADROS:
        estado, ruta = descargar_uno(sesion, cuadro, *MES_PRUEBA)
        print(f"{cuadro}: {estado}")
        if ruta:
            mostrar_contenido(ruta)


def descargar() -> None:
    sesion = nueva_sesion()
    preparar(sesion)
    conteo, seguidos = {}, 0
    for cuadro in CUADROS:
        for anio, mes in meses_del_periodo():
            try:
                estado, _ = descargar_uno(sesion, cuadro, anio, mes)
            except requests.RequestException:
                estado = "error_red"
                logger.info(f"{cuadro} {anio}-{mes:02d} | error_red")
            conteo[estado] = conteo.get(estado, 0) + 1
            seguidos = seguidos + 1 if estado in ("error_red", "respuesta_no_excel") else 0
            if seguidos >= 5:
                logger.info("5 fallas seguidas: se detiene para no insistir contra el portal")
                print(conteo)
                return
    logger.info(f"Resumen morosidad: {conteo}")


def diagnostico() -> None:
    sesion = nueva_sesion()
    permitido, robots = revisar_robots(sesion, URL_TASAS)
    if not permitido:
        registrar_incidencia(URL_TASAS, "robots.txt", "robots.txt no permite el acceso", robots)
        return
    r = pedir(sesion, URL_TASAS, intentos=1)
    tiene_form = r.status_code == 200 and "__VIEWSTATE" in r.text
    logger.info(f"Tasas | HTTP {r.status_code} | {len(r.content)} bytes | formulario={tiene_form}")
    if not tiene_form:
        extracto = " ".join(re.sub(r"<[^>]+>", " ", r.text).split())[:300]
        registrar_incidencia(
            URL_TASAS, r.status_code,
            f"No entrega el formulario ASP.NET. Extracto: {extracto}", robots,
        )
        return
    print("\nFORMULARIO DISPONIBLE:")
    for etiqueta in re.findall(r"<(?:input|select)\b[^>]*>", r.text, flags=re.I):
        nombre = re.search(r'name="([^"]*)"', etiqueta)
        tipo = re.search(r'type="([^"]*)"', etiqueta)
        if nombre:
            print(f"  {tipo.group(1) if tipo else 'select':8} {nombre.group(1)}")


class Formulario(HTMLParser):
    """Recoge los campos ocultos y de texto del formulario ASP.NET."""

    def __init__(self):
        super().__init__()
        self.campos = {}

    def handle_starttag(self, etiqueta, atributos):
        a = dict(atributos)
        tipo = (a.get("type") or "text").lower()
        if etiqueta == "input" and a.get("name") and tipo in ("hidden", "text"):
            self.campos[a["name"]] = a.get("value") or ""


def abrir_formulario(sesion: requests.Session) -> dict:
    r = pedir(sesion, URL_TASAS)
    if hay_bloqueo(r) or "__VIEWSTATE" not in r.text:
        registrar_incidencia(URL_TASAS, r.status_code, "No entrega el formulario ASP.NET", "ver log")
        raise Bloqueo(URL_TASAS)
    f = Formulario()
    f.feed(r.text)
    logger.info(f"Formulario de tasas | HTTP {r.status_code} | {len(f.campos)} campos")
    return f.campos


def datos_envio(campos: dict, fecha: date) -> dict:
    iso, texto = f"{fecha:%Y-%m-%d}", f"{fecha:%d/%m/%Y}"
    marca = iso + "-00-00-00"
    datos = dict(campos)
    datos["ctl00$cphContent$rdpDate"] = iso
    datos["ctl00$cphContent$rdpDate$dateInput"] = texto
    datos["ctl00_cphContent_rdpDate_dateInput_ClientState"] = json.dumps(
        {
            "enabled": True, "emptyMessage": "", "validationText": marca,
            "valueAsString": marca, "minDateStr": "1980-01-01-00-00-00",
            "maxDateStr": "2099-12-31-00-00-00", "lastSetTextBoxValue": texto,
        },
        separators=(",", ":"),
    )
    datos["ctl00$cphContent$btnExportar"] = "Exportar"
    return datos


def pedir_tasas(sesion: requests.Session, campos: dict, fecha: date) -> requests.Response:
    time.sleep(PAUSA)
    r = sesion.post(
        URL_TASAS, data=datos_envio(campos, fecha), timeout=90, headers={"Referer": URL_TASAS}
    )
    if hay_bloqueo(r):
        registrar_incidencia(URL_TASAS, r.status_code, f"Rechazo al exportar {fecha}", "ver log")
        raise Bloqueo(URL_TASAS)
    return r


def revisar_excel(contenido: bytes, fecha: date):
    formato = formato_excel(contenido)
    if not formato:
        return None, False
    try:
        hoja = pd.read_excel(io.BytesIO(contenido), header=None, engine="calamine")
    except Exception as e:
        logger.info(f"Excel ilegible: {type(e).__name__}")
        return formato, False
    titulo = " ".join(str(v) for v in hoja.head(8).values.ravel())
    return formato, f"{fecha:%d/%m/%Y}" in titulo


def probar_tasas() -> None:
    sesion = nueva_sesion()
    permitido, robots = revisar_robots(sesion, URL_TASAS)
    if not permitido:
        registrar_incidencia(URL_TASAS, "robots.txt", "robots.txt no permite el acceso", robots)
        raise Bloqueo("robots.txt no permite la ruta")
    f = FECHA_PRUEBA_TASAS
    r = pedir_tasas(sesion, abrir_formulario(sesion), f)
    formato, valido = revisar_excel(r.content, f)
    logger.info(
        f"Tasas {f} | HTTP {r.status_code} | {r.headers.get('Content-Type')} | "
        f"{len(r.content)} bytes | formato={formato} | valido={valido}"
    )
    print("Primeros bytes:", r.content[:60])
    if formato:
        CRUDOS_TASAS.mkdir(parents=True, exist_ok=True)
        ruta = CRUDOS_TASAS / f"_prueba_{f:%Y%m%d}_{CODIGO_MATRICULA}.{formato}"
        ruta.write_bytes(r.content)
        mostrar_contenido(ruta)


def descargar_tasas() -> None:
    CRUDOS_TASAS.mkdir(parents=True, exist_ok=True)
    sesion = nueva_sesion()
    permitido, robots = revisar_robots(sesion, URL_TASAS)
    if not permitido:
        registrar_incidencia(URL_TASAS, "robots.txt", "robots.txt no permite el acceso", robots)
        raise Bloqueo("robots.txt no permite la ruta")
    campos = abrir_formulario(sesion)
    conteo, seguidos = {}, 0
    for anio, mes in meses_del_periodo():
        periodo = f"{anio}-{mes:02d}"
        if list(CRUDOS_TASAS.glob(f"tasas_MN_{anio}{mes:02d}??_{CODIGO_MATRICULA}.xls*")):
            conteo["ya_existe"] = conteo.get("ya_existe", 0) + 1
            continue
        ultimo = min(date(anio, mes, calendar.monthrange(anio, mes)[1]), FECHA_CORTE)
        estado, usada, filas, huella = "sin_datos", "", 0, ""
        for k in range(MAX_RETROCESO + 1):
            f = ultimo - timedelta(days=k)
            if f < FECHA_INICIO or f.weekday() >= 5:
                continue
            try:
                r = pedir_tasas(sesion, campos, f)
            except requests.RequestException as e:
                logger.info(f"Tasas {f} | {type(e).__name__}")
                continue
            formato, valido = revisar_excel(r.content, f)
            logger.info(
                f"Tasas {f} | HTTP {r.status_code} | {len(r.content)} bytes | valido={valido}"
            )
            if r.status_code == 200 and valido:
                ruta = CRUDOS_TASAS / f"tasas_MN_{f:%Y%m%d}_{CODIGO_MATRICULA}.{formato}"
                ruta.write_bytes(r.content)
                estado, usada, filas = "ok", f.isoformat(), contar_filas(ruta)
                huella = hashlib.sha256(r.content).hexdigest()
                break
        logger.info(f"Tasas {periodo} | {estado} | fecha_usada={usada} | filas={filas}")
        anotar_manifiesto(
            {
                "periodo": periodo, "fecha_usada": usada, "estado": estado, "filas": filas,
                "url": URL_TASAS, "sha256": huella,
                "descargado_en": datetime.now().isoformat(timespec="seconds")},
            CRUDOS_TASAS / "_manifiesto.csv",
        )
        conteo[estado] = conteo.get(estado, 0) + 1
        seguidos = seguidos + 1 if estado == "sin_datos" else 0
        if seguidos >= 3:
            logger.info("3 meses seguidos sin datos: se detiene para revisar la causa")
            break
    logger.info(f"Resumen tasas: {conteo}")


def descargar_todo() -> None:
    """Descarga el trabajo completo disponible: morosidad y tasas dentro del rango congelado."""
    descargar()
    descargar_tasas()


def resolver_modo(acciones: dict) -> str:
    """Obtiene el modo desde CLI o ejecuta 'descargar_todo' si corre en celda de Colab."""
    args = [
        a for a in sys.argv[1:]
        if not a.startswith("-") and not a.endswith(".json") and "ipykernel" not in a
    ]
    if len(args) == 1:
        if args[0] in acciones:
            return args[0]
        raise ValueError(f"Modo inválido '{args[0]}'. Uso: python 02_scraping_web.py [{' | '.join(acciones)}]")
    if len(args) == 0:
        return "descargar_todo"
    raise ValueError(f"Uso: python 02_scraping_web.py [{' | '.join(acciones)}]")


if __name__ == "__main__":
    acciones = {
        "diagnostico": diagnostico,
        "probar": probar,
        "descargar": descargar,
        "probar_tasas": probar_tasas,
        "descargar_tasas": descargar_tasas,
        "descargar_todo": descargar_todo,
    }
    modo = resolver_modo(acciones)
    configurar_log()
    logger.info(f"Inicio 02_scraping_web | modo={modo} | {FECHA_INICIO} a {FECHA_CORTE}")
    try:
        acciones[modo]()
    except Bloqueo as e:
        logger.info(f"DETENIDO por restricción de la fuente: {e}")
    except requests.RequestException as e:
        logger.info(f"DETENIDO por error de red: {type(e).__name__}")
