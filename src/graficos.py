"""Graficos com Matplotlib/Seaborn. Todas as funcoes retornam bytes PNG (para servir no Flask)."""
import io

import matplotlib
matplotlib.use("Agg")  # sem interface grafica
import matplotlib.pyplot as plt
import seaborn as sns

from src.analise import NOMES_MESES

sns.set_theme(style="whitegrid")


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return buf.getvalue()


def plotar_temperatura(mensal, nomes: dict, slugs: list) -> bytes:
    """Linha: temperatura media mensal (media dos anos), uma linha por cidade."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for s in slugs:
        d = mensal[mensal["slug"] == s].groupby("mes")["temp_media"].mean()
        ax.plot(NOMES_MESES, d.values, marker="o", label=nomes[s])
    ax.set(title="Temperatura média mensal", xlabel="Mês", ylabel="Temperatura (°C)")
    ax.legend()
    return _png(fig)


def plotar_precipitacao(mensal, nomes: dict, slugs: list) -> bytes:
    """Barras: precipitacao acumulada mensal (media dos anos) por cidade."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    dados = mensal[mensal["slug"].isin(slugs)].groupby(["mes", "slug"])["precip_total"].mean().reset_index()
    dados["cidade"] = dados["slug"].map(nomes)
    dados["mes_nome"] = dados["mes"].map(lambda m: NOMES_MESES[m - 1])
    sns.barplot(data=dados, x="mes_nome", y="precip_total", hue="cidade", ax=ax)
    ax.set(title="Precipitação acumulada mensal", xlabel="Mês", ylabel="Precipitação (mm)")
    ax.legend(title="")
    return _png(fig)


def plotar_boxplot(diario, nomes: dict, slugs: list) -> bytes:
    """Boxplot: distribuicao da temperatura diaria por cidade."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    d = diario[diario["slug"].isin(slugs)].copy()
    d["cidade"] = d["slug"].map(nomes)
    sns.boxplot(data=d, x="cidade", y="temp_media", ax=ax)
    ax.set(title="Distribuição da temperatura diária", xlabel="", ylabel="Temperatura (°C)")
    return _png(fig)


def plotar_dispersao(diario, nomes: dict, slugs: list) -> bytes:
    """Dispersao: temperatura x precipitacao (so dias com chuva)."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    d = diario[diario["slug"].isin(slugs) & (diario["precip"] > 0)].copy()
    d["cidade"] = d["slug"].map(nomes)
    sns.scatterplot(data=d, x="temp_media", y="precip", hue="cidade", alpha=0.35, s=14, ax=ax)
    ax.set(title="Temperatura × precipitação (dias com chuva)",
           xlabel="Temperatura média (°C)", ylabel="Precipitação (mm)")
    ax.legend(title="")
    return _png(fig)


def plotar_heatmap(mensal, nomes: dict, slugs: list) -> bytes:
    """Heatmap: temperatura media por mes e cidade."""
    d = mensal[mensal["slug"].isin(slugs)].groupby(["slug", "mes"])["temp_media"].mean().unstack()
    d.index = [nomes[s] for s in d.index]
    d.columns = NOMES_MESES
    fig, ax = plt.subplots(figsize=(8, max(2.5, 0.55 * len(d) + 1.5)))
    sns.heatmap(d, annot=True, fmt=".1f", cmap="RdYlBu_r", cbar_kws={"label": "°C"}, ax=ax)
    ax.set(title="Temperatura média por mês e cidade (°C)", xlabel="", ylabel="")
    return _png(fig)


TIPOS = {
    "temperatura": plotar_temperatura,
    "precipitacao": plotar_precipitacao,
    "boxplot": plotar_boxplot,
    "dispersao": plotar_dispersao,
    "heatmap": plotar_heatmap,
}
