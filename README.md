# Pipeline de preços dos combustíveis (ANP)

[![Testes](https://github.com/clarice-couto/pipeline-precos-combustiveis/actions/workflows/testes.yml/badge.svg)](https://github.com/clarice-couto/pipeline-precos-combustiveis/actions/workflows/testes.yml)
[![Pipeline semanal](https://github.com/clarice-couto/pipeline-precos-combustiveis/actions/workflows/pipeline.yml/badge.svg)](https://github.com/clarice-couto/pipeline-precos-combustiveis/actions/workflows/pipeline.yml)

Um robô que toda segunda-feira **baixa** os preços de combustíveis publicados pela ANP, **limpa**, **valida a qualidade**, **resume** e **publica** um painel online, sem ninguém precisar apertar nenhum botão.

São centenas de milhares de preços por mês, coletados em postos de todo o Brasil: gasolina, etanol, diesel, GNV e gás de cozinha.

## Arquitetura

```mermaid
flowchart LR
    A[Página da ANP<br/>gov.br] -->|descobre links| B[Extrair]
    B -->|CSV mensal| C[Transformar]
    C --> D{Validar}
    D -->|reprovado| X[Para e avisa<br/>nada é publicado]
    D -->|aprovado| E[Agregar]
    E --> F[(dados/agregados<br/>CSV versionado)]
    F --> G[Publicar]
    G --> H[site/data/painel.json]
    H --> I[Painel no Vercel]
    T([GitHub Actions<br/>toda segunda 9h]) -.-> B
```

| Etapa | O que faz | Arquivo |
|---|---|---|
| Extrair | Lê a página de listagem do ano, acha os CSVs do mês e baixa com limite de tamanho | `src/combustiveis/extrair.py` |
| Transformar | Padroniza nomes de coluna, números com vírgula, datas `dd/mm/aaaa`, CNPJ e produtos | `src/combustiveis/transformar.py` |
| Validar | Aplica regras de qualidade e decide se o arquivo pode seguir | `src/combustiveis/validar.py` |
| Agregar | Resume por semana e estado, e por mês e cidade | `src/combustiveis/agregar.py` |
| Publicar | Gera o JSON do painel e o gráfico do README | `src/combustiveis/publicar.py` |

## Regras de qualidade

Nenhum dado chega ao painel sem passar por aqui. Cada execução fica registrada em `dados/qualidade.json` e aparece no próprio painel.

| Regra | Tipo | O que pega |
|---|---|---|
| `volume_minimo` | crítica | Arquivo com menos de 1.000 linhas (sinal de que o formato mudou) |
| `preco_nulo` | descarte | Preço vazio ou ilegível |
| `data_invalida` | descarte | Data vazia, ilegível ou no futuro |
| `uf_invalida` | descarte | Sigla de estado que não existe |
| `produto_desconhecido` | descarte | Produto fora da lista conhecida |
| `preco_fora_da_faixa` | descarte | Gasolina a R$ 66,90 e outros erros de digitação |
| `duplicado` | descarte | Mesmo posto, produto e dia repetidos |
| `cnpj_invalido` | aviso | CNPJ com dígito verificador errado |
| `compra_maior_que_venda` | aviso | Posto que comprou mais caro do que vende |
| `limite_descarte` | crítica | Se mais de 5% das linhas forem descartadas, o arquivo é reprovado |

## Decisões técnicas

- **O nome dos arquivos da ANP muda todo mês**, às vezes com erro de digitação (`02-cados-abertos-preco-gasolina-etanol.csv`). Em vez de montar a URL na mão, o pipeline lê a página de listagem e reconhece cada arquivo pelo número do mês e pelas palavras do nome.
- **Idempotente**: cada arquivo baixado tem um hash SHA-256 guardado em `dados/estado.json`. Se não mudou, é pulado. Se for reprocessado, as linhas antigas daquela fonte são substituídas, nunca duplicadas.
- **Soma e contagem, não só média**: uma semana pode cair em dois arquivos mensais. Guardando soma e quantidade, a média final é sempre exata.
- **Só o resumo vai pro git**: os CSVs brutos (cerca de 8 MB por mês) ficam fora do repositório. Os agregados têm poucos KB.
- **Falha alta e clara**: se um arquivo for reprovado, o workflow fica vermelho no GitHub e o painel continua mostrando a última versão boa.

## Rodar no seu computador

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# baixa os anos atual e anterior e atualiza o painel
PYTHONPATH=src python -m combustiveis

# ou processa um CSV que você já baixou
PYTHONPATH=src python -m combustiveis --local caminho/arquivo.csv

# testes, estilo e vulnerabilidades
pytest -q && ruff check . && pip-audit -r requirements.txt

# ver o painel
python -m http.server -d site 8000
```

## Estrutura

```
src/combustiveis/     código do pipeline
tests/                testes com dados sintéticos no formato da ANP
dados/agregados/      resumos versionados (gerados pelo robô)
dados/qualidade.json  histórico da validação
site/                 painel estático (HTML, CSS e JS, sem framework)
.github/workflows/    testes a cada push e pipeline toda segunda
vercel.json           publicação e cabeçalhos de segurança do painel
```

## Segurança

Sem senhas nem chaves no projeto, download só de `gov.br` por HTTPS, permissões mínimas no GitHub Actions, dependências auditadas e painel com Content Security Policy. Detalhes em [SECURITY.md](SECURITY.md).

## Fonte dos dados

[ANP, Levantamento de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), publicado como dados abertos. Este projeto não tem vínculo com a ANP.

## Stack

Python 3.12, pandas, requests, matplotlib, pytest, ruff, pip-audit, GitHub Actions e Vercel.

---

Feito por Clarice Couto como projeto de portfólio em engenharia de dados.
