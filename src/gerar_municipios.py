"""Gera data/municipios.csv (todos os municipios do Brasil) UMA vez.

Fontes:
  - lat/lon, capital, UF: github.com/kelvins/municipios-brasileiros
  - populacao: Censo 2022, IBGE/SIDRA (tabela 4709, variavel 93)
Uso: python -m src.gerar_municipios
"""
from pathlib import Path

import pandas as pd
import requests

DESTINO = Path(__file__).resolve().parent.parent / "data" / "municipios.csv"
BASE = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/"
SIDRA = "https://apisidra.ibge.gov.br/values/t/4709/n6/all/v/93/p/2022"


def gerar() -> pd.DataFrame:
    mun = pd.read_csv(BASE + "municipios.csv")
    est = pd.read_csv(BASE + "estados.csv", encoding="utf-8-sig")[["codigo_uf", "uf"]]
    mun = mun.merge(est, on="codigo_uf")
    pop = pd.DataFrame(requests.get(SIDRA, timeout=120).json()[1:])
    pop = pop[["D1C", "V"]].rename(columns={"D1C": "codigo_ibge", "V": "populacao"})
    pop["codigo_ibge"] = pop["codigo_ibge"].astype(int)
    pop["populacao"] = pd.to_numeric(pop["populacao"], errors="coerce")  # "..." -> NaN
    df = mun.merge(pop, on="codigo_ibge", how="left")
    df = df.rename(columns={"codigo_ibge": "slug", "nome": "cidade", "latitude": "lat", "longitude": "lon"})
    df["capital"] = df["capital"].astype(bool)
    df = df[["slug", "cidade", "uf", "capital", "populacao", "lat", "lon"]]
    DESTINO.parent.mkdir(exist_ok=True)
    df.to_csv(DESTINO, index=False)
    return df


if __name__ == "__main__":
    d = gerar()
    print(f"{len(d)} municipios, {int(d['capital'].sum())} capitais, {d['populacao'].isna().sum()} sem populacao")
