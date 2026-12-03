"""Analise: estatisticas, rankings, comparacoes e series de evolucao (Pandas + NumPy)."""
import numpy as np
import pandas as pd

LIMITE_CHUVA_FORTE = 30.0  # mm/dia (limite definido para o trabalho)
LIMITE_DIA_CHUVOSO = 1.0   # mm/dia

NOMES_MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

# metrica -> (rotulo, unidade)
METRICAS = {
    "temp_media": ("Temperatura média", "°C"),
    "temp_max_abs": ("Temperatura máxima absoluta", "°C"),
    "temp_min_abs": ("Temperatura mínima absoluta", "°C"),
    "amplitude": ("Amplitude térmica média", "°C"),
    "desvio_temp": ("Desvio padrão da temperatura", "°C"),
    "precip_total": ("Precipitação acumulada", "mm"),
    "dias_chuva": ("Dias de chuva (≥ 1 mm)", "dias"),
    "dias_chuva_forte": ("Dias de chuva forte (≥ 30 mm)", "dias"),
    "vento_max": ("Vento máximo médio", "km/h"),
}


def resumo_estatistico(df: pd.DataFrame, por=("slug", "ano")) -> pd.DataFrame:
    """Calcula todas as metricas agrupando por `por` (padrao: cidade/ano).

    Precipitacao e SOMADA (nao media); temperatura usa media/max/min/desvio.
    """
    por = list(por)
    g = df.groupby(por)
    r = g.agg(
        temp_media=("temp_media", "mean"),
        temp_mediana=("temp_media", "median"),
        desvio_temp=("temp_media", "std"),
        temp_max_abs=("temp_max", "max"),
        temp_min_abs=("temp_min", "min"),
        precip_total=("precip", "sum"),
        vento_max=("vento_max", "mean"),
        n_dias=("data", "count"),
    )
    r["amplitude"] = g.apply(lambda x: (x["temp_max"] - x["temp_min"]).mean(), include_groups=False)
    r["dias_chuva"] = g["precip"].apply(lambda s: int((s >= LIMITE_DIA_CHUVOSO).sum()))
    r["dias_chuva_forte"] = g["precip"].apply(lambda s: int((s >= LIMITE_CHUVA_FORTE).sum()))
    return r.reset_index().round(2)


def agregar_mensal(df: pd.DataFrame) -> pd.DataFrame:
    """Serie mensal: temperatura media e precipitacao acumulada por cidade/ano/mes."""
    m = (df.groupby(["slug", "ano", "mes"])
           .agg(temp_media=("temp_media", "mean"), precip_total=("precip", "sum"))
           .reset_index())
    return m.round(2)


def meses_extremos(df: pd.DataFrame) -> pd.DataFrame:
    """Mes mais quente e mais chuvoso (climatologia: media de todos os anos) por cidade."""
    mensal = agregar_mensal(df)
    clima = (mensal.groupby(["slug", "mes"])
                   .agg(temp_media=("temp_media", "mean"),
                        precip_total=("precip_total", "mean"))
                   .reset_index())
    quente = clima.loc[clima.groupby("slug")["temp_media"].idxmax(), ["slug", "mes"]]
    chuvoso = clima.loc[clima.groupby("slug")["precip_total"].idxmax(), ["slug", "mes"]]
    out = quente.rename(columns={"mes": "mes_mais_quente"}).merge(
        chuvoso.rename(columns={"mes": "mes_mais_chuvoso"}), on="slug")
    return out


def correlacao_temp_chuva(df: pd.DataFrame) -> pd.DataFrame:
    """Correlacao (Pearson) entre temperatura media e precipitacao diaria, por cidade."""
    def corr(x):
        return x["temp_media"].corr(x["precip"])
    return (df.groupby("slug").apply(corr, include_groups=False)
              .rename("corr_temp_chuva").round(3).reset_index())


def ranking(anual: pd.DataFrame, cidades: pd.DataFrame, metrica: str, ano=None,
            ordem="desc", estado=None, capital=None, pop_min=None, pop_max=None,
            limite=20) -> pd.DataFrame:
    """Ranking de cidades por uma metrica, com filtros de estado/capital/populacao.

    ano=None -> usa a media (ou soma anual media) de todo o periodo.
    """
    if metrica not in METRICAS:
        raise ValueError(f"metrica invalida: {metrica}")
    base = anual if ano is None else anual[anual["ano"] == int(ano)]
    base = base.groupby("slug", as_index=False)[metrica].mean().round(2)
    base = base.merge(cidades, on="slug")
    if estado:
        base = base[base["uf"] == estado.upper()]
    if capital in (True, False):
        base = base[base["capital"] == capital]
    if pop_min is not None:
        base = base[base["populacao"] >= pop_min]
    if pop_max is not None:
        base = base[base["populacao"] <= pop_max]
    base = base.sort_values(metrica, ascending=(ordem == "asc")).head(limite).copy()
    base.insert(0, "posicao", np.arange(1, len(base) + 1))
    return base[["posicao", "slug", "cidade", "uf", "capital", "populacao", metrica]].rename(
        columns={metrica: "valor"})


def comparar(anual: pd.DataFrame, mensal: pd.DataFrame, cidades: pd.DataFrame,
             extremos: pd.DataFrame, corr: pd.DataFrame, a: str, b: str, ano=None) -> dict:
    """Todos os dados de duas cidades lado a lado (+ clima mensal medio para graficos)."""
    saida = {}
    for slug in (a, b):
        info = cidades[cidades["slug"] == slug].iloc[0].to_dict()
        base = anual[anual["slug"] == slug]
        base = base if ano is None else base[base["ano"] == int(ano)]
        stats = base[list(METRICAS)].mean().round(2).to_dict()
        ex = extremos[extremos["slug"] == slug].iloc[0]
        stats["mes_mais_quente"] = NOMES_MESES[int(ex["mes_mais_quente"]) - 1]
        stats["mes_mais_chuvoso"] = NOMES_MESES[int(ex["mes_mais_chuvoso"]) - 1]
        stats["corr_temp_chuva"] = float(corr[corr["slug"] == slug]["corr_temp_chuva"].iloc[0])
        m = mensal[mensal["slug"] == slug]
        if ano is not None:
            m = m[m["ano"] == int(ano)]
        clima = m.groupby("mes").agg(temp_media=("temp_media", "mean"),
                                     precip_total=("precip_total", "mean")).round(2)
        saida[slug] = {"info": info, "stats": stats,
                       "temp_mensal": clima["temp_media"].tolist(),
                       "precip_mensal": clima["precip_total"].tolist()}
    return saida


def evolucao(anual: pd.DataFrame, cidades: pd.DataFrame, slugs: list, metrica: str) -> dict:
    """Serie anual de uma metrica para varias cidades."""
    if metrica not in METRICAS:
        raise ValueError(f"metrica invalida: {metrica}")
    anos = sorted(anual["ano"].unique().tolist())
    series = {}
    for s in slugs:
        d = anual[anual["slug"] == s].set_index("ano")[metrica].reindex(anos)
        nome = cidades.loc[cidades["slug"] == s, "cidade"].iloc[0]
        series[s] = {"cidade": nome, "valores": [None if pd.isna(v) else float(v) for v in d]}
    # tendencia linear (NumPy polyfit): variacao por ano
    for s, v in series.items():
        y = np.array([np.nan if x is None else x for x in v["valores"]])
        ok = ~np.isnan(y)
        v["tendencia_por_ano"] = round(float(np.polyfit(np.array(anos)[ok], y[ok], 1)[0]), 3) if ok.sum() > 2 else None
    return {"anos": anos, "series": series}
