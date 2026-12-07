from combustiveis import extrair

BASE = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc/dsan/2026/"

HTML = f"""
<a href="{BASE}01-dados-abertos-precos-glp.csv/view">GLP</a>
<a href="{BASE}02-cados-abertos-preco-gasolina-etanol.csv/view">com erro de digitação</a>
<a href="{BASE}06-dados-abertos-precos-2026-06-diesel-gnv.csv/view">nome novo</a>
<a href="{BASE}04-dados-abertos-precos-gasolina-etanol/view">sem extensão</a>
<a href="http://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc/dsan/2026/05-dados-abertos-precos-glp.csv">http, ignorar</a>
<a href="https://site-estranho.com/dsan/2026/07-dados-abertos-precos-glp.csv">outro domínio, ignorar</a>
<a href="{BASE}metadados.pdf">pdf, ignorar</a>
"""


def test_acha_arquivos_mesmo_com_nomes_baguncados():
    achados = extrair.listar_arquivos(HTML, 2026, BASE)
    assert [(a.mes, a.familia) for a in achados] == [
        (1, "glp"),
        (2, "gasolina-etanol"),
        (4, "gasolina-etanol"),
        (6, "diesel-gnv"),
    ]
    assert all(not a.url.endswith("/view") for a in achados)


def test_so_aceita_https_do_gov_br():
    assert extrair.url_segura(BASE + "x.csv")
    assert not extrair.url_segura("http://www.gov.br/x.csv")
    assert not extrair.url_segura("https://www.gov.br.golpe.com/x.csv")


def test_nome_local_padronizado():
    a = extrair.identificar(BASE + "02-cados-abertos-preco-gasolina-etanol.csv/view", 2026)
    assert a.nome_local == "2026-02-gasolina-etanol.csv"
