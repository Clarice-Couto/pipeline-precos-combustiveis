"""Orquestra as etapas: descobrir → baixar → limpar → validar → agregar → publicar.

Uso:
    python -m combustiveis                      # anos atual e anterior, só arquivos novos
    python -m combustiveis --anos 2025 2026     # escolher anos
    python -m combustiveis --forcar             # reprocessar tudo
    python -m combustiveis --local arquivo.csv  # processar um CSV que já está no computador
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

from . import agregar, config, extrair, publicar, transformar, validar

log = logging.getLogger("combustiveis")
ARQ_QUALIDADE = config.RAIZ / "dados" / "qualidade.json"


def _ler_json(caminho: Path, padrao):
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else padrao


def _salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def processar_arquivo(caminho: Path, fonte: str, qualidade: list[dict]) -> bool:
    df = transformar.ler_csv(caminho)
    limpo, rel = validar.validar(df, fonte)
    registro = rel.para_dict() | {"processado_em": datetime.now().isoformat(timespec="seconds")}
    qualidade[:] = [q for q in qualidade if q["arquivo"] != fonte] + [registro]
    if not rel.aprovado:
        log.error("Reprovado na validação: %s (%s)", fonte, rel.motivo)
        return False
    agregar.gravar(agregar.resumir(limpo, fonte), config.PASTA_AGREGADOS)
    log.info(
        "%s: %d de %d linhas aprovadas (%.2f%% descartadas)", fonte, rel.linhas_validas, rel.linhas_lidas, rel.taxa_descarte * 100
    )
    return True


def publicar_tudo(qualidade: list[dict]) -> None:
    tabelas = agregar.ler(config.PASTA_AGREGADOS)
    semanal, mensal = tabelas[agregar.ARQ_SEMANAL], tabelas[agregar.ARQ_MENSAL_MUNICIPIO]
    if semanal.empty:
        log.warning("Nada para publicar ainda")
        return
    painel = publicar.montar_painel(semanal, mensal, qualidade)
    publicar.salvar_json(painel, config.PASTA_SITE_DADOS / "painel.json")
    publicar.grafico(painel, config.RAIZ / "docs" / "grafico-precos.png")
    log.info("Painel atualizado: %s", config.PASTA_SITE_DADOS / "painel.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ano_atual = datetime.now().year
    parser.add_argument("--anos", nargs="+", type=int, default=[ano_atual - 1, ano_atual])
    parser.add_argument("--forcar", action="store_true", help="reprocessa mesmo o que não mudou")
    parser.add_argument("--local", nargs="+", type=Path, help="CSVs locais (pula o download)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    estado: dict = _ler_json(config.ARQUIVO_ESTADO, {})
    qualidade: list[dict] = _ler_json(ARQ_QUALIDADE, [])
    falhas = 0
    mudou = False

    if args.local:
        for caminho in args.local:
            ok = processar_arquivo(caminho, caminho.stem, qualidade)
            falhas += not ok
            mudou |= ok
    else:
        for ano in args.anos:
            for arq in extrair.descobrir(ano):
                fonte = arq.nome_local.removesuffix(".csv")
                try:
                    caminho, sha = extrair.baixar(arq, config.PASTA_BRUTOS)
                except RuntimeError as erro:
                    log.error("%s", erro)
                    falhas += 1
                    continue
                if not args.forcar and estado.get(fonte, {}).get("sha256") == sha:
                    log.info("%s não mudou, pulando", fonte)
                    continue
                if processar_arquivo(caminho, fonte, qualidade):
                    estado[fonte] = {"sha256": sha, "url": arq.url, "processado_em": datetime.now().isoformat(timespec="seconds")}
                    mudou = True
                else:
                    falhas += 1

    _salvar_json(ARQ_QUALIDADE, qualidade)
    _salvar_json(config.ARQUIVO_ESTADO, dict(sorted(estado.items())))
    if mudou or args.forcar:
        publicar_tudo(qualidade)
    else:
        log.info("Nenhum arquivo novo. Painel mantido como estava.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
