import json

from combustiveis import agregar, config, pipeline


def test_ponta_a_ponta_com_arquivo_local(csv_anp, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PASTA_AGREGADOS", tmp_path / "agregados")
    monkeypatch.setattr(config, "PASTA_SITE_DADOS", tmp_path / "site")
    monkeypatch.setattr(config, "ARQUIVO_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    monkeypatch.setattr(pipeline, "ARQ_QUALIDADE", tmp_path / "qualidade.json")

    arquivo = csv_anp(ruins=5)
    assert pipeline.main(["--local", str(arquivo)]) == 0
    # rodar de novo não duplica linhas
    assert pipeline.main(["--local", str(arquivo)]) == 0

    semanal = agregar.ler(tmp_path / "agregados")[agregar.ARQ_SEMANAL]
    assert not semanal.duplicated(subset=agregar.CHAVE_SEMANAL).any()

    painel = json.loads((tmp_path / "site" / "painel.json").read_text())
    gasolina = next(r for r in painel["resumo"] if r["produto"] == "GASOLINA")
    assert 5.5 < gasolina["preco"] < 7.0
    assert painel["qualidade"][0]["aprovado"] is True
    assert (tmp_path / "docs" / "grafico-precos.png").exists()
