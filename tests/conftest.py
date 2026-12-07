import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

CABECALHO = (
    "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;Complemento;"
    "Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;Unidade de Medida;Bandeira"
)


def gerar_cnpj(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for tamanho in (12, 13):
        pesos = list(range(tamanho - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum(n * p for n, p in zip(base, pesos, strict=True))
        base.append(0 if soma % 11 < 2 else 11 - soma % 11)
    d = "".join(map(str, base))
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def gerar_csv(linhas: int = 1500, ruins: int = 0, semente: int = 7) -> str:
    rng = random.Random(semente)
    cidades = [
        ("NE", "PE", "RECIFE"),
        ("NE", "PE", "OLINDA"),
        ("SE", "SP", "SAO PAULO"),
        ("S", "RS", "PORTO ALEGRE"),
        ("N", "AM", "MANAUS"),
    ]
    precos = {"GASOLINA": 6.3, "GASOLINA ADITIVADA": 6.5, "ETANOL": 4.4}
    postos = [(gerar_cnpj(rng), rng.choice(cidades)) for _ in range(linhas // 3 + 1)]
    saida = [CABECALHO]
    n = 0
    for cnpj, (reg, uf, mun) in postos:
        dia = rng.randint(1, 28)
        for produto, base in precos.items():
            if n >= linhas:
                break
            preco = f"{base + rng.uniform(-0.6, 0.6):.2f}".replace(".", ",")
            saida.append(
                f"{reg};{uf};{mun};POSTO {n} LTDA;{cnpj};RUA A;10;;CENTRO;50000-000;{produto};{dia:02d}/07/2026;{preco};;R$ / litro;BRANCA"
            )
            n += 1
    for i in range(ruins):
        saida.append(
            f"NE;PE;RECIFE;POSTO RUIM {i};{gerar_cnpj(rng)};RUA B;1;;CENTRO;50000-000;GASOLINA;03/07/2026;66,90;;R$ / litro;BRANCA"
        )
    return "\n".join(saida) + "\n"


@pytest.fixture
def csv_anp(tmp_path):
    def _criar(nome="2026-07-gasolina-etanol.csv", codificacao="cp1252", **kw):
        caminho = tmp_path / nome
        caminho.write_bytes(gerar_csv(**kw).encode(codificacao))
        return caminho

    return _criar
