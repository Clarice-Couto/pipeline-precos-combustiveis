"use strict";

// Painel estático: lê data/painel.json (gerado pelo pipeline) e desenha tudo com SVG.
// Nada de innerHTML com dados: todo texto entra por textContent.

const PRODUTOS = ["GASOLINA", "ETANOL", "DIESEL S10", "GNV", "GLP"];
const NOMES = { GASOLINA: "Gasolina", ETANOL: "Etanol", "DIESEL S10": "Diesel S10", GNV: "GNV", GLP: "Gás de cozinha" };
const UF_DESTAQUE = "PE";
const reais = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const inteiro = new Intl.NumberFormat("pt-BR");
const pct = new Intl.NumberFormat("pt-BR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: "exceptZero" });
const SVG = "http://www.w3.org/2000/svg";

function el(tag, attrs = {}, texto) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (texto !== undefined) e.textContent = texto;
  return e;
}
function svg(tag, attrs = {}, texto) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  if (texto !== undefined) e.textContent = texto;
  return e;
}
const mesBR = (am) => (am ? new Date(am + "-15T12:00:00").toLocaleDateString("pt-BR", { month: "long", year: "numeric" }) : "");
const dataBR = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }).replace(".", "");

let painel;
let produtoAtual = "GASOLINA";
let ordemCidades = "mais_caros";

async function iniciar() {
  try {
    const resp = await fetch("data/painel.json", { cache: "no-cache" });
    if (!resp.ok) throw new Error(String(resp.status));
    painel = await resp.json();
  } catch {
    document.getElementById("meta").textContent = "Os dados ainda não foram gerados. O robô roda toda segunda-feira.";
    return;
  }
  const gerado = new Date(painel.gerado_em).toLocaleString("pt-BR", { dateStyle: "long", timeStyle: "short" });
  document.getElementById("meta").textContent =
    `Atualizado em ${gerado} · ${inteiro.format(painel.totais.coletas)} preços coletados em ${inteiro.format(painel.totais.municipios)} cidades`;
  desenharCartoes();
  desenharAbas();
  desenharProduto();
  desenharCidades();
  desenharQualidade();
  document.querySelectorAll(".alternar button").forEach((b) =>
    b.addEventListener("click", () => {
      ordemCidades = b.dataset.ordem;
      document.querySelectorAll(".alternar button").forEach((x) => x.classList.toggle("ativo", x === b));
      desenharCidades();
    }),
  );
}

function desenharCartoes() {
  const alvo = document.getElementById("cartoes");
  for (const r of painel.resumo) {
    const c = el("article", { class: "cartao" });
    c.append(el("div", { class: "nome" }, NOMES[r.produto] || r.produto));
    c.append(el("div", { class: "preco" }, reais.format(r.preco)));
    c.append(el("div", { class: "unidade" }, r.unidade));
    const v = r.variacao_semana;
    const classe = Math.abs(v) < 0.0005 ? "igual" : v > 0 ? "sobe" : "desce";
    c.append(el("span", { class: `var ${classe}` }, `${pct.format(v)} na semana`));
    if (r.uf_mais_barata) c.append(el("div", { class: "ufs" }, `Mais barato em ${r.uf_mais_barata} · mais caro em ${r.uf_mais_cara}`));
    alvo.append(c);
  }
}

function desenharAbas() {
  const abas = document.getElementById("abas");
  for (const p of PRODUTOS) {
    if (!(painel.serie_nacional[p] || []).length) continue;
    const b = el("button", { type: "button", role: "tab", "aria-selected": String(p === produtoAtual) }, NOMES[p]);
    b.addEventListener("click", () => {
      produtoAtual = p;
      abas.querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
      desenharProduto();
    });
    abas.append(b);
  }
}

function desenharProduto() {
  desenharLinha(painel.serie_nacional[produtoAtual] || []);
  desenharUFs(painel.por_uf[produtoAtual] || []);
  document.getElementById("legenda-uf").textContent = `${NOMES[produtoAtual]}, média de ${mesBR(painel.periodo.ultimo_mes)}`;
}

function desenharLinha(serie) {
  const alvo = document.getElementById("grafico");
  alvo.replaceChildren();
  if (serie.length < 2) {
    alvo.append(el("p", { class: "vazio" }, "Ainda não há semanas suficientes para o gráfico."));
    return;
  }
  const L = 900, A = 300, m = { t: 16, r: 56, b: 28, l: 48 };
  const precos = serie.map((s) => s.preco);
  let min = Math.min(...precos), max = Math.max(...precos);
  const folga = (max - min) * 0.15 || max * 0.02;
  min -= folga; max += folga;
  const x = (i) => m.l + (i / (serie.length - 1)) * (L - m.l - m.r);
  const y = (v) => m.t + (1 - (v - min) / (max - min)) * (A - m.t - m.b);
  const s = svg("svg", { viewBox: `0 0 ${L} ${A}`, preserveAspectRatio: "xMidYMid meet" });
  const defs = svg("defs");
  const grad = svg("linearGradient", { id: "gradiente", x1: 0, x2: 0, y1: 0, y2: 1 });
  grad.append(svg("stop", { offset: "0%", "stop-color": "#c2410c", "stop-opacity": 0.16 }), svg("stop", { offset: "100%", "stop-color": "#c2410c", "stop-opacity": 0 }));
  defs.append(grad);
  s.append(defs);
  for (let k = 0; k <= 4; k++) {
    const v = min + ((max - min) * k) / 4;
    s.append(svg("line", { class: "grade", x1: m.l, x2: L - m.r, y1: y(v), y2: y(v) }));
    s.append(svg("text", { class: "eixo", x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, v.toFixed(2).replace(".", ",")));
  }
  const passo = Math.max(1, Math.round(serie.length / 6));
  serie.forEach((p, i) => {
    if (i % passo === 0 || i === serie.length - 1)
      s.append(svg("text", { class: "eixo", x: x(i), y: A - 6, "text-anchor": "middle" }, dataBR(p.semana)));
  });
  const pontos = serie.map((p, i) => `${x(i).toFixed(1)},${y(p.preco).toFixed(1)}`);
  s.append(svg("path", { class: "area", d: `M${pontos[0]} L${pontos.join(" L")} L${x(serie.length - 1)},${A - m.b} L${m.l},${A - m.b} Z` }));
  s.append(svg("path", { class: "linha", d: `M${pontos.join(" L")}` }));
  const ultimo = serie[serie.length - 1];
  s.append(svg("circle", { class: "ponto", cx: x(serie.length - 1), cy: y(ultimo.preco), r: 4.5 }));
  s.append(svg("text", { class: "rotulo", x: x(serie.length - 1) + 8, y: y(ultimo.preco) + 4 }, ultimo.preco.toFixed(2).replace(".", ",")));
  alvo.append(s);
}

function desenharUFs(lista) {
  const alvo = document.getElementById("barras-uf");
  alvo.replaceChildren();
  if (!lista.length) {
    alvo.append(el("p", { class: "vazio" }, "Sem dados deste produto no último mês."));
    return;
  }
  const ordenada = [...lista].sort((a, b) => b.preco - a.preco);
  const max = ordenada[0].preco, min = ordenada[ordenada.length - 1].preco;
  for (const item of ordenada) {
    const linha = el("div", { class: `barra${item.uf === UF_DESTAQUE ? " destaque" : ""}` });
    const trilho = el("div", { class: "trilho" });
    const cheio = el("div", { class: "cheio" });
    cheio.style.width = `${20 + (80 * (item.preco - min)) / (max - min || 1)}%`;
    trilho.append(cheio);
    linha.append(el("span", { class: "uf" }, item.uf), trilho, el("span", { class: "valor" }, reais.format(item.preco)));
    alvo.append(linha);
  }
}

function desenharCidades() {
  const corpo = document.querySelector("#tabela-mun tbody");
  corpo.replaceChildren();
  const lista = painel.municipios_gasolina[ordemCidades] || [];
  lista.forEach((c, i) => {
    const tr = el("tr");
    const cidade = el("td");
    cidade.append(document.createTextNode(c.municipio.toLowerCase().replace(/(^|\s)\S/g, (l) => l.toUpperCase())), el("span", { class: "uf" }, c.uf));
    tr.append(el("td", {}, String(i + 1)), cidade, el("td", { class: "num" }, inteiro.format(c.postos)), el("td", { class: "num" }, reais.format(c.preco)));
    corpo.append(tr);
  });
}

function desenharQualidade() {
  const corpo = document.querySelector("#tabela-qual tbody");
  corpo.replaceChildren();
  for (const q of [...painel.qualidade].reverse().slice(0, 12)) {
    const tr = el("tr");
    const status = el("td");
    status.append(el("span", { class: `status ${q.aprovado ? "ok" : "erro"}` }, q.aprovado ? "Aprovado" : "Reprovado"));
    tr.append(
      el("td", {}, q.arquivo),
      el("td", { class: "num" }, inteiro.format(q.linhas_lidas)),
      el("td", { class: "num" }, inteiro.format(q.linhas_validas)),
      el("td", { class: "num" }, pct.format(q.taxa_descarte).replace("+", "")),
      status,
    );
    corpo.append(tr);
  }
}

iniciar();
