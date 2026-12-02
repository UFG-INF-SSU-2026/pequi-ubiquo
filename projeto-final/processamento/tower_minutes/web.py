import argparse
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import re
from shutil import copyfileobj
from urllib.parse import urlsplit

import psycopg

from tower_persistence.store import Store

from .retention import pdf_retention
from .storage import Minutes, artifact_path, artifact_root


PDF_ROUTE = re.compile(r"/(ver|baixar)/([A-Za-z0-9_-]{1,128})/([1-9][0-9]{0,9})[.]pdf")


def page(records):
    entries = []
    for record in records:
        snapshot, version = record["snapshot_id"], record["version"]
        path = f"{snapshot}/{version}.pdf"
        if not PDF_ROUTE.fullmatch(f"/ver/{path}"):
            continue
        date = record["created_at"].astimezone().strftime("%d/%m/%Y às %Hh%M")
        title = escape(record["metadata"].get("title") or "Ata da reunião")
        entries.append(f'''<li><div><strong>{title}</strong><small>{date} · Versão {version}</small></div>
            <nav aria-label="Ações para {title}"><a href="/ver/{path}">Visualizar</a>
            <a href="/baixar/{path}" download>Baixar PDF</a></nav></li>''')
    items = "<ul>" + "".join(entries) + "</ul>" if entries else "<p>Nenhuma ata disponível.</p>"
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1"><title>Atas · Tower AI</title>
        <style>
        :root {{ color-scheme: light dark; --ink: #162d2a; --paper: #f5f8f6; --accent: #21594e; --rule: #a3b6ab; }}
        @media(prefers-color-scheme:dark) {{ :root {{ --ink: #e1f0e7; --paper: #132422; --accent: #a0e3ca; --rule: #527265; }} }}
        body {{ margin: 0; background: var(--paper); color: var(--ink); font: 1rem/1.55 system-ui, sans-serif; }}
        main {{ max-width: 54rem; padding: clamp(1.25rem, 6vw, 4rem); margin: auto; }}
        h1 {{ margin: 0 0 1.25rem; font-size: clamp(2rem, 5vw, 3rem); line-height: 1.1; }}
        ul {{ padding: 0; margin: 0; border-top: 1px solid var(--rule); }}
        li {{ list-style: none; display: flex; align-items: center; justify-content: space-between;
              gap: .4rem 1.5rem; flex-wrap: wrap; padding: 1rem 0; border-bottom: 1px solid var(--rule); }}
        small {{ display: block; font-variant-numeric: tabular-nums; }}
        nav {{ display: flex; align-items: center; gap: 1rem; }}
        a {{ color: var(--accent); display: inline-flex; align-items: center; min-height: 44px; font-weight: 600; }}
        a:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 3px; }}
        </style></head><body><main><h1>Atas da reunião</h1>{items}</main></body></html>'''.encode()


class CatalogHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve_page(send_content=True)

    def do_HEAD(self):
        self.serve_page(send_content=False)

    def serve_page(self, *, send_content):
        path = urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        cutoff = datetime.now(timezone.utc) - self.server.retention
        try:
            if path == "/":
                body = page(self.server.repository.available(cutoff=cutoff))
                self.headers_for("text/html; charset=utf-8", len(body))
                if send_content:
                    self.wfile.write(body)
                return
            route = PDF_ROUTE.fullmatch(path)
            if route is None:
                self.send_error(404)
                return
            action, snapshot, value = route.groups()
            version = int(value)
            if version > 2**31 - 1:
                self.send_error(404)
                return
            records = self.server.repository.available(snapshot, version, cutoff=cutoff)
            if not records:
                self.send_error(404)
                return
            filename = f"ata-{snapshot}-v{version}.pdf"
            disposition = "inline" if action == "ver" else "attachment"
            pdf = artifact_path(self.server.repository.directory, records[0]["local_path"])
            with pdf.open("rb") as stream:
                self.headers_for("application/pdf", os.fstat(stream.fileno()).st_size,
                                 f'{disposition}; filename="{filename}"')
                if send_content:
                    copyfileobj(stream, self.wfile, length=256 * 1024)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, ValueError):
            self.send_error(404)
        except psycopg.Error:
            self.send_error(503)

    def headers_for(self, content_type, size, disposition=None):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if disposition:
            self.send_header("Content-Disposition", disposition)
        self.end_headers()


def catalog_server(repository, address):
    server = ThreadingHTTPServer(address, CatalogHandler)
    server.repository = repository
    server.retention = pdf_retention()
    return server


def main():
    parser = argparse.ArgumentParser(description="Catálogo web das atas do Tower AI")
    parser.add_argument("--bind", default=os.environ.get("TOWER_WEB_BIND", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TOWER_WEB_PORT", "8780")))
    args = parser.parse_args()
    repository = Minutes(Store(os.environ["TOWER_DATABASE_URL"]), artifact_root())
    with catalog_server(repository, (args.bind, args.port)) as server:
        print(f"Atas disponíveis em http://{args.bind}:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
