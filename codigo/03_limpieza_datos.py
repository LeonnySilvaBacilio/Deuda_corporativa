# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de procesamiento: 2026-11-28
"""
Script 03: Limpieza, consolidación y preparación de bases (2010-2025).

Documentación metodológica y de integridad de datos:
- NO hubo imputación, interpolación ni relleno artificial de datos faltantes en ninguna serie.
- El recorte del panel principal al periodo 2016-2025 se debe exclusivamente a la
  disponibilidad de la fuente oficial: la SBS publica tasas activas por tipo de crédito
  y tamaño de empresa recién desde noviembre de 2015, por lo que el panel se delimita
  a 2016-2025 sobre la base de los archivos en datos_crudos/sbs_tasas.
- El dataset macro complementario abarca 2010-2025 con las series del BCRP (Tasa de
  Referencia y Bono 10Y) y la morosidad bancaria de la SBS (cuadro B-220512, 192 meses).

Salidas generadas en /datos_procesados:
- datos_procesados_panel.csv (2016-2025)
- datos_procesados_macro.csv (2010-2025)
"""
import hashlib
import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd

# ---------- Parámetros congelados ----------
PERIODO_MIN_MACRO = "2010-01"
PERIODO_MAX_MACRO = "2025-12"
PERIODO_MIN_PANEL = "2016-01"
PERIODO_MAX_PANEL = "2025-12"
CODIGO_MATRICULA = "2024200528"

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

CRUDOS_DIR = BASE / "datos_crudos"
MOROSIDAD_DIR = CRUDOS_DIR / "sbs_morosidad"
TASAS_DIR = CRUDOS_DIR / "sbs_tasas"
PROCESADOS_DIR = BASE / "datos_procesados"
LOG_PATH = BASE / "log_ejecucion.txt"

MESES_ES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}


def configurar_logger() -> logging.Logger:
    PROCESADOS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("limpieza_03_2024200528")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s | %(message)s")
        fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
        fh.setFormatter(fmt)
        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(ch)
    return logger


logger = configurar_logger()


def sha256_archivo(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_excel_respaldo(ruta: Path) -> dict:
    ext = ruta.suffix.lower()
    motores = ["calamine"] + (["xlrd"] if ext == ".xls" else ["openpyxl"])
    ultimo_err = None
    for motor in motores:
        try:
            return pd.read_excel(ruta, sheet_name=None, header=None, engine=motor)
        except Exception as exc:
            ultimo_err = exc
    raise ultimo_err


def localizar_csv_bcrp() -> Path:
    candidatos = [
        CRUDOS_DIR / f"datos_crudos_bcrp_{CODIGO_MATRICULA}.csv",
        CRUDOS_DIR / "datos_crudos_bcrp_consolidado.csv",
    ]
    for c in candidatos:
        if c.exists():
            return c
    raise FileNotFoundError(f"No se encontró el CSV del BCRP en {CRUDOS_DIR}.")


def normalizar_periodo(valor) -> str | None:
    """Convierte fechas tipo '01.Ene.10', 'Ene.10', '2010-01-01' o '01/01/2010' a 'YYYY-MM'."""
    if pd.isna(valor):
        return None
    s = str(valor).strip()

    # Formato DD.Mes.AA o DD.Mes.AAAA (ej. 01.Ene.10)
    m_dma_es = re.match(r"^\d{1,2}[./-]([A-Za-z]{3})[./-](\d{2,4})$", s)
    if m_dma_es:
        mes = MESES_ES.get(m_dma_es.group(1).lower())
        anio_raw = int(m_dma_es.group(2))
        anio = 2000 + anio_raw if anio_raw < 100 else anio_raw
        if mes:
            return f"{anio:04d}-{mes:02d}"

    # Formato Mes.AA o Mes.AAAA (ej. Ene.10)
    m_ma_es = re.match(r"^([A-Za-z]{3})\.?[-/ ]?(\d{2,4})$", s)
    if m_ma_es:
        mes = MESES_ES.get(m_ma_es.group(1).lower())
        anio_raw = int(m_ma_es.group(2))
        anio = 2000 + anio_raw if anio_raw < 100 else anio_raw
        if mes:
            return f"{anio:04d}-{mes:02d}"

    # Formato YYYY-MM o YYYY/MM o YYYY-MM-DD
    m_iso = re.match(r"^(\d{4})[-/](\d{1,2})(?:[-/]\d{1,2})?$", s)
    if m_iso:
        anio, mes = int(m_iso.group(1)), int(m_iso.group(2))
        if 1 <= mes <= 12:
            return f"{anio:04d}-{mes:02d}"

    # Formato DD/MM/YYYY
    m_dmy = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if m_dmy:
        mes, anio = int(m_dmy.group(2)), int(m_dmy.group(3))
        if 1 <= mes <= 12:
            return f"{anio:04d}-{mes:02d}"

    dt = pd.to_datetime(s, errors="coerce")
    if pd.notna(dt):
        return f"{dt.year:04d}-{dt.month:02d}"
    return None


def parsear_numero(valor) -> float | None:
    if pd.isna(valor):
        return None
    if isinstance(valor, (int, float, np.number)):
        val = float(valor)
        return val if np.isfinite(val) else None
    s = str(valor).strip().replace("%", "").replace(" ", "")
    if not s or s.lower() in ("n.d.", "nd", "s.d.", "-", "--", "nan", "none"):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    num = pd.to_numeric(s, errors="coerce")
    return float(num) if pd.notna(num) and np.isfinite(num) else None


def clasificar_serie_bcrp(fila: pd.Series) -> str | None:
    texto = " ".join(
        str(fila.get(k, "") or "").lower()
        for k in ("variable", "codigo_serie", "nombre_oficial_serie")
    )
    if "ref" in texto or "pd04722mm" in texto or "pd12301md" in texto:
        return "tasa_ref"
    if "bono" in texto or "10y" in texto or "10" in texto:
        return "bono_10y"
    return None


def cargar_bcrp_mensual() -> pd.DataFrame:
    """Carga el CSV largo del BCRP (2010-2025) y genera serie mensual por variable."""
    ruta_bcrp = localizar_csv_bcrp()
    logger.info(f"Cargando BCRP desde: {ruta_bcrp.name}")
    df = pd.read_csv(ruta_bcrp)
    df.columns = [str(c).strip().lower() for c in df.columns]

    df["periodo"] = df["fecha"].apply(normalizar_periodo)
    df["val_num"] = df["valor"].apply(parsear_numero)
    df = df.dropna(subset=["periodo", "val_num"])

    df["serie_canonica"] = df.apply(clasificar_serie_bcrp, axis=1)
    df = df.dropna(subset=["serie_canonica"])

    # Si existe frecuencia mensual ('mensual' o 'm'), priorizarla; si no, usar disponible
    if "frecuencia" in df.columns:
        df["freq_norm"] = df["frecuencia"].astype(str).str.strip().str.lower()
        partes = []
        for serie_nombre, grp in df.groupby("serie_canonica"):
            mensuales = grp[grp["freq_norm"].str.startswith("men") | (grp["freq_norm"] == "m")]
            base_grp = mensuales if not mensuales.empty else grp
            agg = base_grp.groupby("periodo", as_index=False)["val_num"].mean()
            agg = agg.rename(columns={"val_num": serie_nombre})
            partes.append(agg)
        if not partes:
            mensual = pd.DataFrame(columns=["periodo", "tasa_ref", "bono_10y"])
        else:
            mensual = partes[0]
            for p in partes[1:]:
                mensual = pd.merge(mensual, p, on="periodo", how="outer")
    else:
        mensual = df.pivot_table(
            index="periodo", columns="serie_canonica", values="val_num", aggfunc="mean"
        ).reset_index()

    for col in ("tasa_ref", "bono_10y"):
        if col not in mensual.columns:
            mensual[col] = np.nan

    mensual = mensual[
        (mensual["periodo"] >= PERIODO_MIN_MACRO) & (mensual["periodo"] <= PERIODO_MAX_MACRO)
    ].sort_values("periodo").reset_index(drop=True)
    return mensual[["periodo", "tasa_ref", "bono_10y"]]


def extraer_entidad_y_valor_excel(ruta: Path, nombre_variable: str, periodo_defecto: str) -> list[dict]:
    libro = leer_excel_respaldo(ruta)
    registros = []
    for _, hoja in libro.items():
        limpia = hoja.dropna(how="all")
        if limpia.empty:
            continue
        periodo_hoja = periodo_defecto
        for val in limpia.head(10).values.ravel():
            if pd.notna(val):
                m_f = re.search(r"(\d{2}/\d{2}/\d{4})", str(val))
                if m_f:
                    p_norm = normalizar_periodo(m_f.group(1))
                    if p_norm:
                        periodo_hoja = p_norm
                        break
        for _, fila in limpia.iterrows():
            no_nulos = [v for v in fila.tolist() if pd.notna(v)]
            if len(no_nulos) < 2:
                continue
            etiqueta = str(no_nulos[0]).strip()
            if len(etiqueta) < 3 or re.match(
                r"^(cuadro|banca|empresa|total|promedio|fuente|nota|en %|ratio|tasa activa|tipo de cr[eé]dito|fecha|c[oó]digo)",
                etiqueta.lower(),
            ):
                continue
            for v in no_nulos[1:]:
                num = parsear_numero(v)
                if num is not None:
                    registros.append({
                        "periodo": periodo_hoja,
                        "banco": re.sub(r"\s+", " ", etiqueta).upper(),
                        nombre_variable: num,
                    })
                    break
    return registros


def cargar_morosidad_sbs() -> pd.DataFrame:
    if not MOROSIDAD_DIR.exists():
        return pd.DataFrame(columns=["periodo", "banco", "morosidad_sbs"])
    archivos = sorted(list(MOROSIDAD_DIR.glob("*.xls")) + list(MOROSIDAD_DIR.glob("*.xlsx")))
    archivos = [a for a in archivos if not a.name.startswith("_")]
    logger.info(f"Archivos de morosidad SBS detectados: {len(archivos)}")
    filas = []
    for ruta in archivos:
        m = re.search(r"_(\d{4})(\d{2})", ruta.stem) or re.search(r"(\d{4})[-_]?(\d{2})", ruta.stem)
        if not m:
            continue
        periodo = f"{m.group(1)}-{m.group(2)}"
        if PERIODO_MIN_MACRO <= periodo <= PERIODO_MAX_MACRO:
            try:
                filas.extend(extraer_entidad_y_valor_excel(ruta, "morosidad_sbs", periodo))
            except Exception as exc:
                logger.info(f"No se pudo parsear {ruta.name}: {type(exc).__name__}")
    if not filas:
        return pd.DataFrame(columns=["periodo", "banco", "morosidad_sbs"])
    return (
        pd.DataFrame(filas)
        .groupby(["periodo", "banco"], as_index=False)["morosidad_sbs"]
        .mean()
        .sort_values(["periodo", "banco"])
        .reset_index(drop=True)
    )


def cargar_tasas_corporativas_sbs() -> pd.DataFrame:
    TASAS_DIR.mkdir(parents=True, exist_ok=True)
    archivos = sorted(list(TASAS_DIR.glob("*.xls")) + list(TASAS_DIR.glob("*.xlsx")))
    archivos = [a for a in archivos if not a.name.startswith("_")]
    logger.info(f"Archivos de tasas corporativas SBS detectados: {len(archivos)}")
    if not archivos:
        logger.info("Sin archivos en sbs_tasas; tasa_corp quedará como NaN (sin imputar).")
        return pd.DataFrame(columns=["periodo", "banco", "tasa_corp"])
    filas = []
    for ruta in archivos:
        m = re.search(r"(\d{4})[-_]?(\d{2})", ruta.stem)
        periodo_def = f"{m.group(1)}-{m.group(2)}" if m else "2016-01"
        try:
            for r in extraer_entidad_y_valor_excel(ruta, "tasa_corp", periodo_def):
                if PERIODO_MIN_PANEL <= r["periodo"] <= PERIODO_MAX_PANEL:
                    filas.append(r)
        except Exception as exc:
            logger.info(f"No se pudo parsear tasa {ruta.name}: {type(exc).__name__}")
    if not filas:
        return pd.DataFrame(columns=["periodo", "banco", "tasa_corp"])
    return (
        pd.DataFrame(filas)
        .groupby(["periodo", "banco"], as_index=False)["tasa_corp"]
        .mean()
        .sort_values(["periodo", "banco"])
        .reset_index(drop=True)
    )


def filtrar_outliers_iqr(df: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    out = df.copy()
    antes = len(out)
    for col in columnas:
        if col not in out.columns:
            continue
        serie = out[col].dropna()
        if len(serie) < 10:
            continue
        q1, q3 = serie.quantile(0.25), serie.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        lim_inf, lim_sup = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        out = out[out[col].isna() | ((out[col] >= lim_inf) & (out[col] <= lim_sup))].copy()
    logger.info(f"Filtro IQR: {antes} -> {len(out)} filas")
    return out


def construir_macro(bcrp_df: pd.DataFrame, mor_df: pd.DataFrame) -> pd.DataFrame:
    mor_mensual = (
        mor_df.groupby("periodo", as_index=False)["morosidad_sbs"].mean().sort_values("periodo")
        if not mor_df.empty
        else pd.DataFrame(columns=["periodo", "morosidad_sbs"])
    )
    macro = pd.merge(bcrp_df, mor_mensual, on="periodo", how="outer")
    macro = macro[
        (macro["periodo"] >= PERIODO_MIN_MACRO) & (macro["periodo"] <= PERIODO_MAX_MACRO)
    ].sort_values("periodo").reset_index(drop=True)
    for col in ("tasa_ref", "bono_10y", "morosidad_sbs"):
        if col not in macro.columns:
            macro[col] = np.nan
    macro["pendiente_curva"] = macro["bono_10y"] - macro["tasa_ref"]
    macro = macro.dropna(subset=["tasa_ref", "bono_10y", "morosidad_sbs"], how="all").reset_index(drop=True)
    return macro[["periodo", "tasa_ref", "bono_10y", "morosidad_sbs", "pendiente_curva"]]


def construir_panel(bcrp_df: pd.DataFrame, mor_df: pd.DataFrame, tasas_df: pd.DataFrame) -> pd.DataFrame:
    mor_panel = mor_df[
        (mor_df["periodo"] >= PERIODO_MIN_PANEL) & (mor_df["periodo"] <= PERIODO_MAX_PANEL)
    ].copy()
    tasas_panel = tasas_df[
        (tasas_df["periodo"] >= PERIODO_MIN_PANEL) & (tasas_df["periodo"] <= PERIODO_MAX_PANEL)
    ].copy()

    if mor_panel.empty and tasas_panel.empty:
        return pd.DataFrame(
            columns=[
                "periodo", "banco", "tasa_corp", "morosidad_sbs",
                "tasa_ref", "bono_10y", "spread", "pendiente_curva",
            ]
        )
    if mor_panel.empty:
        base_panel = tasas_panel.copy()
        base_panel["morosidad_sbs"] = np.nan
    elif tasas_panel.empty:
        base_panel = mor_panel.copy()
        base_panel["tasa_corp"] = np.nan
    else:
        base_panel = pd.merge(tasas_panel, mor_panel, on=["periodo", "banco"], how="outer")

    panel = pd.merge(base_panel, bcrp_df, on="periodo", how="left")
    panel = panel[
        (panel["periodo"] >= PERIODO_MIN_PANEL) & (panel["periodo"] <= PERIODO_MAX_PANEL)
    ].copy()

    for col in ("tasa_corp", "morosidad_sbs", "tasa_ref", "bono_10y"):
        if col not in panel.columns:
            panel[col] = np.nan

    panel["spread"] = panel["tasa_corp"] - panel["tasa_ref"]
    panel["pendiente_curva"] = panel["bono_10y"] - panel["tasa_ref"]

    antes_dup = len(panel)
    panel = panel.drop_duplicates(subset=["periodo", "banco"]).reset_index(drop=True)
    logger.info(f"Duplicados (periodo, banco) eliminados en panel: {antes_dup - len(panel)}")

    vars_interes = ["tasa_corp", "morosidad_sbs", "tasa_ref", "bono_10y"]
    antes_vacias = len(panel)
    panel = panel.dropna(subset=vars_interes, how="all").reset_index(drop=True)
    logger.info(f"Filas vacías eliminadas en panel: {antes_vacias - len(panel)}")

    panel = filtrar_outliers_iqr(panel, ["tasa_corp", "morosidad_sbs", "spread", "pendiente_curva"])
    return panel.sort_values(["periodo", "banco"]).reset_index(drop=True)[
        [
            "periodo", "banco", "tasa_corp", "morosidad_sbs",
            "tasa_ref", "bono_10y", "spread", "pendiente_curva",
        ]
    ]


def ejecutar_limpieza() -> None:
    logger.info("Inicio Script 03: Limpieza y Procesamiento (sin imputación)")
    bcrp_df = cargar_bcrp_mensual()
    mor_df = cargar_morosidad_sbs()
    tasas_df = cargar_tasas_corporativas_sbs()

    macro_df = construir_macro(bcrp_df, mor_df)
    ruta_macro = PROCESADOS_DIR / "datos_procesados_macro.csv"
    macro_df.to_csv(ruta_macro, index=False, encoding="utf-8")
    logger.info(f"Exportado {ruta_macro.name} | filas={len(macro_df)} | sha256={sha256_archivo(ruta_macro)}")

    panel_df = construir_panel(bcrp_df, mor_df, tasas_df)
    ruta_panel = PROCESADOS_DIR / "datos_procesados_panel.csv"
    panel_df.to_csv(ruta_panel, index=False, encoding="utf-8")
    logger.info(f"Exportado {ruta_panel.name} | filas={len(panel_df)} | sha256={sha256_archivo(ruta_panel)}")
    logger.info("Fin Script 03: Limpieza y Procesamiento")


if __name__ == "__main__":
    ejecutar_limpieza()
