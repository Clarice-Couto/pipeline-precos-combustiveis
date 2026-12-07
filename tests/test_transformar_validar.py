from datetime import datetime

import pandas as pd
import pytest

from combustiveis import transformar, validar

HOJE = datetime(2026, 12, 7)


@pytest.mark.parametrize("codificacao", ["cp1252", "utf-8"])
def test_le_csv_da_anp(csv_anp, codificacao):
    df = transformar.ler_csv(csv_anp(codificacao=codificacao))
    assert list(df.columns[:3]) == ["regiao", "uf", "municipio"]
    assert df["valor_venda"].dtype.kind == "f"
    assert df["data_coleta"].dt.month.eq(7).all()
    assert df["cnpj"].str.len().eq(14).all()


def test_falta_coluna_obrigatoria():
    with pytest.raises(ValueError, match="Colunas obrigatórias"):
        transformar.limpar(pd.DataFrame({"Produto": ["GASOLINA"]}))


def test_cnpj():
    assert validar.cnpj_valido("11222333000181")
    assert not validar.cnpj_valido("11222333000182")
    assert not validar.cnpj_valido("00000000000000")


def test_validacao_descarta_preco_absurdo(csv_anp):
    df = transformar.ler_csv(csv_anp(ruins=10))
    limpo, rel = validar.validar(df, "teste", hoje=HOJE)
    regras = {r.regra: r.falhas for r in rel.regras}
    assert regras["preco_fora_da_faixa"] == 10
    assert rel.aprovado
    assert len(limpo) == len(df) - 10


def test_duplicado_e_data_futura(csv_anp):
    df = transformar.ler_csv(csv_anp())
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    df.loc[1, "data_coleta"] = pd.Timestamp("2030-01-01")
    _, rel = validar.validar(df, "teste", hoje=HOJE)
    regras = {r.regra: r.falhas for r in rel.regras}
    assert regras["duplicado"] == 1
    assert regras["data_invalida"] == 1


def test_reprova_quando_descarta_demais(csv_anp):
    df = transformar.ler_csv(csv_anp(ruins=300))
    limpo, rel = validar.validar(df, "teste", hoje=HOJE)
    assert not rel.aprovado
    assert "limite" in rel.motivo


def test_reprova_arquivo_pequeno(csv_anp):
    df = transformar.ler_csv(csv_anp(linhas=50))
    limpo, rel = validar.validar(df, "teste", hoje=HOJE)
    assert not rel.aprovado and limpo.empty
