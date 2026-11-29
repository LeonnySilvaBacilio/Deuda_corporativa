# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de extracción: 2026-11-28
"""
Script 04: tablas y figuras del artículo a partir de datos_procesados.

1. Descriptivos y correlación.        2. Raíz unitaria (ADF) y cointegración (Engle-Granger).
3. Panel en niveles, efectos fijos.   4. Panel en primeras diferencias con rezagos.
5. Traspaso por segmento y plazo.     6. Figuras.

Errores estándar del panel: Driscoll-Kraay (pocas unidades, muchos meses, choques comunes).
No se usan efectos fijos por mes: tasa_ref, pendiente y morosidad son comunes a las 6 unidades.
Por lo mismo, en un panel balanceado FE y RE dan iguales pendientes y Hausman no informa.
"""
import logging
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.tsa.stattools import adfuller, coint

CODIGO_MATRICULA = "2024200528"
REZAGOS = 3  # rezagos del cambio en la tasa de referencia

if "__file__" in globals():
    BASE = Path(__file__).resolve().parents[1]
else:
    BASE = Path("drive/MyDrive/LEONNY YUVELI SILVA BACILIO/"
                "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO")
SALIDAS = BASE / "salidas"
TERMINOS_REF = ["d_tasa_ref"] + [f"d_tasa_ref_l{k}" for k in range(1, REZAGOS + 1)]

logger = logging.getLogger("analisis_04")


def configurar_log():
    SALIDAS.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        for h in (logging.FileHandler(BASE / "log_ejecucion.txt", encoding="utf-8"),
                  logging.StreamHandler()):
            h.setFormatter(formato)
            logger.addHandler(h)


def guardar(tabla, nombre):
    tabla.to_csv(SALIDAS / nombre, index=False, encoding="utf-8")
    logger.info(f"{nombre} | filas={len(tabla)}")
    print(tabla.round(4).to_string(index=False), "\n")


def max_rezagos(t):
    """Regla de Newey-West para el número de rezagos."""
    return int(np.floor(4 * (t / 100) ** (2 / 9)))


def descriptivos(panel, mensual):
    filas = []
    # Las variables comunes se describen una sola vez por mes
    series = [(f"tasa_corp: {u}", g["tasa_corp"]) for u, g in panel.groupby("unidad")]
    series += [(v, mensual[v]) for v in ("tasa_ref", "bono_10y", "pendiente_curva", "morosidad")]
    for nombre, s in series:
        s = s.dropna()
        filas.append({"variable": nombre, "n": len(s), "media": s.mean(), "mediana": s.median(),
                      "desv_est": s.std(), "min": s.min(), "max": s.max()})
    guardar(pd.DataFrame(filas), "tabla_01_descriptivos.csv")
    corr = panel[["tasa_corp", "spread", "tasa_ref", "pendiente_curva", "morosidad"]].corr()
    guardar(corr.rename_axis("variable").reset_index(), "tabla_02_correlacion.csv")
    return corr


def estacionariedad(panel, mensual):
    series = [(f"tasa_corp: {u}", g.sort_values("periodo")["tasa_corp"])
              for u, g in panel.groupby("unidad")]
    series += [(v, mensual[v]) for v in ("tasa_ref", "pendiente_curva", "morosidad")]
    filas = []
    for nombre, s in series:
        for forma, x in (("nivel", s), ("diferencia", s.diff())):
            stat, p = adfuller(x.dropna(), autolag="AIC")[:2]
            filas.append({"serie": nombre, "forma": forma, "adf": stat, "p_valor": p})
    guardar(pd.DataFrame(filas), "tabla_03_raiz_unitaria.csv")
    filas = []
    for u, g in panel.groupby("unidad"):
        g = g.dropna(subset=["tasa_corp", "tasa_ref"]).sort_values("periodo")
        stat, p = coint(g["tasa_corp"], g["tasa_ref"])[:2]
        filas.append({"unidad": u, "engle_granger": stat, "p_valor": p})
    guardar(pd.DataFrame(filas), "tabla_04_cointegracion.csv")


def ajustar_panel(datos, formula):
    """MCO con efectos fijos por unidad y errores Driscoll-Kraay."""
    datos = datos.sort_values(["periodo", "unidad"])
    tiempo = pd.factorize(datos["periodo"], sort=True)[0]
    return smf.ols(formula, data=datos).fit(
        cov_type="hac-groupsum",
        cov_kwds={"time": tiempo, "maxlags": max_rezagos(tiempo.max() + 1)},
        use_t=True)


def tabla_coeficientes(modelo, nombre_modelo):
    t = pd.DataFrame({"termino": modelo.params.index, "coeficiente": modelo.params.values,
                      "error_estandar": modelo.bse.values, "p_valor": modelo.pvalues.values})
    t = t[~t["termino"].str.startswith(("C(unidad)", "Intercept"))].copy()
    t["modelo"], t["n"], t["r2"] = nombre_modelo, int(modelo.nobs), modelo.rsquared
    return t


def traspaso(modelo):
    """Suma de los coeficientes del cambio de la tasa de referencia y su error estándar."""
    pesos = np.array([1.0 if n in TERMINOS_REF else 0.0 for n in modelo.params.index])
    efecto = float(pesos @ modelo.params.values)
    error = float(np.sqrt(pesos @ np.asarray(modelo.cov_params()) @ pesos))
    return efecto, error


def preparar_diferencias(panel, mensual):
    m = mensual.copy()
    for v in ("tasa_ref", "bono_10y", "morosidad"):
        m[f"d_{v}"] = m[v].diff()
    for k in range(1, REZAGOS + 1):
        m[f"d_tasa_ref_l{k}"] = m["d_tasa_ref"].shift(k)
    cols = ["periodo", *TERMINOS_REF, "d_bono_10y", "d_morosidad"]
    d = panel.sort_values(["unidad", "periodo"]).copy()
    d["d_tasa_corp"] = d.groupby("unidad")["tasa_corp"].diff()
    d = d.merge(m[cols], on="periodo", how="left")
    return d.dropna(subset=["d_tasa_corp", *cols[1:]])


def modelos(panel, mensual):
    niveles = panel.dropna(subset=["tasa_corp", "tasa_ref", "pendiente_curva", "morosidad"])
    m1 = ajustar_panel(niveles, "tasa_corp ~ tasa_ref + pendiente_curva + morosidad + C(unidad)")
    dif = preparar_diferencias(panel, mensual)
    derecha = " + ".join(TERMINOS_REF + ["d_bono_10y", "d_morosidad"])
    m2 = ajustar_panel(dif, f"d_tasa_corp ~ {derecha} + C(unidad)")
    guardar(pd.concat([tabla_coeficientes(m1, "Niveles FE"),
                       tabla_coeficientes(m2, "Diferencias FE")]), "tabla_05_panel.csv")
    efecto, error = traspaso(m2)
    filas = [{"unidad": "PANEL", "traspaso_acumulado": efecto, "error_estandar": error,
              "n": int(m2.nobs)}]
    for u, g in dif.groupby("unidad"):
        g = g.sort_values("periodo")
        m = smf.ols(f"d_tasa_corp ~ {derecha}", data=g).fit(
            cov_type="HAC", cov_kwds={"maxlags": max_rezagos(len(g))})
        efecto, error = traspaso(m)
        filas.append({"unidad": u, "traspaso_acumulado": efecto, "error_estandar": error,
                      "n": int(m.nobs)})
    tabla = pd.DataFrame(filas)
    guardar(tabla, "tabla_06_traspaso.csv")
    return tabla


def terminar(figura, nombre):
    figura.tight_layout()
    figura.savefig(SALIDAS / nombre, dpi=200)
    plt.close(figura)
    logger.info(f"Figura {nombre}")


def figuras(panel, mensual, corr, tabla_traspaso):
    fechas = lambda s: pd.to_datetime(s + "-01")

    fig, ejes = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    for eje, plazo in zip(ejes, ["Hasta 360 días", "Más de 360 días"]):
        for seg, g in panel[panel["plazo"] == plazo].groupby("segmento"):
            eje.plot(fechas(g["periodo"]), g["tasa_corp"], label=seg)
        eje.plot(fechas(mensual["periodo"]), mensual["tasa_ref"], "k--", label="Tasa de referencia")
        eje.set_title(f"Préstamos: {plazo.lower()}")
        eje.set_ylabel("% anual")
        eje.legend(fontsize=8)
    terminar(fig, "figura_01_tasas.png")

    fig, eje = plt.subplots(figsize=(10, 5))
    for u, g in panel.groupby("unidad"):
        eje.plot(fechas(g["periodo"]), g["spread"], label=u)
    eje.set_title("Spread sobre la tasa de referencia")
    eje.set_ylabel("Puntos porcentuales")
    eje.legend(fontsize=8)
    terminar(fig, "figura_02_spread.png")

    fig, eje = plt.subplots(figsize=(10, 5))
    t = tabla_traspaso[tabla_traspaso["unidad"] != "PANEL"]
    eje.barh(t["unidad"], t["traspaso_acumulado"], xerr=1.96 * t["error_estandar"])
    eje.axvline(1, color="gray", linestyle="--")
    eje.set_title(f"Traspaso acumulado a {REZAGOS} meses (IC 95 %)")
    terminar(fig, "figura_03_traspaso.png")

    fig, eje = plt.subplots(figsize=(7, 6))
    imagen = eje.imshow(corr, vmin=-1, vmax=1, cmap="RdBu_r")
    eje.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
    eje.set_yticks(range(len(corr)), corr.index)
    for i in range(len(corr)):
        for j in range(len(corr)):
            eje.text(j, i, f"{corr.iat[i, j]:.2f}", ha="center", va="center", fontsize=9)
    fig.colorbar(imagen)
    eje.set_title("Correlación de Pearson")
    terminar(fig, "figura_04_correlacion.png")


def main():
    configurar_log()
    logger.info("Inicio 04_analisis")
    panel = pd.read_csv(BASE / "datos_procesados" / f"datos_procesados_{CODIGO_MATRICULA}.csv")
    columnas = ["periodo", "tasa_ref", "bono_10y", "pendiente_curva", "morosidad"]
    mensual = panel[columnas].drop_duplicates("periodo").sort_values("periodo").reset_index(drop=True)
    corr = descriptivos(panel, mensual)
    estacionariedad(panel, mensual)
    tabla = modelos(panel, mensual)
    figuras(panel, mensual, corr, tabla)
    logger.info("Fin 04_analisis")


if __name__ == "__main__":
    main()
