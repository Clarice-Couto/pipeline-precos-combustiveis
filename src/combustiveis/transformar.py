"""Etapa 2: ler o CSV da ANP e deixar cada coluna com nome e tipo certos."""

from __future__ import annotations

import io
import re
import unicodedata
from pathlib import Path

import pandas as pd

# nome canônico -> nomes que já apareceram nos arquivos da ANP (sem acento e em minúsculas)
ALIASES = {
    "regiao": ["regiao - sigla", "regiao"],
    "uf": ["estado - sigla", "estado", "uf"],
    "municipio": ["municipio"],
    "revenda": ["revenda"],
    "cnpj": ["cnpj da revenda", "cnpj"],
    "bairro": ["bairro"],
    "cep": ["cep"],
    "produto": ["produto"],
    "data_coleta": ["data da coleta", "data coleta"],
    "valor_venda": ["valor de venda", "valor venda"],
    "valor_compra": ["valor de compra", "valor compra"],
    "unidade": ["unidade de medida", "unidade"],
    "bandeira": ["bandeira"],
}
OBRIGATORIAS = ["uf", "municipio", "cnpj", "produto", "data_coleta", "valor_venda"]


def _chave(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.strip().lower())


def _decodificar(bruto: bytes) -> str:
    for codificacao in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return bruto.decode(codificacao)
        except UnicodeDecodeError:
            continue
    raise ValueError("Codificação desconhecida")


def padronizar_colunas(df: pd.DataFrame) -> pd.DataFrame:
    mapa_inverso = {alias: canonico for canonico, lista in ALIASES.items() for alias in lista}
    renomear = {}
    for coluna in df.columns:
        canonico = mapa_inverso.get(_chave(str(coluna)))
        if canonico and canonico not in renomear.values():
            renomear[coluna] = canonico
    df = df.rename(columns=renomear)
    faltando = [c for c in OBRIGATORIAS if c not in df.columns]
    if faltando:
        raise ValueError(f"Colunas obrigatórias ausentes: {faltando}. Colunas lidas: {list(df.columns)}")
    return df[[c for c in ALIASES if c in df.columns]]


def _numero_br(serie: pd.Series) -> pd.Series:
    texto = serie.astype("string").str.strip().str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(texto, errors="coerce")


def _texto(serie: pd.Series) -> pd.Series:
    return serie.astype("string").str.strip().str.replace(r"\s+", " ", regex=True).str.upper()


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = padronizar_colunas(df).copy()
    for coluna in ("regiao", "uf", "municipio", "revenda", "bairro", "produto", "bandeira", "unidade"):
        if coluna in df.columns:
            df[coluna] = _texto(df[coluna])
    df["cnpj"] = df["cnpj"].astype("string").str.replace(r"\D", "", regex=True).str.zfill(14)
    if "cep" in df.columns:
        df["cep"] = df["cep"].astype("string").str.replace(r"\D", "", regex=True)
    df["data_coleta"] = pd.to_datetime(df["data_coleta"].astype("string").str.strip(), format="%d/%m/%Y", errors="coerce")
    df["valor_venda"] = _numero_br(df["valor_venda"])
    if "valor_compra" in df.columns:
        df["valor_compra"] = _numero_br(df["valor_compra"])
    # a ANP às vezes escreve "DIESEL S-10" ou "DIESEL S10"
    df["produto"] = df["produto"].str.replace("S-10", "S10", regex=False)
    return df


def ler_csv(caminho: Path) -> pd.DataFrame:
    """Lê o CSV como texto puro (nada é executado) e devolve a tabela limpa."""
    texto = _decodificar(caminho.read_bytes())
    bruto = pd.read_csv(io.StringIO(texto), sep=";", dtype=str, keep_default_na=False, na_values=[""])
    return limpar(bruto)
