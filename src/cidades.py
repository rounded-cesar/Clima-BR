"""Utilitarios de cidade.

A lista de cidades vem dos NOMES DOS ARQUIVOS do INMET (UF + estacao). A base de
municipios (data/municipios.csv, gerada por src/gerar_municipios.py) so serve para
enriquecer com populacao (Censo 2022), capital e nome com acento.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

ARQUIVO_MUNICIPIOS = Path(__file__).resolve().parent.parent / "data" / "municipios.csv"


def normalizar(txt: str) -> str:
    """Sem acento, MAIUSCULO, so letras/numeros separados por espaco (para casar nomes)."""
    t = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


def nome_cidade_da_estacao(estacao: str) -> str:
    """'SAO PAULO - MIRANTE' -> 'SAO PAULO' (parte antes do ' - ')."""
    return re.split(r"\s+-\s+|\(", estacao)[0].strip()


@lru_cache(maxsize=1)
def carregar_municipios() -> pd.DataFrame:
    """Base IBGE com chave (uf + nome normalizado). Vazia se o arquivo nao existir."""
    colunas = ["uf", "chave", "cidade_oficial", "capital", "populacao"]
    if not ARQUIVO_MUNICIPIOS.exists():
        print("[aviso] data/municipios.csv nao encontrado: cidades ficam sem populacao/capital. "
              "Rode: python -m src.gerar_municipios")
        return pd.DataFrame(columns=colunas)
    m = pd.read_csv(ARQUIVO_MUNICIPIOS)
    m["chave"] = m["cidade"].map(normalizar)
    m["capital"] = m["capital"].astype(bool)
    return m.rename(columns={"cidade": "cidade_oficial"})[colunas]
