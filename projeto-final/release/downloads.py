"""Download e extração dos binários e pesos publicados para a distribuição."""

from hashlib import file_digest
from shutil import copyfileobj
import tarfile
from urllib.request import Request, urlopen
from zipfile import ZipFile


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def download(url, target, size, digest):
    if target.is_file() and target.stat().st_size == size and sha256(target) == digest:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    offset = partial.stat().st_size if partial.is_file() else 0
    if offset > size:
        partial.unlink()
        offset = 0
    if offset != size:
        print(f"Baixando {target.name} ({size / 1_000_000:.0f} MB)...", flush=True)
        request = Request(url, headers={"Range": f"bytes={offset}-"} if offset else {})
        with urlopen(request, timeout=90) as response:
            resumed = response.status == 206
            if resumed and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                raise RuntimeError(f"O servidor enviou uma faixa inesperada para {target.name}.")
            with partial.open("ab" if resumed else "wb") as stream:
                copyfileobj(response, stream, length=1024 * 1024)
    if partial.stat().st_size < size:
        raise RuntimeError(f"O download de {target.name} ficou incompleto. Execute novamente para retomá-lo.")
    if partial.stat().st_size != size or sha256(partial) != digest:
        partial.unlink()
        raise RuntimeError(f"A verificação de integridade falhou para {target.name}. Execute novamente.")
    partial.replace(target)


def extract(archive, directory):
    if archive.suffix == ".zip":
        # Os arquivos ZIP são publicados com SHA-256 fixado na distribuição.
        with ZipFile(archive) as package:
            for entry in package.namelist():
                if not (directory / entry).resolve().is_relative_to(directory.resolve()):
                    raise ValueError(f"Caminho inválido no ZIP: {entry}")
            package.extractall(directory)
    else:
        with tarfile.open(archive) as package:
            package.extractall(directory, filter="data")
