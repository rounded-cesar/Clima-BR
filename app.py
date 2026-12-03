"""Back-end Flask: API JSON + graficos PNG (Matplotlib/Seaborn) + pagina unica."""
from flask import Flask, Response, jsonify, render_template, request

from src import analise, graficos
from src.pipeline import carregar_processados

app = Flask(__name__)
DADOS = carregar_processados()
CIDADES = DADOS["cidades"]  # cidades vindas dos nomes dos arquivos INMET (+ populacao/capital do IBGE)
NOMES = {r.slug: f"{r.cidade} ({r.uf.upper()})" for r in CIDADES.itertuples()}


def _ok(obj):
    """Torna JSON-seguro: NaN/NaT -> None (cidade sem populacao, por exemplo), numpy -> python."""
    if isinstance(obj, dict):
        return {k: _ok(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_ok(v) for v in obj]
    if isinstance(obj, float) and obj != obj:
        return None
    if hasattr(obj, "item"):
        return _ok(obj.item())
    return obj


def _bool(valor):
    """'sim'/'nao' -> True/False; qualquer outra coisa -> None (sem filtro)."""
    return {"sim": True, "nao": False}.get(valor)


def _num(valor):
    return int(valor) if valor not in (None, "") else None


def _erro(msg, codigo=400):
    return jsonify({"erro": msg}), codigo


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/meta")
def meta():
    """Dados para preencher filtros do front (cidades, estados, anos, metricas)."""
    return jsonify(_ok({
        "cidades": CIDADES[["slug", "cidade", "uf", "capital", "populacao"]]
                   .sort_values(["cidade", "uf"]).to_dict("records"),
        "estados": sorted(CIDADES["uf"].unique().tolist()),
        "anos": sorted(DADOS["anual"]["ano"].unique().tolist()),
        "metricas": {k: {"rotulo": v[0], "unidade": v[1]} for k, v in analise.METRICAS.items()},
        "meses": analise.NOMES_MESES,
    }))


@app.route("/api/ranking")
def api_ranking():
    a = request.args
    ano = a.get("ano") or None
    try:
        r = analise.ranking(
            DADOS["anual"], CIDADES, a.get("metrica", "temp_media"), ano=ano,
            ordem=a.get("ordem", "desc"), estado=a.get("estado") or None,
            capital=_bool(a.get("capital")), pop_min=_num(a.get("pop_min")),
            pop_max=_num(a.get("pop_max")), limite=_num(a.get("limite")) or 20)
    except ValueError as e:
        return _erro(str(e))
    return jsonify(_ok(r.to_dict("records")))


@app.route("/api/comparar")
def api_comparar():
    a, b = request.args.get("a"), request.args.get("b")
    if a not in NOMES or b not in NOMES:
        return _erro("Escolha duas cidades válidas.")
    if a == b:
        return _erro("Escolha duas cidades diferentes.")
    r = analise.comparar(DADOS["anual"], DADOS["mensal"], CIDADES, DADOS["extremos"],
                         DADOS["corr"], a, b, ano=request.args.get("ano") or None)
    return jsonify(_ok(r))


@app.route("/api/evolucao")
def api_evolucao():
    slugs = [s for s in request.args.get("cidades", "").split(",") if s in NOMES]
    if not slugs:
        return _erro("Escolha ao menos uma cidade.")
    try:
        r = analise.evolucao(DADOS["anual"], CIDADES, slugs, request.args.get("metrica", "temp_media"))
    except ValueError as e:
        return _erro(str(e))
    return jsonify(_ok(r))


@app.route("/grafico/<tipo>.png")
def grafico(tipo):
    """Graficos Matplotlib/Seaborn: temperatura, precipitacao, boxplot, dispersao, heatmap."""
    if tipo not in graficos.TIPOS:
        return _erro("Tipo de gráfico inexistente.", 404)
    slugs = [s for s in request.args.get("cidades", "").split(",") if s in NOMES]
    if not slugs:
        return _erro("Escolha ao menos uma cidade.")
    base = DADOS["diario"] if tipo in ("boxplot", "dispersao") else DADOS["mensal"]
    return Response(graficos.TIPOS[tipo](base, NOMES, slugs), mimetype="image/png")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
