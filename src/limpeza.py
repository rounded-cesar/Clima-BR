"""Carga e limpeza dos CSVs do INMET (dados historicos anuais por estacao).

Formato dos arquivos (conferido em INMET_N_AM_A101_MANAUS_..._2013.CSV):
  - nome:  INMET_<REGIAO>_<UF>_<CODIGO>_<ESTACAO>_<dd-mm-aaaa>_A_<dd-mm-aaaa>.CSV
  - 8 linhas de metadados (regiao, UF, estacao, codigo, latitude, longitude, altitude, fundacao)
  - separador ';', decimal ',', encoding latin-1, faltante = -9999, dados HORARIOS em UTC
"""
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from concurrent.futures import ProcessPoolExecutor

from src.cidades import carregar_municipios, nome_cidade_da_estacao, normalizar

DATA_DIR = Path(os.environ.get("METEO_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
RAW = DATA_DIR / "raw"
PROCESSED = DATA_DIR / "processed"

# Regex para extrair regiao, UF, codigo, estacao e periodo do nome do arquivo
PADRAO_ARQUIVO = re.compile(
    r"INMET_(?P<regiao>[A-Z]{1,2})_(?P<uf>[A-Z]{2})_(?P<codigo>[A-Z]\d{3})_(?P<estacao>.+?)"
    r"_(?P<ini>\d{2}-\d{2}-\d{4})_A_(?P<fim>\d{2}-\d{2}-\d{4})\.csv$", re.IGNORECASE)

LINHAS_METADADOS = 8
MIN_HORAS_DIA = 18        # dia com menos de 18 leituras validas vira NaN
MIN_DIAS_ANO = 300        # ano com menos de 300 dias validos e descartado (nao comparavel)
DESLOC_HORARIO = pd.Timedelta(hours=-3)  # UTC -> horario de Brasilia

# coluna padronizada -> trecho do nome original (sem acento, maiusculo)
COLUNAS_ALVO = {
    "precip": "PRECIPITACAO TOTAL",
    "temp_bs": "TEMPERATURA DO AR - BULBO SECO",
    "temp_max_h": "TEMPERATURA MAXIMA NA HORA ANT",
    "temp_min_h": "TEMPERATURA MINIMA NA HORA ANT",
    "rajada": "VENTO, RAJADA MAXIMA",
    "umidade": "UMIDADE RELATIVA DO AR",
}


def _normalizar(txt: str) -> str:
    """Remove acentos e poe em maiusculo (nomes de coluna mudam de acento entre anos)."""
    return unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode().upper().strip()


def ler_csv_horario(arq: Path) -> pd.DataFrame:
    """Le um CSV do INMET e devolve o DataFrame horario com colunas padronizadas."""
    def quero(col):  # le so data, hora e as colunas usadas (bem mais rapido)
        n = _normalizar(col)
        return n.startswith(("DATA", "HORA")) or any(n.startswith(t) for t in COLUNAS_ALVO.values())

    df = pd.read_csv(arq, sep=";", decimal=",", skiprows=LINHAS_METADADOS, encoding="latin-1",
                     na_values=["-9999", "-9999.0"], usecols=quero)
    norm = {c: _normalizar(c) for c in df.columns}
    saida = pd.DataFrame()
    # data/hora: aceita 2013-01-01 | 2013/01/01 | 01/01/2013 e 00:00 | 0000 UTC
    data = df.iloc[:, 0].astype(str).str.strip().str.replace("/", "-")
    hora = df.iloc[:, 1].astype(str).str.extract(r"(\d{1,2}):?(\d{2})").fillna("0")
    hora = hora[0].str.zfill(2) + ":" + hora[1]
    fmt = "%Y-%m-%d" if data.str.match(r"^\d{4}").all() else "%d-%m-%Y"
    saida["dt"] = pd.to_datetime(data + " " + hora, format=fmt + " %H:%M", errors="coerce")
    for novo, trecho in COLUNAS_ALVO.items():
        col = next((c for c, n in norm.items() if n.startswith(trecho)), None)
        saida[novo] = pd.to_numeric(df[col], errors="coerce") if col else np.nan
    return saida


def limpar_dados(h: pd.DataFrame) -> pd.DataFrame:
    """Limpeza horaria: -9999 -> NaN, valores impossiveis -> NaN, UTC -> horario de Brasilia."""
    h = h.dropna(subset=["dt"]).copy()
    h.loc[h["precip"] < 0, "precip"] = np.nan
    for c in ("temp_bs", "temp_max_h", "temp_min_h"):
        h.loc[(h[c] < -10) | (h[c] > 55), c] = np.nan      # fora do plausivel para o Brasil
    h["dt"] = h["dt"] + DESLOC_HORARIO
    h["data"] = h["dt"].dt.normalize()
    return h


def agregar_diario(h: pd.DataFrame) -> pd.DataFrame:
    """Horario -> diario: media/max/min de temperatura, SOMA de precipitacao, rajada maxima."""
    g = h.groupby("data")
    d = pd.DataFrame({
        "temp_media": g["temp_bs"].mean(),
        "temp_max": g["temp_max_h"].max().fillna(g["temp_bs"].max()),
        "temp_min": g["temp_min_h"].min().fillna(g["temp_bs"].min()),
        "precip": g["precip"].sum(min_count=1),
        "vento_max": g["rajada"].max() * 3.6,               # m/s -> km/h
        "umidade": g["umidade"].mean(),
    })
    validas = g["temp_bs"].count()
    d.loc[validas < MIN_HORAS_DIA, ["temp_media", "temp_max", "temp_min"]] = np.nan
    d.loc[g["precip"].count() < MIN_HORAS_DIA, "precip"] = np.nan
    return d.reset_index()


def _processar_arquivo(caminho: str) -> pd.DataFrame:
    """Um CSV -> tabela diaria (roda em processo separado). UF/codigo/estacao vem do NOME do arquivo."""
    arq = Path(caminho)
    m = PADRAO_ARQUIVO.search(arq.name)
    diario = agregar_diario(limpar_dados(ler_csv_horario(arq)))
    diario["uf"], diario["codigo"], diario["estacao"] = m["uf"].upper(), m["codigo"].upper(), m["estacao"].strip()
    return diario


def listar_arquivos(pasta: Path = RAW, ano_min: int = None, ano_max: int = None):
    """Lista CSVs que seguem o padrao INMET (Regex), filtrando por ano; devolve (validos, ignorados)."""
    validos, ignorados = [], []
    for arq in sorted(Path(pasta).rglob("*")):
        if arq.suffix.lower() != ".csv":
            continue
        m = PADRAO_ARQUIVO.search(arq.name)
        if not m:
            ignorados.append(arq.name)
            continue
        ano = int(m["ini"][-4:])
        if (ano_min and ano < ano_min) or (ano_max and ano > ano_max):
            continue
        if arq.parent.name.isdigit() and int(arq.parent.name) != ano:
            print(f"[aviso] arquivo em pasta de ano diferente do periodo: {arq.parent.name}/{arq.name}")
        validos.append(str(arq))
    return validos, ignorados


def carregar_dados(pasta: Path = RAW, ano_min: int = None, ano_max: int = None) -> pd.DataFrame:
    """Le TODOS os CSVs do INMET (em paralelo) e devolve a tabela DIARIA por estacao."""
    arquivos, ignorados = listar_arquivos(pasta, ano_min, ano_max)
    if ignorados:
        print(f"[aviso] {len(ignorados)} CSV(s) fora do padrao INMET ignorados, ex.: {ignorados[:2]}")
    if not arquivos:
        raise FileNotFoundError("Nenhum CSV do INMET em data/raw/<ano>/ (nomes INMET_<REG>_<UF>_<COD>_<NOME>_...csv)")
    print(f"Lendo {len(arquivos)} arquivos em paralelo...", flush=True)
    partes = []
    with ProcessPoolExecutor() as ex:
        for n, df in enumerate(ex.map(_processar_arquivo, arquivos, chunksize=8), 1):
            partes.append(df)
            if n % 200 == 0:
                print(f"  ... {n}/{len(arquivos)}", flush=True)
    return pd.concat(partes, ignore_index=True)


def resumo_raw(pasta: Path = RAW) -> pd.DataFrame:
    """Quantos CSVs do INMET existem por pasta de ano (checagem rapida antes de rodar)."""
    linhas = [{"pasta": a.parent.name, "ano": PADRAO_ARQUIVO.search(a.name)["ini"][-4:]}
              for a in Path(pasta).rglob("*") if a.suffix.lower() == ".csv" and PADRAO_ARQUIVO.search(a.name)]
    if not linhas:
        return pd.DataFrame(columns=["pasta", "arquivos"])
    return pd.DataFrame(linhas).groupby("pasta").size().rename("arquivos").reset_index()


def associar_cidades(diario: pd.DataFrame):
    """Define a CIDADE a partir do nome do arquivo (UF + nome da estacao antes do ' - ').

    - slug da cidade = '<uf>-<nome>'; varias estacoes na mesma cidade -> fica a com mais dias validos.
    - populacao/capital/nome oficial vem da base IBGE, casando por UF + nome (sem match: ficam vazios).
    - cidade/ano com menos de MIN_DIAS_ANO dias validos e descartado.
    Retorna (diario com colunas de cidade, tabela de cidades).
    """
    diario = diario.dropna(subset=["temp_media"]).copy()
    diario["base"] = diario["estacao"].map(nome_cidade_da_estacao)
    diario["chave"] = diario["base"].map(normalizar)
    diario["slug"] = diario["uf"].str.lower() + "-" + diario["chave"].str.lower().str.replace(" ", "-")
    validos = diario.groupby(["slug", "codigo"]).size()
    melhor = validos.groupby("slug").idxmax().map(lambda t: t[1])
    diario = diario[diario["codigo"] == diario["slug"].map(melhor)].drop_duplicates(["slug", "data"])
    diario["ano"] = diario["data"].dt.year
    diario["mes"] = diario["data"].dt.month
    dias = diario.groupby(["slug", "ano"])["data"].transform("count")
    diario = diario[dias >= MIN_DIAS_ANO]
    cid = (diario.drop_duplicates("slug")[["slug", "uf", "chave", "base", "codigo", "estacao"]]
                 .merge(carregar_municipios(), on=["uf", "chave"], how="left"))
    cid["cidade"] = cid["cidade_oficial"].fillna(cid["base"].str.title())
    cid["capital"] = cid["capital"].fillna(False).astype(bool)
    sem = cid[cid["populacao"].isna()]
    if len(sem):
        print(f"[aviso] {len(sem)} cidade(s) sem match na base IBGE (sem populacao/capital), ex.: "
              f"{(sem['base'] + '/' + sem['uf']).head(8).tolist()}")
    cid = cid[["slug", "cidade", "uf", "capital", "populacao", "codigo", "estacao"]]
    diario = diario.drop(columns=["base", "chave", "uf"]).merge(
        cid[["slug", "cidade", "uf", "capital", "populacao"]], on="slug")
    return diario.sort_values(["cidade", "data"]).reset_index(drop=True), cid


def salvar_tratado(df: pd.DataFrame) -> Path:
    """Salva o resultado tratado em data/processed/diario.csv."""
    PROCESSED.mkdir(parents=True, exist_ok=True)
    destino = PROCESSED / "diario.csv"
    df.to_csv(destino, index=False)
    return destino
