"""Configurações centrais do pipeline."""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_BRUTOS = RAIZ / "dados" / "brutos"  # CSVs baixados (não vão pro git)
PASTA_AGREGADOS = RAIZ / "dados" / "agregados"  # resultados pequenos (vão pro git)
PASTA_SITE_DADOS = RAIZ / "site" / "data"  # JSON lido pelo painel
ARQUIVO_ESTADO = RAIZ / "dados" / "estado.json"  # quais arquivos já foram processados

# Página da ANP que lista os arquivos mensais de cada ano
URL_LISTAGEM = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc/dsan/{ano}"

# Segurança: só baixamos arquivos deste domínio, por HTTPS
DOMINIOS_PERMITIDOS = {"www.gov.br"}
TAMANHO_MAXIMO_BYTES = 80 * 1024 * 1024  # um mês tem ~8 MB; acima disso algo está errado
TIMEOUT_SEGUNDOS = 60
USER_AGENT = "pipeline-precos-combustiveis/1.0 (+projeto de portfolio, dados abertos)"

# Quais famílias de arquivo baixar (o nome dos arquivos muda todo mês, então buscamos por palavra-chave)
FAMILIAS = {
    "gasolina-etanol": ("gasolina", "etanol"),
    "diesel-gnv": ("diesel", "gnv"),
    "glp": ("glp",),
}

# Faixas plausíveis de preço de venda por produto (R$ por unidade). Fora disso é erro de digitação.
FAIXAS_PRECO = {
    "GASOLINA": (3.0, 15.0),
    "GASOLINA ADITIVADA": (3.0, 15.0),
    "ETANOL": (2.0, 12.0),
    "DIESEL": (3.0, 15.0),
    "DIESEL S10": (3.0, 15.0),
    "GNV": (2.0, 12.0),
    "GLP": (60.0, 250.0),
}

UFS = {
    "AC",
    "AL",
    "AM",
    "AP",
    "BA",
    "CE",
    "DF",
    "ES",
    "GO",
    "MA",
    "MG",
    "MS",
    "MT",
    "PA",
    "PB",
    "PE",
    "PI",
    "PR",
    "RJ",
    "RN",
    "RO",
    "RR",
    "RS",
    "SC",
    "SE",
    "SP",
    "TO",
}

# Se a validação descartar mais que isso, o pipeline para e não publica nada
LIMITE_DESCARTE = 0.05
MINIMO_LINHAS_ARQUIVO = 1_000
