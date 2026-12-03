"""Pipeline completo: carregar -> limpar -> analisar -> salvar em data/processed/."""
import pandas as pd

from src.analise import (agregar_mensal, correlacao_temp_chuva, meses_extremos,
                         resumo_estatistico)
from src.limpeza import PROCESSED, associar_cidades, carregar_dados, resumo_raw, salvar_tratado


def rodar_pipeline(ano_min: int = None, ano_max: int = None) -> dict:
    """Executa tudo e grava diario/anual/mensal/extremos/correlacao em CSV."""
    print("CSVs por pasta de ano:\n", resumo_raw().to_string(index=False))
    diario, cidades = associar_cidades(carregar_dados(ano_min=ano_min, ano_max=ano_max))
    salvar_tratado(diario)
    anual = resumo_estatistico(diario, por=("slug", "ano"))
    mensal = agregar_mensal(diario)
    extremos = meses_extremos(diario)
    corr = correlacao_temp_chuva(diario)
    for nome, df in [("cidades", cidades), ("anual", anual), ("mensal", mensal), ("extremos", extremos), ("correlacao", corr)]:
        df.to_csv(PROCESSED / f"{nome}.csv", index=False)
    return {"diario": diario, "cidades": cidades, "anual": anual, "mensal": mensal, "extremos": extremos, "corr": corr}


def carregar_processados() -> dict:
    """Le os CSVs ja processados (rapido); se nao existirem, orienta a rodar o pipeline."""
    if not (PROCESSED / "anual.csv").exists():
        raise SystemExit("Dados ainda nao processados. Rode primeiro: python -m src.pipeline --de 2015 --ate 2024")
    ler = lambda n: pd.read_csv(PROCESSED / f"{n}.csv")
    diario = pd.read_csv(PROCESSED / "diario.csv", parse_dates=["data"])
    cidades = pd.read_csv(PROCESSED / "cidades.csv")
    return {"diario": diario, "cidades": cidades, "anual": ler("anual"), "mensal": ler("mensal"),
            "extremos": ler("extremos"), "corr": ler("correlacao")}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Processa os CSVs do INMET em data/raw/")
    ap.add_argument("--de", type=int, help="ano inicial (ex.: 2015)")
    ap.add_argument("--ate", type=int, help="ano final (ex.: 2024)")
    args = ap.parse_args()
    d = rodar_pipeline(args.de, args.ate)
    print(f"OK: {len(d['diario'])} linhas diarias, {len(d['cidades'])} cidades")
