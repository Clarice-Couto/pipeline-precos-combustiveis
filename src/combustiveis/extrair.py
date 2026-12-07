"""Etapa 1: descobrir e baixar os CSVs mensais da ANP.

A ANP muda o nome dos arquivos quase todo mês (tem até erro de digitação, tipo
"02-cados-abertos"), então o pipeline não chuta URL: ele lê a página de listagem
do ano e encontra os links pelo número do mês e pela família do arquivo.
"""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from . import config

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ArquivoRemoto:
    ano: int
    mes: int
    familia: str
    url: str

    @property
    def nome_local(self) -> str:
        return f"{self.ano}-{self.mes:02d}-{self.familia}.csv"


class _ColetorDeLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def _simplificar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


def url_segura(url: str) -> bool:
    """Só aceitamos HTTPS e domínios da lista permitida."""
    partes = urlparse(url)
    return partes.scheme == "https" and partes.hostname in config.DOMINIOS_PERMITIDOS


def identificar(url: str, ano: int) -> ArquivoRemoto | None:
    """Descobre mês e família a partir do link. Devolve None se não for um CSV de preços."""
    caminho = urlparse(url).path.rstrip("/")
    if caminho.endswith("/view"):
        caminho = caminho[: -len("/view")]
    nome = _simplificar(caminho.rsplit("/", 1)[-1])
    if f"/dsan/{ano}/" not in caminho:
        return None
    m = re.match(r"^(\d{2})-", nome)
    if not m:
        return None
    mes = int(m.group(1))
    if not 1 <= mes <= 12:
        return None
    for familia, palavras in config.FAMILIAS.items():
        if all(p in nome for p in palavras):
            return ArquivoRemoto(ano, mes, familia, urljoin("https://www.gov.br", caminho))
    return None


def listar_arquivos(html: str, ano: int, base: str) -> list[ArquivoRemoto]:
    coletor = _ColetorDeLinks()
    coletor.feed(html)
    achados: dict[tuple[int, str], ArquivoRemoto] = {}
    for href in coletor.links:
        url = urljoin(base, href)
        if not url_segura(url):
            continue
        arq = identificar(url, ano)
        if arq:
            achados.setdefault((arq.mes, arq.familia), arq)
    return sorted(achados.values(), key=lambda a: (a.mes, a.familia))


def _sessao() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = config.USER_AGENT
    return s


def descobrir(ano: int, sessao: requests.Session | None = None) -> list[ArquivoRemoto]:
    sessao = sessao or _sessao()
    url = config.URL_LISTAGEM.format(ano=ano)
    resp = sessao.get(url, timeout=config.TIMEOUT_SEGUNDOS)
    if resp.status_code == 404:
        log.info("Ano %s ainda não tem página na ANP", ano)
        return []
    resp.raise_for_status()
    arquivos = listar_arquivos(resp.text, ano, url + "/")
    log.info("Ano %s: %d arquivos encontrados", ano, len(arquivos))
    return arquivos


def _parece_csv_da_anp(inicio: bytes) -> bool:
    cabecalho = inicio.split(b"\n", 1)[0].lower()
    return b"produto" in cabecalho and b";" in cabecalho


def baixar(arq: ArquivoRemoto, destino: Path, sessao: requests.Session | None = None) -> tuple[Path, str]:
    """Baixa o arquivo com limite de tamanho e confere se é mesmo um CSV da ANP.

    Devolve o caminho salvo e o SHA-256 do conteúdo (para saber se mudou).
    """
    sessao = sessao or _sessao()
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / arq.nome_local
    tentativas = [arq.url, arq.url + "/@@download/file"]
    ultimo_erro: Exception | None = None
    for url in tentativas:
        if not url_segura(url):
            raise ValueError(f"URL fora da lista permitida: {url}")
        try:
            with sessao.get(url, timeout=config.TIMEOUT_SEGUNDOS, stream=True, allow_redirects=True) as resp:
                if not url_segura(resp.url):
                    raise ValueError(f"Redirecionou para fora da lista permitida: {resp.url}")
                resp.raise_for_status()
                hasher = hashlib.sha256()
                total = 0
                temporario = caminho.with_suffix(".parcial")
                with temporario.open("wb") as f:
                    for bloco in resp.iter_content(chunk_size=1 << 16):
                        total += len(bloco)
                        if total > config.TAMANHO_MAXIMO_BYTES:
                            raise ValueError(f"Arquivo maior que o limite: {url}")
                        hasher.update(bloco)
                        f.write(bloco)
            with temporario.open("rb") as f:
                if not _parece_csv_da_anp(f.read(4096)):
                    temporario.unlink(missing_ok=True)
                    raise ValueError(f"Conteúdo não parece CSV da ANP: {url}")
            temporario.replace(caminho)
            log.info("Baixado %s (%.1f MB)", arq.nome_local, total / 1e6)
            return caminho, hasher.hexdigest()
        except (requests.RequestException, ValueError) as erro:
            log.warning("Falhou em %s: %s", url, erro)
            ultimo_erro = erro
    raise RuntimeError(f"Não consegui baixar {arq.nome_local}") from ultimo_erro
