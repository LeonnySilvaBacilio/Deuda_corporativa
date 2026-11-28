# Leonny Yuveli Silva Bacilio
# 2024200528
# Tema N.º 58: Costo de la deuda corporativa en el Perú y su relación con la tasa de referencia
# Fecha de análisis: 2026-11-28
"""
Script 04: Econometría de Panel (2016-2025), Serie de Tiempo Macro (2010-2025) y Gráficos.

Reglas de integridad y rigor econométrico:
- NO realiza imputación ni simulación de datos faltantes.
- Usa 'banco' como entidad y 'periodo' (convertido a índice temporal/numérico ordenado) como tiempo.
- Evalúa Hausman (Efectos Fijos vs. Efectos Aleatorios), errores robustos clusterizados por banco
  (o Driscoll-Kraay si el panel es balanceado), OLS con HAC (Newey-West) y prueba ADF.
"""
!pip install -q linearmodels
import logging
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from linearmodels.panel import PanelOLS, RandomEffects
from scipy import stats

# ---------- Configuración de rutas con os.path.join ----------
BASE_DIR = os.path.join(
    "/content/drive/MyDrive/LEONNY YUVELI SILVA BACILIO",
    "3_Base de datos y codigo_LEONNY YUVELI SILVA BACILIO",
)
PROCESADOS_DIR = os.path.join(BASE_DIR, "datos_procesados")
SALIDAS_DIR = os.path.join(BASE_DIR, "salidas")
LOG_PATH = os.path.join(BASE_DIR, "log_ejecucion.txt")

RUTA_PANEL = os.path.join(PROCESADOS_DIR, "datos_procesados_panel.csv")
RUTA_MACRO = os.path.join(PROCESADOS_DIR, "datos_procesados_macro.csv")


def configurar_logger() -> logging.Logger:
    """Configura el registro de ejecución en consola y en log_ejecucion.txt."""
    os.makedirs(SALIDAS_DIR, exist_ok=True)
    logger = logging.getLogger("econometria_04_2024200528")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        formato = logging.Formatter("%(asctime)s | %(message)s")
        fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
        fh.setFormatter(formato)
        ch = logging.StreamHandler()
        ch.setFormatter(formato)
        logger.addHandler(fh)
        logger.addHandler(ch)
    return logger


logger = configurar_logger()


def estadisticos_y_correlaciones(panel_df: pd.DataFrame) -> None:
    """
    1. Calcula Media, Mediana, Desv. Est., Min y Max para el Panel (2016-2025)
    y genera la Matriz de Correlación de Pearson guardada en CSV.
    """
    logger.info("Calculando estadísticos descriptivos y matriz de correlación de Pearson...")
    if panel_df.empty:
        logger.warning("El dataset de panel está vacío; se omiten estadísticos del panel.")
        return

    cols_candidatas = [
        "spread",
        "tasa_ref",
        "pendiente_curva",
        "morosidad_sbs",
        "tasa_corp",
        "bono_10y",
    ]
    cols_num = [c for c in cols_candidatas if c in panel_df.columns]

    filas_desc = []
    for col in cols_num:
        serie = pd.to_numeric(panel_df[col], errors="coerce").dropna()
        if serie.empty:
            continue
        filas_desc.append({
            "variable": col,
            "n": int(len(serie)),
            "media": float(serie.mean()),
            "mediana": float(serie.median()),
            "desv_est": float(serie.std()),
            "min": float(serie.min()),
            "max": float(serie.max()),
        })

    if filas_desc:
        desc_df = pd.DataFrame(filas_desc)
        ruta_desc = os.path.join(SALIDAS_DIR, "estadisticos_descriptivos_panel.csv")
        desc_df.to_csv(ruta_desc, index=False, encoding="utf-8")
        logger.info(f"Guardado {ruta_desc}")

    # Matriz de correlación de Pearson
    sub_corr = panel_df[cols_num].apply(pd.to_numeric, errors="coerce")
    # Mantener solo columnas con al menos 2 observaciones no nulas
    sub_corr = sub_corr[[c for c in sub_corr.columns if sub_corr[c].notna().sum() >= 2]]
    if sub_corr.shape[1] >= 2:
        corr_pearson = sub_corr.corr(method="pearson")
        ruta_corr = os.path.join(SALIDAS_DIR, "matriz_correlacion_pearson_panel.csv")
        corr_pearson.to_csv(ruta_corr, encoding="utf-8")
        logger.info(f"Guardado {ruta_corr}")


def prueba_hausman_fe_re(fe_res, re_res) -> tuple[float | None, float | None, int | None]:
    """
    Calcula el estadístico de Hausman comparando coeficientes comunes entre
    Efectos Fijos (FE) y Efectos Aleatorios (RE):
    H = (b_FE - b_RE)' [Var(b_FE) - Var(b_RE)]^{-1} (b_FE - b_RE).
    """
    b_fe = fe_res.params
    b_re = re_res.params
    comunes = [idx for idx in b_fe.index if idx in b_re.index]
    if not comunes:
        return None, None, None

    diff = (b_fe.loc[comunes] - b_re.loc[comunes]).to_numpy(dtype=float)
    cov_fe = fe_res.cov.loc[comunes, comunes].to_numpy(dtype=float)
    cov_re = re_res.cov.loc[comunes, comunes].to_numpy(dtype=float)
    var_diff = cov_fe - cov_re

    gl = len(comunes)
    try:
        inv_var_diff = np.linalg.pinv(var_diff)
        estadistico_h = float(diff.T @ inv_var_diff @ diff)
        estadistico_h = max(estadistico_h, 0.0)
        p_valor = float(1.0 - stats.chi2.cdf(estadistico_h, df=gl))
        return estadistico_h, p_valor, gl
    except Exception as exc:
        logger.warning(f"No se pudo calcular la prueba de Hausman: {exc}")
        return None, None, None


def estimar_modelo_panel(panel_df: pd.DataFrame) -> None:
    """
    2. Modelo de Panel (2016-2025):
    - Construye PanelData con 'banco' como entidad y 'periodo' como tiempo.
    - Ejecuta prueba de Hausman entre Efectos Fijos y Aleatorios e imprime el p-valor.
    - Estima Efectos Fijos con errores robustos (clusterizados por banco; o Driscoll-Kraay si aplica).
    - Exporta resultados_regresion_panel.csv.
    """
    logger.info("Iniciando estimación del Modelo de Panel (2016-2025)...")
    y_col = "spread"
    x_cols = ["tasa_ref", "pendiente_curva", "morosidad_sbs"]

    faltantes = [c for c in [y_col] + x_cols if c not in panel_df.columns]
    if faltantes:
        logger.warning(f"Faltan columnas para el modelo de panel: {faltantes}")
        return

    df_mod = panel_df[["banco", "periodo", y_col] + x_cols].copy()
    for c in [y_col] + x_cols:
        df_mod[c] = pd.to_numeric(df_mod[c], errors="coerce")

    # Eliminar filas con valores faltantes en las variables del modelo sin imputar
    df_mod = df_mod.dropna(subset=["banco", "periodo", y_col] + x_cols).copy()
    if len(df_mod) < 20 or df_mod["banco"].nunique() < 2 or df_mod["periodo"].nunique() < 2:
        logger.warning(
            f"Observaciones válidas insuficientes para estimar panel de 'spread' (n={len(df_mod)}). "
            "Verifica que 'tasa_corp' esté cargada en 2016-2025 sin imputar."
        )
        return

    # Convertir 'periodo' (ej. '2016-01') a Timestamp mensual para el índice temporal del panel
    df_mod["fecha_periodo"] = pd.to_datetime(df_mod["periodo"].astype(str) + "-01", errors="coerce")
    df_mod = df_mod.dropna(subset=["fecha_periodo"]).copy()
    df_panel = df_mod.set_index(["banco", "fecha_periodo"]).sort_index()

    # Estimar Efectos Fijos y Efectos Aleatorios sin covarianzas robustas para Hausman
    mod_fe_base = PanelOLS(df_panel[y_col], df_panel[x_cols], entity_effects=True)
    res_fe_base = mod_fe_base.fit(cov_type="unadjusted")

    mod_re_base = RandomEffects(df_panel[y_col], df_panel[x_cols])
    res_re_base = mod_re_base.fit(cov_type="unadjusted")

    h_stat, h_pval, h_gl = prueba_hausman_fe_re(res_fe_base, res_re_base)
    if h_pval is not None:
        print(
            f"Prueba de Hausman (FE vs. RE): estadístico = {h_stat:.4f}, "
            f"gl = {h_gl}, p-valor = {h_pval:.4g}"
        )
        logger.info(f"Hausman stat={h_stat:.4f} | gl={h_gl} | p-valor={h_pval:.4g}")
        decision = "Efectos Fijos (se rechaza H0 al 5%)" if h_pval < 0.05 else "Efectos Aleatorios (no se rechaza H0 al 5%)"
        print(f"Sugerencia de Hausman: {decision}")
    else:
        print("Prueba de Hausman: no disponible por singularidad o falta de variabilidad.")

    # Estimación principal con Efectos Fijos y errores robustos (clusterizados por banco;
    # si el panel está estrictamente balanceado, se puede usar kernel='bartlett' / Driscoll-Kraay)
    n_entidades = df_panel.index.get_level_values(0).nunique()
    n_periodos = df_panel.index.get_level_values(1).nunique()
    es_balanceado = (len(df_panel) == n_entidades * n_periodos)

    if es_balanceado:
        res_fe_rob = mod_fe_base.fit(cov_type="kernel", kernel="bartlett")
        etiqueta_ee = "Driscoll-Kraay (Bartlett)"
    else:
        res_fe_rob = mod_fe_base.fit(cov_type="clustered", cluster_entity=True)
        etiqueta_ee = "Clusterizado por banco"

    logger.info(f"Modelo FE estimado con errores robustos: {etiqueta_ee}")

    tabla_resultados = pd.DataFrame({
        "variable": res_fe_rob.params.index,
        "beta": res_fe_rob.params.values,
        "error_estandar": res_fe_rob.std_errors.values,
        "estadistico_t": res_fe_rob.tstats.values,
        "p_valor": res_fe_rob.pvalues.values,
        "tipo_error_estandar": etiqueta_ee,
        "n_observaciones": int(res_fe_rob.nobs),
        "r2_within": float(res_fe_rob.rsquared_within),
    })

    ruta_res_panel = os.path.join(SALIDAS_DIR, "resultados_regresion_panel.csv")
    tabla_resultados.to_csv(ruta_res_panel, index=False, encoding="utf-8")
    logger.info(f"Guardado {ruta_res_panel}")


def estimar_submodelo_serie_tiempo(macro_df: pd.DataFrame) -> None:
    """
    3. Submodelo de Serie de Tiempo (2010-2025):
    - Regresión MCO de bono_10y en función de tasa_ref con errores HAC (Newey-West).
    - Prueba de Dickey-Fuller Aumentada (ADF) a ambas series para verificar estacionariedad.
    """
    logger.info("Iniciando Submodelo de Serie de Tiempo (2010-2025)...")
    if macro_df.empty or "bono_10y" not in macro_df.columns or "tasa_ref" not in macro_df.columns:
        logger.warning("Faltan series 'bono_10y' o 'tasa_ref' en el dataset macro.")
        return

    df_ts = macro_df[["periodo", "bono_10y", "tasa_ref"]].copy()
    df_ts["bono_10y"] = pd.to_numeric(df_ts["bono_10y"], errors="coerce")
    df_ts["tasa_ref"] = pd.to_numeric(df_ts["tasa_ref"], errors="coerce")
    df_ts = df_ts.sort_values("periodo").dropna(subset=["bono_10y", "tasa_ref"]).copy()

    if len(df_ts) < 12:
        logger.warning("Observaciones insuficientes para el submodelo de serie de tiempo.")
        return

    # Prueba ADF para ambas series en niveles
    for col in ("tasa_ref", "bono_10y"):
        serie = df_ts[col].to_numpy(dtype=float)
        adf_stat, adf_p, lags, _, crit_vals, _ = adfuller(serie, autolag="AIC")
        estacionaria = adf_p < 0.05
        print(
            f"ADF [{col}] (niveles): estadístico = {adf_stat:.4f}, rezagos = {lags}, "
            f"p-valor = {adf_p:.4g}, estacionaria_5pct = {estacionaria}"
        )
        logger.info(
            f"ADF {col} | stat={adf_stat:.4f} | lags={lags} | p={adf_p:.4g} | crit_5%={crit_vals.get('5%')}"
        )

    # Regresión MCO de bono_10y en función de tasa_ref con errores HAC (Newey-West)
    X = sm.add_constant(df_ts["tasa_ref"].to_numpy(dtype=float))
    y = df_ts["bono_10y"].to_numpy(dtype=float)
    max_lags = max(1, int(np.floor(4 * (len(df_ts) / 100.0) ** (2 / 9))))
    modelo_hac = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": max_lags})

    print("\n--- Submodelo Serie de Tiempo: bono_10y ~ tasa_ref (HAC Newey-West) ---")
    print(modelo_hac.summary())

    df_hac = pd.DataFrame({
        "termino": ["constante", "tasa_ref"],
        "coeficiente": modelo_hac.params,
        "error_estandar_hac": modelo_hac.bse,
        "estadistico_z": modelo_hac.tvalues,
        "p_valor_hac": modelo_hac.pvalues,
        "rezagos_hac": max_lags,
        "n_observaciones": int(modelo_hac.nobs),
        "r2": float(modelo_hac.rsquared),
    })
    ruta_hac = os.path.join(SALIDAS_DIR, "resultados_submodelo_macro_hac.csv")
    df_hac.to_csv(ruta_hac, index=False, encoding="utf-8")
    logger.info(f"Guardado {ruta_hac}")


def generar_graficos(panel_df: pd.DataFrame, macro_df: pd.DataFrame) -> None:
    """
    4. Genera los 4 gráficos profesionales en /salidas usando matplotlib y seaborn:
    - Gráfico 1: Línea de tiempo del Spread promedio mensual (2016-2025).
    - Gráfico 2: Boxplot de Morosidad agrupado por Año resaltando atípicos.
    - Gráfico 3: Dispersión Morosidad vs. Spread con recta OLS e intervalo de confianza.
    - Gráfico 4: Mapa de calor (sns.heatmap) de correlación de variables del panel.
    """
    sns.set_theme(style="whitegrid", context="notebook")

    # --- Gráfico 1: Evolución temporal del Spread promedio mensual (2016-2025) ---
    fig, ax = plt.subplots(figsize=(11, 5.5), dpi=150)
    if not panel_df.empty and "spread" in panel_df.columns and panel_df["spread"].notna().any():
        serie_sp = (
            panel_df.dropna(subset=["spread"])
            .assign(spread_num=lambda d: pd.to_numeric(d["spread"], errors="coerce"))
            .dropna(subset=["spread_num"])
            .groupby("periodo", as_index=False)["spread_num"]
            .mean()
            .sort_values("periodo")
        )
        serie_sp["fecha"] = pd.to_datetime(serie_sp["periodo"].astype(str) + "-01", errors="coerce")
        serie_sp = serie_sp.dropna(subset=["fecha"])
        sns.lineplot(
            data=serie_sp,
            x="fecha",
            y="spread_num",
            ax=ax,
            color="#1f4e78",
            linewidth=2.2,
            marker="o",
            markersize=3.5,
        )
        ax.axhline(0, color="#666666", linestyle="--", linewidth=1.0)
        ax.set_ylabel("Spread Promedio (p.p.)")
        ax.set_title(
            "Evolución del Spread Corporativo Promedio Mensual (2016–2025)",
            fontsize=13,
            fontweight="bold",
            pad=12,
        )
    else:
        ax.text(
            0.5,
            0.5,
            "Sin observaciones válidas de 'spread' en 2016–2025\n(sin imputar valores faltantes)",
            ha="center",
            va="center",
            fontsize=11,
            transform=ax.transAxes,
        )
        ax.set_ylabel("Spread Promedio (p.p.)")
        ax.set_title(
            "Evolución del Spread Corporativo Promedio Mensual (2016–2025)",
            fontsize=13,
            fontweight="bold",
            pad=12,
        )
    ax.set_xlabel("Periodo (Mes-Año)")
    sns.despine(ax=ax)
    plt.tight_layout()
    ruta_g1 = os.path.join(SALIDAS_DIR, "grafico_01_evolucion_spread.png")
    plt.savefig(ruta_g1)
    plt.close(fig)
    logger.info(f"Guardado {ruta_g1}")

    # --- Gráfico 2: Boxplot de Morosidad por Año resaltando atípicos ---
    fig, ax = plt.subplots(figsize=(11, 5.5), dpi=150)
    if not panel_df.empty and "morosidad_sbs" in panel_df.columns and panel_df["morosidad_sbs"].notna().any():
        df_box = panel_df.copy()
        df_box["morosidad_num"] = pd.to_numeric(df_box["morosidad_sbs"], errors="coerce")
        df_box["anio"] = df_box["periodo"].astype(str).str.slice(0, 4)
        df_box = df_box.dropna(subset=["morosidad_num", "anio"]).sort_values("anio")

        sns.boxplot(
            data=df_box,
            x="anio",
            y="morosidad_num",
            ax=ax,
            color="#a6bddb",
            width=0.55,
            flierprops=dict(
                marker="o",
                markerfacecolor="#d95f02",
                markeredgecolor="#7f2704",
                markersize=5.5,
                alpha=0.85,
            ),
        )
        ax.set_xlabel("Año")
        ax.set_ylabel("Morosidad SBS (%)")
        plt.xticks(rotation=45)
    ax.set_title(
        "Dispersión Anual de Morosidad Bancaria y Valores Atípicos (2016–2025)",
        fontsize=13,
        fontweight="bold",
        pad=12,
    )
    sns.despine(ax=ax)
    plt.tight_layout()
    ruta_g2 = os.path.join(SALIDAS_DIR, "grafico_02_boxplot_morosidad_anual.png")
    plt.savefig(ruta_g2)
    plt.close(fig)
    logger.info(f"Guardado {ruta_g2}")

    # --- Gráfico 3: Dispersión Morosidad vs. Spread con recta OLS e IC ---
    fig, ax = plt.subplots(figsize=(8.5, 6), dpi=150)
    if not panel_df.empty and {"morosidad_sbs", "spread"}.issubset(panel_df.columns):
        df_sc = panel_df[["morosidad_sbs", "spread"]].copy()
        df_sc["morosidad_sbs"] = pd.to_numeric(df_sc["morosidad_sbs"], errors="coerce")
        df_sc["spread"] = pd.to_numeric(df_sc["spread"], errors="coerce")
        df_sc = df_sc.dropna()

        if len(df_sc) >= 3:
            sns.regplot(
                data=df_sc,
                x="morosidad_sbs",
                y="spread",
                ax=ax,
                ci=95,
                scatter_kws={"alpha": 0.45, "s": 24, "color": "#2b8cbe"},
                line_kws={"color": "#b2182b", "linewidth": 2.0, "label": "Ajuste OLS (IC 95%)"},
            )
            ax.legend(loc="best")
        else:
            ax.text(
                0.5,
                0.5,
                "Observaciones válidas insuficientes para Morosidad vs. Spread\n(sin imputar valores faltantes)",
                ha="center",
                va="center",
                fontsize=11,
                transform=ax.transAxes,
            )
    ax.set_title(
        "Relación entre Morosidad Bancaria y Spread Corporativo (OLS + IC 95%)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Morosidad SBS (%)")
    ax.set_ylabel("Spread (p.p.)")
    sns.despine(ax=ax)
    plt.tight_layout()
    ruta_g3 = os.path.join(SALIDAS_DIR, "grafico_03_dispersion_morosidad_spread.png")
    plt.savefig(ruta_g3)
    plt.close(fig)
    logger.info(f"Guardado {ruta_g3}")

    # --- Gráfico 4: Mapa de calor de correlación de variables del panel ---
    fig, ax = plt.subplots(figsize=(8.5, 6.5), dpi=150)
    cols_hm = [
        c
        for c in ["spread", "tasa_ref", "pendiente_curva", "morosidad_sbs", "tasa_corp", "bono_10y"]
        if c in panel_df.columns
    ]
    if not panel_df.empty and cols_hm:
        sub_hm = panel_df[cols_hm].apply(pd.to_numeric, errors="coerce")
        sub_hm = sub_hm[[c for c in sub_hm.columns if sub_hm[c].notna().sum() >= 2]]
        if sub_hm.shape[1] >= 2:
            sns.heatmap(
                sub_hm.corr(method="pearson"),
                annot=True,
                fmt=".2f",
                cmap="RdBu_r",
                center=0.0,
                vmin=-1.0,
                vmax=1.0,
                square=True,
                linewidths=0.6,
                ax=ax,
            )
    ax.set_title(
        "Mapa de Calor de Correlación — Variables del Panel (2016–2025)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    plt.tight_layout()
    ruta_g4 = os.path.join(SALIDAS_DIR, "grafico_04_heatmap_correlacion_panel.png")
    plt.savefig(ruta_g4)
    plt.close(fig)
    logger.info(f"Guardado {ruta_g4}")


def ejecutar_analisis() -> None:
    """Orquesta la ejecución completa del Script 04."""
    logger.info("Inicio Script 04: Econometría de Panel, Serie de Tiempo y Gráficos")

    if not os.path.exists(RUTA_MACRO):
        raise FileNotFoundError(f"No se encontró el archivo macro en: {RUTA_MACRO}")

    macro_df = pd.read_csv(RUTA_MACRO)
    panel_df = pd.read_csv(RUTA_PANEL) if os.path.exists(RUTA_PANEL) else pd.DataFrame()

    estadisticos_y_correlaciones(panel_df)
    estimar_modelo_panel(panel_df)
    estimar_submodelo_serie_tiempo(macro_df)
    generar_graficos(panel_df, macro_df)

    logger.info("Fin Script 04: Ejecución completada.")


if __name__ == "__main__":
    ejecutar_analisis()
