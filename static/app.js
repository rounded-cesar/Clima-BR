// Front-end: consome a API Flask e desenha com Chart.js
const $ = (id) => document.getElementById(id);
const fmt = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v) ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: d }));
const semAcento = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const COR_A = "#0e6a74", COR_B = "#d4532b";

let META = null;
const charts = {};
const S = { aba: "ranking", sel: new Set() };   // S.sel: cidades marcadas no ranking
let pickerA, pickerB, pickerE;

// ---------- utilidades ----------
function toast(msg) {
  const t = $("toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast.id); toast.id = setTimeout(() => (t.hidden = true), 5000);
}

async function api(url) {
  let r;
  try { r = await fetch(url); } catch { toast("Sem conexão com o servidor. Confira se o app.py está rodando."); throw new Error("rede"); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { toast(j.erro || "Não foi possível carregar os dados."); throw new Error(j.erro || r.status); }
  return j;
}

function desenhar(id, config) {
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart($(id), config);
}

function carregando(el, on) { el.classList.toggle("carregando", on); }
const cidade = (slug) => META.cidades.find((c) => c.slug === slug);
const rotuloCidade = (c) => `${c.cidade} (${c.uf})`;

// cores: temperatura vai do frio ao quente; outras métricas têm cor fixa
const GRUPO_COR = { temp_media: "temp", temp_max_abs: "temp", temp_min_abs: "temp", amplitude: "#8a6fb0", desvio_temp: "#8a6fb0",
  precip_total: "#2e86ab", dias_chuva: "#2e86ab", dias_chuva_forte: "#2e86ab", vento_max: "#6d8b94" };
const ESCALA = ["#3f78c1", "#e2b94c", "#d4532b"];
function hex(h) { return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); }
function corEscala(t) {
  t = Math.min(1, Math.max(0, t));
  const seg = t < 0.5 ? 0 : 1, u = t < 0.5 ? t * 2 : (t - 0.5) * 2;
  const a = hex(ESCALA[seg]), b = hex(ESCALA[seg + 1]);
  return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(",")})`;
}

const AJUDA = {
  temp_media: "Média das temperaturas médias de cada dia.",
  temp_max_abs: "Maior temperatura do ano. Com “Todos os anos”, é a média dessas máximas.",
  temp_min_abs: "Menor temperatura do ano. Com “Todos os anos”, é a média dessas mínimas.",
  amplitude: "Diferença média entre a máxima e a mínima de cada dia.",
  desvio_temp: "Quanto a temperatura varia ao longo do ano. Quanto maior, mais variável.",
  precip_total: "Soma da chuva em um ano. Com “Todos os anos”, a média anual.",
  dias_chuva: "Dias por ano com 1 mm de chuva ou mais.",
  dias_chuva_forte: "Dias por ano com 30 mm de chuva ou mais.",
  vento_max: "Média da rajada máxima de cada dia.",
};
const GRUPOS = [["Temperatura", ["temp_media", "temp_max_abs", "temp_min_abs", "amplitude", "desvio_temp"]],
  ["Chuva", ["precip_total", "dias_chuva", "dias_chuva_forte"]], ["Vento", ["vento_max"]]];

function preencherMetricas(sel, valor) {
  sel.innerHTML = GRUPOS.map(([g, ks]) => `<optgroup label="${g}">` +
    ks.map((k) => `<option value="${k}">${META.metricas[k].rotulo}</option>`).join("") + "</optgroup>").join("");
  sel.value = valor;
}

// ---------- seletor de cidade com busca ----------
function criarPicker(el, { multi = false, max = 8, placeholder = "Digite o nome da cidade", onChange }) {
  let sel = [];
  let ativo = -1, opcoes = [];
  const id = "pk" + Math.random().toString(36).slice(2, 7);
  el.classList.add("picker");
  el.innerHTML = `<div class="picker-caixa"><input type="text" role="combobox" aria-expanded="false" aria-controls="${id}-l" autocomplete="off" placeholder="${placeholder}"></div><ul class="lista" id="${id}-l" role="listbox" hidden></ul>`;
  const caixa = el.querySelector(".picker-caixa"), input = el.querySelector("input"), lista = el.querySelector("ul");

  function rotulo(slug) { const c = cidade(slug); return c ? rotuloCidade(c) : slug; }
  function desenharTags() {
    caixa.querySelectorAll(".tag").forEach((t) => t.remove());
    if (multi) sel.forEach((s) => {
      const t = document.createElement("span"); t.className = "tag";
      t.innerHTML = `${rotulo(s)}<button type="button" aria-label="Remover ${rotulo(s)}">×</button>`;
      t.querySelector("button").onclick = (e) => { e.stopPropagation(); sel = sel.filter((x) => x !== s); desenharTags(); onChange && onChange(sel); };
      caixa.insertBefore(t, input);
    });
    else input.value = sel[0] ? rotulo(sel[0]) : "";
    input.placeholder = multi && sel.length >= max ? `Máximo de ${max} cidades` : placeholder;
  }
  function buscar(q) {
    const toks = semAcento(q).split(/\s+/).filter(Boolean);
    let r = META.cidades.filter((c) => !(multi && sel.includes(c.slug)));
    if (toks.length) {
      r = r.filter((c) => { const n = semAcento(c.cidade + " " + c.uf); return toks.every((t) => n.includes(t)); });
      r.sort((a, b) => (semAcento(b.cidade).startsWith(toks[0]) - semAcento(a.cidade).startsWith(toks[0])) || (b.populacao || 0) - (a.populacao || 0));
    } else r = [...r].sort((a, b) => (b.populacao || 0) - (a.populacao || 0));
    return r.slice(0, 40);
  }
  function abrir() {
    const q = input.dataset.digitou ? input.value : "";
    opcoes = buscar(q); ativo = opcoes.length ? 0 : -1;
    lista.innerHTML = opcoes.length ? opcoes.map((c, i) => `<li role="option" id="${id}-${i}" data-i="${i}" aria-selected="${i === ativo}"><span>${c.cidade}, ${c.uf}</span><span class="pop">${c.populacao ? fmt(c.populacao, 0) + " hab." : ""}</span></li>`).join("")
      : `<li class="nada">Nenhuma cidade encontrada. Confira a grafia.</li>`;
    lista.hidden = false; input.setAttribute("aria-expanded", "true");
  }
  function fechar() { lista.hidden = true; input.setAttribute("aria-expanded", "false"); delete input.dataset.digitou; }
  function marcar(i) {
    ativo = i; lista.querySelectorAll("li[role=option]").forEach((li, k) => li.setAttribute("aria-selected", k === i));
    const li = lista.querySelector(`#${id}-${i}`); if (li) { li.scrollIntoView({ block: "nearest" }); input.setAttribute("aria-activedescendant", li.id); }
  }
  function escolher(i) {
    const c = opcoes[i]; if (!c) return;
    if (multi) {
      if (sel.length >= max) { toast(`Máximo de ${max} cidades.`); return; }
      sel.push(c.slug); input.value = "";
    } else sel = [c.slug];
    desenharTags(); fechar(); onChange && onChange(sel);
    if (multi) input.focus();
  }
  input.addEventListener("focus", () => { if (!multi) input.select(); abrir(); });
  input.addEventListener("input", () => { input.dataset.digitou = "1"; abrir(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); if (lista.hidden) abrir(); else marcar(Math.min(opcoes.length - 1, ativo + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); marcar(Math.max(0, ativo - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); if (!lista.hidden) escolher(ativo); }
    else if (e.key === "Escape") { fechar(); desenharTags(); }
    else if (e.key === "Backspace" && multi && !input.value && sel.length) { sel.pop(); desenharTags(); onChange && onChange(sel); }
  });
  input.addEventListener("blur", () => setTimeout(() => { fechar(); desenharTags(); }, 150));
  lista.addEventListener("mousedown", (e) => { const li = e.target.closest("li[data-i]"); if (li) { e.preventDefault(); escolher(+li.dataset.i); } });
  caixa.addEventListener("click", () => input.focus());
  desenharTags();
  return { get: () => [...sel], set: (v) => { sel = [...v]; desenharTags(); } };
}

// ---------- controles segmentados ----------
const getSeg = (id) => $(id).querySelector(".on").dataset.v;
function setSeg(id, v) { $(id).querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === v)); }
function ligarSeg(id, cb) { $(id).addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { setSeg(id, b.dataset.v); cb(); } }); }

// ---------- RANKING ----------
async function carregarRanking() {
  const m = $("r-metrica").value, meta = META.metricas[m];
  $("r-ajuda").textContent = AJUDA[m] || "";
  const [pmin, pmax] = ($("r-pop").value || "-").split("-");
  const p = new URLSearchParams({ metrica: m, ano: $("r-ano").value, ordem: getSeg("r-ordem"), estado: $("r-estado").value,
    capital: getSeg("r-capital"), pop_min: pmin || "", pop_max: pmax || "", limite: $("r-limite").value });
  const wrap = $("r-tabela").parentElement;
  carregando(wrap, true);
  try {
    const dados = await api("/api/ranking?" + p);
    const anoTxt = $("r-ano").value ? `em ${$("r-ano").value}` : "média de todos os anos";
    $("r-titulo").textContent = `${meta.rotulo} (${meta.unidade})`;
    if (!dados.length) {
      $("r-sub").textContent = "";
      $("r-tabela").innerHTML = `<tbody><tr><td style="padding:40px;text-align:center">Nenhuma cidade com esses filtros. Troque o estado ou a faixa de população, ou clique em “Limpar filtros”.</td></tr></tbody>`;
      return;
    }
    $("r-sub").textContent = `${dados.length} ${dados.length === 1 ? "cidade" : "cidades"}, ${anoTxt}.`;
    const vals = dados.map((d) => d.valor), min = Math.min(...vals), max = Math.max(...vals);
    const cor = GRUPO_COR[m];
    $("r-tabela").innerHTML = `<thead><tr><th class="pos">#</th><th>Cidade</th><th class="num">População</th><th>${meta.rotulo}</th></tr></thead><tbody>` +
      dados.map((d) => {
        const t = max === min ? 1 : (d.valor - min) / (max - min);
        const c = cor === "temp" ? corEscala(t) : cor;
        return `<tr data-slug="${d.slug}" class="${S.sel.has(d.slug) ? "sel" : ""}" tabindex="0" aria-selected="${S.sel.has(d.slug)}">
          <td class="pos">${d.posicao}</td>
          <td class="cidade"><b>${d.cidade}</b><small>${d.uf}</small>${d.capital ? '<span class="cap">capital</span>' : ""}</td>
          <td class="num">${d.populacao === null ? "–" : fmt(d.populacao, 0)}</td>
          <td class="barra-cel"><span class="v">${fmt(d.valor, 1)} ${meta.unidade === "dias" ? "" : meta.unidade}</span><span class="barra" style="width:${12 + 150 * t}px;background:${c}"></span></td></tr>`;
      }).join("") + "</tbody>";
  } catch { /* toast já exibido */ } finally { carregando(wrap, false); }
}

function alternarSelecao(slug) {
  if (S.sel.has(slug)) S.sel.delete(slug);
  else if (S.sel.size >= 8) { toast("Selecione no máximo 8 cidades."); return; }
  else S.sel.add(slug);
  document.querySelectorAll("#r-tabela tbody tr[data-slug]").forEach((tr) => {
    const on = S.sel.has(tr.dataset.slug); tr.classList.toggle("sel", on); tr.setAttribute("aria-selected", on);
  });
  atualizarAcoes();
}

function atualizarAcoes() {
  const n = S.sel.size;
  $("acoes").hidden = !(n > 0 && S.aba === "ranking");
  $("acoes-txt").textContent = `${n} ${n === 1 ? "cidade selecionada" : "cidades selecionadas"}`;
  $("acao-comparar").disabled = n !== 2;
  $("acao-comparar").title = n === 2 ? "" : "Selecione exatamente 2 cidades";
}

function limparFiltrosRanking() {
  $("r-metrica").value = "temp_media"; $("r-ano").value = ""; setSeg("r-ordem", "desc"); setSeg("r-capital", "");
  $("r-estado").value = ""; $("r-pop").value = ""; $("r-limite").value = "20";
  carregarRanking(); salvarHash();
}

// ---------- COMPARAR ----------
const LINHAS = [
  ["Temperatura", [["temp_media", 1], ["temp_max_abs", 1], ["temp_min_abs", 1], ["amplitude", 1], ["desvio_temp", 2], ["mes_mais_quente"]]],
  ["Chuva", [["precip_total", 0], ["dias_chuva", 0], ["dias_chuva_forte", 0], ["mes_mais_chuvoso"]]],
  ["Vento e relação", [["vento_max", 1], ["corr_temp_chuva", 2]]],
];
const ROTULO_EXTRA = { mes_mais_quente: "Mês mais quente", mes_mais_chuvoso: "Mês mais chuvoso", corr_temp_chuva: "Correlação entre temperatura e chuva" };

async function carregarComparacao() {
  const [a, b] = [pickerA.get()[0], pickerB.get()[0]];
  const pronto = a && b && a !== b;
  $("c-vazio").hidden = !!pronto; $("c-conteudo").hidden = !pronto;
  if (!a || !b) { $("c-vazio").innerHTML = "<h2>Escolha duas cidades</h2><p>Digite o nome nos campos ao lado. As cidades maiores aparecem primeiro.</p>"; return; }
  if (a === b) { $("c-vazio").innerHTML = "<h2>Escolha duas cidades diferentes</h2><p>A cidade A e a B são a mesma.</p>"; return; }
  const area = $("c-res"); area.style.position = "relative"; carregando(area, true);
  try {
    const d = await api(`/api/comparar?a=${a}&b=${b}&ano=${$("c-ano").value}`);
    const A = d[a], B = d[b];
    const lado = (c, cor) => `<div class="lado" style="border-top:4px solid ${cor}"><h3>${c.info.cidade}</h3><p>${c.info.uf}, ${c.info.capital ? "capital" : "interior"}${c.info.populacao === null ? "" : `, ${fmt(c.info.populacao, 0)} habitantes`}</p></div>`;
    $("c-duelo").innerHTML = lado(A, COR_A) + lado(B, COR_B);
    let h = `<thead><tr><th>Indicador</th><th class="num" style="color:${COR_A}">${A.info.cidade}</th><th class="num" style="color:${COR_B}">${B.info.cidade}</th><th class="num">Diferença (A − B)</th></tr></thead><tbody>`;
    for (const [grupo, itens] of LINHAS) {
      h += `<tr class="grupo"><td colspan="4">${grupo}</td></tr>`;
      for (const [k, casas] of itens) {
        const va = A.stats[k], vb = B.stats[k], num = typeof va === "number" && typeof vb === "number";
        const nome = META.metricas[k] ? META.metricas[k].rotulo : ROTULO_EXTRA[k];
        const un = META.metricas[k] ? META.metricas[k].unidade : "";
        const cel = (v, outro) => {
          if (!num) return `<td class="num">${v}</td>`;
          const mx = Math.max(Math.abs(v), Math.abs(outro)) || 1;
          return `<td class="num ${v > outro ? "maior" : ""}">${fmt(v, casas)} ${un}<span class="mini" style="width:${Math.max(4, 100 * Math.abs(v) / mx)}%;margin-left:auto"></span></td>`;
        };
        h += `<tr><td>${nome}</td>${cel(va, vb)}${num ? cel(vb, va) : `<td class="num">${vb}</td>`}<td class="num dif">${num ? (va - vb > 0 ? "+" : "") + fmt(va - vb, casas) + " " + un : "–"}</td></tr>`;
      }
    }
    $("c-tabela").innerHTML = h + "</tbody>";
    const ds = (chave, extra = {}) => [A, B].map((c, i) => ({ label: c.info.cidade, data: c[chave], borderColor: i ? COR_B : COR_A, backgroundColor: i ? COR_B : COR_A, ...extra }));
    const base = (titulo, unidade) => ({ maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      plugins: { title: { display: true, text: titulo, align: "start" } }, scales: { y: { title: { display: true, text: unidade } } } });
    desenhar("c-temp", { type: "line", data: { labels: META.meses, datasets: ds("temp_mensal", { tension: 0.3, pointRadius: 3 }) }, options: base("Temperatura média por mês", "°C") });
    desenhar("c-chuva", { type: "bar", data: { labels: META.meses, datasets: ds("precip_mensal") }, options: base("Chuva acumulada por mês", "mm") });
    if ($("c-mais").open) carregarImagens();
  } catch { $("c-conteudo").hidden = true; } finally { carregando(area, false); }
}

function carregarImagens() {
  const [a, b] = [pickerA.get()[0], pickerB.get()[0]];
  if (!a || !b || a === b) return;
  const q = `cidades=${a},${b}`;
  $("c-imgs").innerHTML = ["boxplot", "dispersao", "heatmap"].map((t) => `<img loading="lazy" src="/grafico/${t}.png?${q}" alt="Gráfico ${t} das duas cidades">`).join("");
}

// ---------- EVOLUÇÃO ----------
async function carregarEvolucao() {
  const sel = pickerE.get(), m = $("e-metrica").value, meta = META.metricas[m];
  $("e-limpar").hidden = sel.length === 0;
  $("e-ajuda").textContent = AJUDA[m] || "";
  $("e-vazio").hidden = sel.length > 0; $("e-conteudo").hidden = sel.length === 0;
  if (!sel.length) return;
  const area = $("e-res"); area.style.position = "relative"; carregando(area, true);
  try {
    const d = await api(`/api/evolucao?cidades=${sel.join(",")}&metrica=${m}`);
    const series = Object.entries(d.series);
    const faltou = series.some(([, s]) => s.valores.some((v) => v === null));
    $("e-titulo").textContent = `${meta.rotulo} por ano (${meta.unidade})`;
    $("e-sub").textContent = `${d.anos[0]} a ${d.anos[d.anos.length - 1]}.` + (faltou ? " Anos sem dado suficiente ficam em branco." : "");
    const PALETA = ["#0e6a74", "#d4532b", "#3f78c1", "#c99a1d", "#8a6fb0", "#2f9e6b", "#c2477f", "#5c6b73"];
    desenhar("e-grafico", { type: "line",
      data: { labels: d.anos, datasets: series.map(([, s], i) => ({ label: s.cidade, data: s.valores, borderColor: PALETA[i], backgroundColor: PALETA[i], tension: 0.25, pointRadius: 4, spanGaps: true })) },
      options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: { y: { title: { display: true, text: meta.unidade } }, x: { title: { display: true, text: "Ano" } } } } });
    $("e-tabela").innerHTML = `<thead><tr><th>Cidade</th>${d.anos.map((a) => `<th class="num">${a}</th>`).join("")}<th class="num">Tendência por ano</th></tr></thead><tbody>` +
      series.map(([, s], i) => `<tr><td><span class="barra" style="width:10px;height:10px;background:${PALETA[i]};margin-right:8px"></span>${s.cidade}</td>${s.valores.map((v) => `<td class="num">${fmt(v, 1)}</td>`).join("")}<td class="num">${s.tendencia_por_ano === null ? "–" : (s.tendencia_por_ano > 0 ? "+" : "") + fmt(s.tendencia_por_ano, 2) + " " + meta.unidade}</td></tr>`).join("") + "</tbody>";
  } catch { $("e-conteudo").hidden = true; } finally { carregando(area, false); }
}

async function atalho(tipo) {
  let slugs;
  if (tipo === "pop") slugs = [...META.cidades].sort((a, b) => (b.populacao || 0) - (a.populacao || 0)).slice(0, 5).map((c) => c.slug);
  else {
    const m = tipo === "quentes" ? "temp_media" : "precip_total";
    slugs = (await api(`/api/ranking?metrica=${m}&ordem=desc&limite=5`)).map((d) => d.slug);
  }
  pickerE.set(slugs); carregarEvolucao(); salvarHash();
}

// ---------- abas e estado na URL ----------
function mostrarAba(nome) {
  S.aba = nome;
  document.querySelectorAll(".aba").forEach((s) => (s.hidden = s.id !== nome));
  document.querySelectorAll(".aba-btn").forEach((b) => b.setAttribute("aria-selected", b.dataset.aba === nome));
  atualizarAcoes(); salvarHash();
  if (nome === "comparar") carregarComparacao();
  if (nome === "evolucao") carregarEvolucao();
}

function salvarHash() {
  if (!META) return;
  const p = new URLSearchParams({ aba: S.aba, m: $("r-metrica").value, ano: $("r-ano").value, o: getSeg("r-ordem"), cap: getSeg("r-capital"),
    uf: $("r-estado").value, pop: $("r-pop").value, n: $("r-limite").value, a: pickerA.get()[0] || "", b: pickerB.get()[0] || "",
    cano: $("c-ano").value, em: $("e-metrica").value, ec: pickerE.get().join(",") });
  history.replaceState(null, "", "#" + p);
}

function restaurarHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const def = (id, k) => { const v = p.get(k); if (v !== null && [...$(id).options].some((o) => o.value === v)) $(id).value = v; };
  def("r-metrica", "m"); def("r-ano", "ano"); def("r-estado", "uf"); def("r-pop", "pop"); def("r-limite", "n"); def("c-ano", "cano"); def("e-metrica", "em");
  if (p.get("o")) setSeg("r-ordem", p.get("o")); if (p.get("cap") !== null) setSeg("r-capital", p.get("cap"));
  const ok = (s) => s && cidade(s);
  if (ok(p.get("a"))) pickerA.set([p.get("a")]);
  if (ok(p.get("b"))) pickerB.set([p.get("b")]);
  const ec = (p.get("ec") || "").split(",").filter(ok); if (ec.length) pickerE.set(ec);
  return ["ranking", "comparar", "evolucao"].includes(p.get("aba")) ? p.get("aba") : "ranking";
}

// ---------- início ----------
async function init() {
  Chart.defaults.font.family = '"Schibsted Grotesk", system-ui, sans-serif';
  Chart.defaults.color = "#5d7480";
  META = await api("/api/meta");
  const top = [...META.cidades].sort((a, b) => (b.populacao || 0) - (a.populacao || 0));
  $("fonte").textContent = `INMET, estações automáticas, ${META.anos[0]} a ${META.anos[META.anos.length - 1]}. ${META.cidades.length} cidades.`;

  preencherMetricas($("r-metrica"), "temp_media"); preencherMetricas($("e-metrica"), "temp_media");
  const anos = [["", "Todos os anos (média)"], ...[...META.anos].reverse().map((a) => [a, a])];
  const optAnos = anos.map(([v, t]) => `<option value="${v}">${t}</option>`).join("");
  $("r-ano").innerHTML = optAnos; $("c-ano").innerHTML = optAnos;
  $("r-estado").innerHTML = `<option value="">Todos os estados</option>` + META.estados.map((e) => `<option value="${e}">${e}</option>`).join("");

  pickerA = criarPicker($("c-a"), { onChange: () => { carregarComparacao(); salvarHash(); } });
  pickerB = criarPicker($("c-b"), { onChange: () => { carregarComparacao(); salvarHash(); } });
  pickerE = criarPicker($("e-cidades"), { multi: true, max: 8, placeholder: "Digite o nome da cidade", onChange: () => { carregarEvolucao(); salvarHash(); } });

  const aba = restaurarHash();
  if (!pickerA.get().length && top[0]) pickerA.set([top[0].slug]);
  if (!pickerB.get().length && top[1]) pickerB.set([top[1].slug]);
  if (!pickerE.get().length) pickerE.set(top.slice(0, 3).map((c) => c.slug));

  // ranking
  ["r-metrica", "r-ano", "r-estado", "r-pop", "r-limite"].forEach((id) => $(id).addEventListener("change", () => { carregarRanking(); salvarHash(); }));
  ligarSeg("r-ordem", () => { carregarRanking(); salvarHash(); }); ligarSeg("r-capital", () => { carregarRanking(); salvarHash(); });
  $("r-limpar").onclick = limparFiltrosRanking;
  $("r-tabela").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-slug]"); if (tr) alternarSelecao(tr.dataset.slug); });
  $("r-tabela").addEventListener("keydown", (e) => { const tr = e.target.closest("tr[data-slug]"); if (tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); alternarSelecao(tr.dataset.slug); } });
  // ações sobre cidades selecionadas
  $("acao-comparar").onclick = () => { const [a, b] = [...S.sel]; pickerA.set([a]); pickerB.set([b]); mostrarAba("comparar"); };
  $("acao-evolucao").onclick = () => { pickerE.set([...S.sel]); mostrarAba("evolucao"); };
  $("acao-limpar").onclick = () => { S.sel.clear(); document.querySelectorAll("#r-tabela tr.sel").forEach((t) => { t.classList.remove("sel"); t.setAttribute("aria-selected", "false"); }); atualizarAcoes(); };
  // comparar / evolução
  $("c-ano").addEventListener("change", () => { carregarComparacao(); salvarHash(); });
  $("c-troca").onclick = () => { const [a, b] = [pickerA.get(), pickerB.get()]; pickerA.set(b); pickerB.set(a); carregarComparacao(); salvarHash(); };
  $("c-mais").addEventListener("toggle", () => { if ($("c-mais").open) carregarImagens(); });
  $("e-limpar").onclick = () => { pickerE.set([]); carregarEvolucao(); salvarHash(); };
  $("e-metrica").addEventListener("change", () => { carregarEvolucao(); salvarHash(); });
  document.querySelectorAll("[data-atalho]").forEach((b) => b.addEventListener("click", () => atalho(b.dataset.atalho)));
  document.querySelectorAll(".aba-btn").forEach((b) => b.addEventListener("click", () => mostrarAba(b.dataset.aba)));

  // no celular os filtros começam recolhidos (toque no título para abrir)
  document.querySelectorAll(".filtros").forEach((f) => {
    if (window.matchMedia("(max-width: 980px)").matches) f.classList.add("fechado");
    f.querySelector("h2").addEventListener("click", () => f.classList.toggle("fechado"));
  });

  await carregarRanking();
  mostrarAba(aba);
}
init().catch(() => {});
