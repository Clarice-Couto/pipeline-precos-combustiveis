"""Etapa 3: checar a qualidade dos dados antes de publicar qualquer coisa.

Cada regra conta quantas linhas falharam. Regras "críticas" param o pipeline;
regras de "descarte" removem a linha; regras de "aviso" só entram no relatório.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime

import pandas as pd

from . import config


@dataclass
class ResultadoRegra:
    regra: str
    descricao: str
    tipo: str  # "descarte" | "aviso" | "critica"
    falhas: int


@dataclass
class RelatorioQualidade:
    arquivo: str
    linhas_lidas: int
    linhas_validas: int = 0
    regras: list[ResultadoRegra] = field(default_factory=list)
    aprovado: bool = True
    motivo: str = ""

    @property
    def taxa_descarte(self) -> float:
        return 0.0 if not self.linhas_lidas else 1 - self.linhas_validas / self.linhas_lidas

    def para_dict(self) -> dict:
        d = asdict(self)
        d["taxa_descarte"] = round(self.taxa_descarte, 5)
        return d


def cnpj_valido(cnpj: str) -> bool:
    if not cnpj or len(cnpj) != 14 or not cnpj.isdigit() or len(set(cnpj)) == 1:
        return False
    numeros = [int(c) for c in cnpj]
    for tamanho in (12, 13):
        pesos = list(range(tamanho - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum(n * p for n, p in zip(numeros[:tamanho], pesos, strict=True))
        digito = 0 if soma % 11 < 2 else 11 - soma % 11
        if numeros[tamanho] != digito:
            return False
    return True


def validar(df: pd.DataFrame, arquivo: str, hoje: datetime | None = None) -> tuple[pd.DataFrame, RelatorioQualidade]:
    hoje = hoje or datetime.now()
    rel = RelatorioQualidade(arquivo=arquivo, linhas_lidas=len(df))

    if len(df) < config.MINIMO_LINHAS_ARQUIVO:
        rel.regras.append(
            ResultadoRegra("volume_minimo", f"Arquivo com menos de {config.MINIMO_LINHAS_ARQUIVO} linhas", "critica", 1)
        )
        rel.aprovado, rel.motivo = False, "Arquivo pequeno demais: o formato da ANP pode ter mudado"
        return df.iloc[0:0], rel

    manter = pd.Series(True, index=df.index)

    def descartar(nome: str, descricao: str, mascara: pd.Series) -> None:
        nonlocal manter
        mascara = mascara.fillna(True) & manter
        rel.regras.append(ResultadoRegra(nome, descricao, "descarte", int(mascara.sum())))
        manter &= ~mascara

    descartar("preco_nulo", "Preço de venda vazio ou ilegível", df["valor_venda"].isna())
    descartar(
        "data_invalida", "Data da coleta vazia, ilegível ou no futuro", df["data_coleta"].isna() | (df["data_coleta"] > hoje)
    )
    descartar("uf_invalida", "Sigla de estado que não existe", ~df["uf"].isin(config.UFS))
    descartar("produto_desconhecido", "Produto fora da lista conhecida", ~df["produto"].isin(config.FAIXAS_PRECO.keys()))

    minimo = df["produto"].map(lambda p: config.FAIXAS_PRECO.get(p, (0, 0))[0])
    maximo = df["produto"].map(lambda p: config.FAIXAS_PRECO.get(p, (0, float("inf")))[1])
    descartar(
        "preco_fora_da_faixa",
        "Preço implausível para o produto (provável erro de digitação)",
        (df["valor_venda"] < minimo) | (df["valor_venda"] > maximo),
    )

    chave = ["cnpj", "produto", "data_coleta"]
    descartar("duplicado", "Mesmo posto, produto e dia repetidos", df.duplicated(subset=chave, keep="first"))

    cnpj_ruim = ~df["cnpj"].fillna("").map(cnpj_valido)
    rel.regras.append(
        ResultadoRegra(
            "cnpj_invalido", "CNPJ com dígito verificador errado (mantido, só aviso)", "aviso", int((cnpj_ruim & manter).sum())
        )
    )
    if "valor_compra" in df.columns:
        compra_maior = (df["valor_compra"] > df["valor_venda"]) & manter
        rel.regras.append(
            ResultadoRegra(
                "compra_maior_que_venda", "Posto comprou mais caro do que vende (só aviso)", "aviso", int(compra_maior.sum())
            )
        )

    limpo = df[manter].copy()
    rel.linhas_validas = len(limpo)
    if rel.taxa_descarte > config.LIMITE_DESCARTE:
        rel.aprovado = False
        rel.motivo = f"Descarte de {rel.taxa_descarte:.1%} passou do limite de {config.LIMITE_DESCARTE:.0%}"
        rel.regras.append(ResultadoRegra("limite_descarte", rel.motivo, "critica", 1))
    return limpo, rel
