"""Etapa 4: resumir milhões de coletas em tabelas pequenas que vão pro git e pro painel.

Guardamos soma e contagem (não só a média) para poder juntar semanas que caem
em dois arquivos mensais diferentes sem errar a conta.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ARQ_SEMANAL = "semanal_uf.csv"
ARQ_MENSAL_MUNICIPIO = "mensal_municipio.csv"

CHAVE_SEMANAL = ["fonte", "semana", "uf", "produto"]
CHAVE_MENSAL = ["fonte", "mes", "uf", "municipio", "produto"]


def resumir(df: pd.DataFrame, fonte: str) -> dict[str, pd.DataFrame]:
    df = df.assign(
        semana=(df["data_coleta"] - pd.to_timedelta(df["data_coleta"].dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d"),
        mes=df["data_coleta"].dt.strftime("%Y-%m"),
    )
    semanal = (
        df.groupby(["semana", "uf", "produto"])
        .agg(
            soma=("valor_venda", "sum"),
            coletas=("valor_venda", "size"),
            postos=("cnpj", "nunique"),
            minimo=("valor_venda", "min"),
            maximo=("valor_venda", "max"),
        )
        .reset_index()
    )
    mensal = (
        df.groupby(["mes", "uf", "municipio", "produto"])
        .agg(soma=("valor_venda", "sum"), coletas=("valor_venda", "size"), postos=("cnpj", "nunique"))
        .reset_index()
    )
    for tabela in (semanal, mensal):
        tabela.insert(0, "fonte", fonte)
        tabela["soma"] = tabela["soma"].round(4)
    return {ARQ_SEMANAL: semanal, ARQ_MENSAL_MUNICIPIO: mensal}


def gravar(novos: dict[str, pd.DataFrame], pasta: Path) -> None:
    """Substitui as linhas da mesma fonte (reprocessar não duplica nada)."""
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, tabela in novos.items():
        caminho = pasta / nome
        fontes = set(tabela["fonte"])
        if caminho.exists():
            antigo = pd.read_csv(caminho, dtype={"fonte": str, "semana": str, "mes": str})
            antigo = antigo[~antigo["fonte"].isin(fontes)]
            tabela = pd.concat([antigo, tabela], ignore_index=True)
        chave = CHAVE_SEMANAL if nome == ARQ_SEMANAL else CHAVE_MENSAL
        tabela.sort_values(chave).to_csv(caminho, index=False)


def ler(pasta: Path) -> dict[str, pd.DataFrame]:
    saida = {}
    for nome in (ARQ_SEMANAL, ARQ_MENSAL_MUNICIPIO):
        caminho = pasta / nome
        saida[nome] = (
            pd.read_csv(caminho, dtype={"fonte": str, "semana": str, "mes": str}) if caminho.exists() else pd.DataFrame()
        )
    return saida
