"""Etapa 5: gerar o JSON do painel e o gráfico do README a partir dos agregados."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

PRODUTOS_PAINEL = ["GASOLINA", "ETANOL", "DIESEL S10", "GNV", "GLP"]
UNIDADES = {"GLP": "R$/botijão 13 kg", "GNV": "R$/m³"}
MIN_POSTOS_MUNICIPIO = 5


def _media(df: pd.DataFrame, por: list[str]) -> pd.DataFrame:
    g = df.groupby(por).agg(soma=("soma", "sum"), coletas=("coletas", "sum"), postos=("postos", "sum")).reset_index()
    g["preco"] = (g["soma"] / g["coletas"]).round(3)
    return g.drop(columns="soma")


def montar_painel(semanal: pd.DataFrame, mensal: pd.DataFrame, qualidade: list[dict]) -> dict:
    semanal = semanal[semanal["produto"].isin(PRODUTOS_PAINEL)]
    mensal = mensal[mensal["produto"].isin(PRODUTOS_PAINEL)]

    nacional = _media(semanal, ["semana", "produto"]).sort_values("semana")
    semanas = sorted(nacional["semana"].unique())[-52:]
    nacional = nacional[nacional["semana"].isin(semanas)]

    ultimo_mes = mensal["mes"].max()
    uf_mes = _media(mensal[mensal["mes"] == ultimo_mes], ["uf", "produto"])

    resumo = []
    for produto in PRODUTOS_PAINEL:
        serie = nacional[nacional["produto"] == produto]
        if serie.empty:
            continue
        atual = serie.iloc[-1]
        anterior = serie.iloc[-2] if len(serie) > 1 else atual
        por_uf = uf_mes[uf_mes["produto"] == produto].sort_values("preco")
        resumo.append(
            {
                "produto": produto,
                "unidade": UNIDADES.get(produto, "R$/litro"),
                "preco": float(atual["preco"]),
                "variacao_semana": round(float(atual["preco"] / anterior["preco"] - 1), 4),
                "semana": atual["semana"],
                "uf_mais_barata": por_uf.iloc[0]["uf"] if len(por_uf) else None,
                "uf_mais_cara": por_uf.iloc[-1]["uf"] if len(por_uf) else None,
            }
        )

    municipios = _media(mensal[mensal["mes"] == ultimo_mes], ["uf", "municipio", "produto"])
    municipios = municipios[municipios["postos"] >= MIN_POSTOS_MUNICIPIO]

    def ranking(produto: str, crescente: bool) -> list[dict]:
        m = municipios[municipios["produto"] == produto].sort_values("preco", ascending=crescente).head(10)
        return m[["municipio", "uf", "preco", "postos"]].to_dict("records")

    return {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "periodo": {"inicio": semanas[0] if semanas else None, "fim": semanas[-1] if semanas else None, "ultimo_mes": ultimo_mes},
        "totais": {
            "coletas": int(semanal["coletas"].sum()),
            "municipios": int(mensal[["uf", "municipio"]].drop_duplicates().shape[0]),
        },
        "resumo": resumo,
        "serie_nacional": {
            p: nacional[nacional["produto"] == p][["semana", "preco"]].to_dict("records") for p in PRODUTOS_PAINEL
        },
        "por_uf": {
            p: uf_mes[uf_mes["produto"] == p].sort_values("uf")[["uf", "preco", "postos"]].to_dict("records")
            for p in PRODUTOS_PAINEL
        },
        "municipios_gasolina": {"mais_caros": ranking("GASOLINA", False), "mais_baratos": ranking("GASOLINA", True)},
        "qualidade": qualidade[-24:],
    }


def salvar_json(dados: dict, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def grafico(painel: dict, caminho: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cores = {"GASOLINA": "#C2410C", "ETANOL": "#15803D", "DIESEL S10": "#1D4ED8"}
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    for produto, cor in cores.items():
        serie = painel["serie_nacional"].get(produto) or []
        if serie:
            ax.plot(
                pd.to_datetime([s["semana"] for s in serie]),
                [s["preco"] for s in serie],
                label=produto.title(),
                color=cor,
                linewidth=2,
            )
    ax.set_title("Preço médio de venda no Brasil, por semana (R$/litro)", loc="left", fontsize=13, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    fig.text(0.01, 0.01, "Fonte: ANP, Levantamento de Preços de Combustíveis (dados abertos)", fontsize=8, color="#666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(caminho)
    plt.close(fig)
