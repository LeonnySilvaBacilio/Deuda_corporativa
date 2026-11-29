# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28
"""
Script 03: limpieza y unión de las fuentes.

Panel: unidad = segmento x plazo (6 unidades), tiempo = mes (agosto 2010 a diciembre 2025).
Llave de unión: periodo (AAAA-MM).
Fuentes: BCRP (tasas corporativas, referencia, bono 10 años) y SBS (morosidad de la banca múltiple).
No se imputa ni interpola. Los atípicos se marcan, no se eliminan.
"""
import hashlib
import logging
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

PERIODO_INICIO = "2010-08"  # primer mes publicado de las tasas por segmento
PERIODO_FIN = "2025-12"
CODIGO_MATRICULA = "2024200528"

if "__file__" in globals():
    BASE = Path(__file__).resolve().parents[1]
else:
    BASE = Path("drive/MyDrive/LEONNY YUVELI SILVA BACILIO/"
                "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO")
CRUDOS = BASE / "datos_crudos"
PROCESADOS = BASE / "datos_procesados"

# Variable del Script 01 -> (segmento, plazo)
UNIDADES = {
    "tasa_corporativos_hasta360": ("Corporativos", "Hasta 360 días"),
    "tasa_corporativos_mas360": ("Corporativos", "Más de 360 días"),
    "tasa_grandes_hasta360": ("Grandes empresas", "Hasta 360 días"),
    "tasa_grandes_mas360": ("Grandes empresas", "Más de 360 días"),
    "tasa_medianas_hasta360": ("Medianas empresas", "Hasta 360 días"),
    "tasa_medianas_mas360": ("Medianas empresas", "Más de 360 días"),
}
MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
         "jul": 7, "ago": 8, "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12}

# La SBS cambió el rótulo de la fila del total entre 2013 y 2014
FILAS_TOTAL = r"total banca multiple|total empresas bancarias"

logger = logging.getLogger("limpieza_03")


def configurar_log():
    PROCESADOS.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        for h in (logging.FileHandler(BASE / "log_ejecucion.txt", encoding="utf-8"),
                  logging.StreamHandler()):
            h.setFormatter(formato)
            logger.addHandler(h)


def periodo_bcrp(texto):
    """'Ago.2010' -> '2010-08'."""
    m = re.fullmatch(r"([A-Za-z]{3})\.(\d{4})", str(texto).strip())
    if not m or m.group(1).lower() not in MESES:
        raise ValueError(f"Fecha mensual no reconocida: {texto!r}")
    return f"{m.group(2)}-{MESES[m.group(1).lower()]:02d}"


def cargar_bcrp():
    ruta = CRUDOS / f"datos_crudos_{CODIGO_MATRICULA}.csv"
    df = pd.read_csv(ruta)
    df = df[df["frecuencia"] == "mensual"].copy()
    df["periodo"] = df["fecha"].map(periodo_bcrp)
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")  # "n.d." queda vacío
    ancho = df.pivot(index="periodo", columns="variable", values="valor")
    faltan = [v for v in [*UNIDADES, "tasa_referencia_m", "bono_10y_m"] if v not in ancho.columns]
    if faltan:
        raise ValueError(f"Faltan series en {ruta.name}: {faltan}")
    logger.info(f"BCRP: {ruta.name} | filas mensuales={len(df)}")
    return ancho


def normalizar(texto):
    """Minúsculas, sin tildes y con espacios simples."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def leer_morosidad(ruta):
    """Morosidad (criterio contable SBS) de la fila del total de la banca en un archivo."""
    libro = pd.read_excel(ruta, sheet_name=None, header=None, engine="calamine")
    for hoja in libro.values():
        textos = hoja.apply(lambda col: col.map(normalizar))
        filas_total = [i for i in range(len(hoja))
                       if textos.iloc[i].str.contains(FILAS_TOTAL).any()]
        if not filas_total:
            continue
        i = filas_total[0]
        # La columna se ubica por su encabezado, nunca por posición fija
        columnas = [j for j in range(hoja.shape[1])
                    if textos.iloc[:i, j].str.contains("criterio contable").any()]
        if len(columnas) != 1:
            break
        valor = pd.to_numeric(hoja.iat[i, columnas[0]], errors="coerce")
        if pd.isna(valor) or not 0 < valor < 100:
            raise ValueError(f"valor no válido: {hoja.iat[i, columnas[0]]!r}")
        fechas = [v for v in hoja.head(6).values.ravel() if isinstance(v, datetime) and not pd.isna(v)]
        return float(valor), (f"{fechas[0]:%Y-%m}" if fechas else None)
    vista = next(iter(libro.values())).head(10).dropna(how="all").to_string(max_colwidth=30)
    raise ValueError(f"no se halló la fila total o la columna 'criterio contable':\n{vista}")


def cargar_morosidad():
    datos, errores = {}, []
    for p in pd.period_range(PERIODO_INICIO, PERIODO_FIN, freq="M"):
        periodo = str(p)
        archivos = sorted((CRUDOS / "sbs_morosidad").glob(f"B-220512_{p.year}{p.month:02d}*.xls*"))
        if not archivos:
            errores.append((periodo, "archivo ausente"))
            continue
        try:
            valor, fecha_interna = leer_morosidad(archivos[-1])
            if fecha_interna and fecha_interna != periodo:
                logger.info(f"AVISO {archivos[-1].name}: el contenido indica {fecha_interna}")
            datos[periodo] = valor
        except Exception as e:
            errores.append((periodo, str(e)))
    logger.info(f"SBS morosidad: meses leídos={len(datos)} | con problema={len(errores)}")
    if errores:
        logger.info(f"Meses con problema: {[p for p, _ in errores]}")
        logger.info(f"Detalle del primero ({errores[0][0]}): {errores[0][1]}")
        raise SystemExit("Revise la lectura de morosidad antes de continuar (no se imputa).")
    return pd.Series(datos, name="morosidad")


def construir_panel(bcrp, morosidad):
    base = bcrp[(bcrp.index >= PERIODO_INICIO) & (bcrp.index <= PERIODO_FIN)]
    partes = []
    for variable, (segmento, plazo) in UNIDADES.items():
        partes.append(pd.DataFrame({
            "periodo": base.index, "unidad": f"{segmento} | {plazo}",
            "segmento": segmento, "plazo": plazo,
            "tasa_corp": base[variable].values,
            "tasa_ref": base["tasa_referencia_m"].values,
            "bono_10y": base["bono_10y_m"].values,
        }))
    panel = pd.concat(partes, ignore_index=True)
    panel = panel.merge(morosidad.rename_axis("periodo").reset_index(),
                        on="periodo", how="left", validate="many_to_one")
    panel["spread"] = panel["tasa_corp"] - panel["tasa_ref"]
    panel["pendiente_curva"] = panel["bono_10y"] - panel["tasa_ref"]
    # Atípicos: regla 1.5 x IQR dentro de cada unidad; solo se marcan
    q = panel.groupby("unidad")["spread"]
    q1, q3 = q.transform("quantile", 0.25), q.transform("quantile", 0.75)
    panel["atipico_spread"] = ((panel["spread"] < q1 - 1.5 * (q3 - q1)) |
                               (panel["spread"] > q3 + 1.5 * (q3 - q1))).astype(int)
    if panel.duplicated(["unidad", "periodo"]).any():
        raise ValueError("Hay llaves unidad-periodo duplicadas")
    return panel.sort_values(["unidad", "periodo"]).reset_index(drop=True)


def escribir_diccionario():
    bcrp = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/"
    filas = [
        ("periodo", "Mes de observación", "AAAA-MM", "Llave", "-"),
        ("unidad", "Segmento y plazo del crédito", "texto", "Llave", "-"),
        ("segmento", "Tipo de empresa deudora", "texto", "BCRP", bcrp),
        ("plazo", "Plazo del préstamo", "texto", "BCRP", bcrp),
        ("tasa_corp", "Tasa activa promedio en MN (TEA)", "% anual", "BCRP PN07801NM-PN07806NM", bcrp),
        ("tasa_ref", "Tasa de referencia de política monetaria", "% anual", "BCRP PD04722MM", bcrp),
        ("bono_10y", "Rendimiento del bono del gobierno a 10 años en S/", "% anual", "BCRP PD31895MM", bcrp),
        ("morosidad", "Morosidad de la banca múltiple, criterio contable SBS (cartera total)", "%",
         "SBS B-220512", "https://intranet2.sbs.gob.pe/estadistica/financiera/"),
        ("spread", "tasa_corp - tasa_ref", "puntos porcentuales", "Cálculo propio", "-"),
        ("pendiente_curva", "bono_10y - tasa_ref", "puntos porcentuales", "Cálculo propio", "-"),
        ("atipico_spread", "1 si el spread está fuera de 1.5 IQR de su unidad", "0/1", "Cálculo propio", "-"),
    ]
    lineas = ["# Diccionario de variables", "", "Frecuencia: mensual.", "",
              "| Variable | Definición | Unidad | Fuente | URL o endpoint |", "|---|---|---|---|---|"]
    lineas += ["| " + " | ".join(f) + " |" for f in filas]
    (BASE / "diccionario_variables.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main():
    configurar_log()
    logger.info("Inicio 03_limpieza_datos")
    panel = construir_panel(cargar_bcrp(), cargar_morosidad())
    salida = PROCESADOS / f"datos_procesados_{CODIGO_MATRICULA}.csv"
    panel.to_csv(salida, index=False, encoding="utf-8")
    escribir_diccionario()
    completas = panel[["tasa_corp", "tasa_ref", "bono_10y", "morosidad"]].notna().all(axis=1).sum()
    logger.info(f"Filas={len(panel)} | completas={completas} | columnas={panel.shape[1]}")
    logger.info(f"Faltantes por columna: {panel.isna().sum()[lambda s: s > 0].to_dict()}")
    logger.info(f"Atípicos marcados={panel['atipico_spread'].sum()}")
    logger.info(f"SHA-256 {salida.name}: {hashlib.sha256(salida.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
