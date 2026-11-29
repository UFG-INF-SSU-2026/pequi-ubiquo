"""Verifica a integridade do acervo local sem rede nem dependências externas."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


DOCS = Path(__file__).resolve().parent
PROJECT = DOCS.parent
REPO = PROJECT.parent
DEARS = DOCS / "dears"
TICKETS = DOCS / "tickets"
INDEX = TICKETS / "README.md"
SOURCE = DEARS / "DEARS-v2.3.md"
ROOT_INSTRUCTIONS = REPO / "AGENTS.md"
PROJECT_INSTRUCTIONS = PROJECT / "AGENTS.md"
PROTOCOL = DOCS / "protocolo-de-execucao.md"
TICKET_STATES = ("Concluído", "Em andamento", "Bloqueado", "A fazer")
LOCAL_DATA_DIRECTORIES = {"dados", "certificados", "modelos", "offline", "wheelhouse", "test-results"}


def slugs(markdown):
    titles = re.findall(r"(?m)^#{1,6} (.+)$", markdown)
    return {
        re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", title.lower()))
        for title in titles
    }


def check_links(documents, errors):
    local_count = 0
    for file, markdown in documents.items():
        for link in re.findall(r"\]\(([^)\s]+)\)", markdown):
            if "notion.com" in link.lower() or "notion-file-block:" in link.lower():
                errors.append(f"{file.name} depende de um link do Notion: {link}")
                continue

            destination = urlsplit(link)
            if destination.scheme:
                continue

            local_count += 1
            target = (file.parent / unquote(destination.path)).resolve() if destination.path else file
            if not target.is_file():
                errors.append(f"{file.name} aponta para um arquivo ausente: {link}")
            elif destination.fragment and target in documents:
                if unquote(destination.fragment) not in slugs(documents[target]):
                    errors.append(f"{file.name} aponta para uma seção ausente: {link}")
    return local_count


def section_rows(markdown, prefix):
    return set(re.findall(rf"(?m)^\| ({prefix}\d{{2}}) \|", markdown))


def check_protocol(documents, errors):
    if "(projeto-final/AGENTS.md)" not in documents[ROOT_INSTRUCTIONS]:
        errors.append("O AGENTS.md da raiz precisa encaminhar ao AGENTS.md do projeto final.")
    if "(docs/protocolo-de-execucao.md)" not in documents[PROJECT_INSTRUCTIONS]:
        errors.append("O AGENTS.md do projeto final precisa apontar para o protocolo de execução.")

    protocol = documents[PROTOCOL]
    for phase in ("início", "construção", "encerramento"):
        section = re.search(rf"(?ms)^## Checklist de {phase}\n(.*?)(?=^## |\Z)", protocol)
        if not section or not re.search(r"(?m)^- \[ \] ", section[1]):
            errors.append(f"O protocolo precisa ter itens no checklist de {phase}.")
        elif phase in {"início", "encerramento"} and "Q0" not in section[1]:
            errors.append(f"O checklist de {phase} precisa indicar a execução de Q0.")


def check_tickets(documents, errors):
    functional = section_rows(documents[DOCS / "requisitos-funcionais.md"], "RF")
    nonfunctional = section_rows(documents[DOCS / "requisitos-nao-funcionais.md"], "RNF")
    requirements = functional | nonfunctional
    requirements_in_dears = section_rows(documents[SOURCE], "RF") | section_rows(
        documents[SOURCE], "RNF"
    )
    if requirements != requirements_in_dears or len(functional) != 21 or len(nonfunctional) != 16:
        errors.append("Os catálogos locais precisam cobrir os 21 RF e 16 RNF do DEARS v2.3.")

    cases = section_rows(documents[DOCS / "testes-e-evidencias.md"], "AC")
    quality_plan = section_rows(documents[DOCS / "testes-automatizados.md"], "TA")
    dependencies = {}
    states = {}
    trace = {requirement: set() for requirement in requirements}
    case_coverage = set()
    expected_quality = set()
    for file, markdown in sorted(documents.items()):
        match = re.fullmatch(r"(TF-\d{2})-.+\.md", file.name)
        if file.parent != TICKETS or not match:
            continue

        ticket = match[1]
        if ticket in dependencies:
            errors.append(f"Há mais de uma ficha com o ID {ticket}.")
        metadata = dict(
            re.findall(r"(?m)^\| ([^|]+) \| ([^|]+) \|$", markdown)
        )
        state = metadata.get("Estado", "")
        states[ticket] = state
        if state not in TICKET_STATES:
            errors.append(f"{ticket} tem estado ausente ou inválido.")
        dependencies[ticket] = set(re.findall(r"TF-\d{2}", metadata.get("Depende de", "")))
        ticket_requirements = set(re.findall(r"\b(?:RF|RNF)\d{2}\b", metadata.get("Rastreabilidade", "")))
        ticket_cases = set(re.findall(r"\bAC\d{2}\b", metadata.get("Cenários de aceite", "")))
        if not ticket_requirements or not ticket_requirements <= requirements:
            errors.append(f"{ticket} tem rastreabilidade de requisitos ausente ou inválida.")
        if not ticket_cases or not ticket_cases <= cases:
            errors.append(f"{ticket} tem cenários de aceite ausentes ou inválidos.")
        case_coverage.update(ticket_cases)
        for requirement in ticket_requirements & requirements:
            trace[requirement].add(ticket)

        quality_id = f"TA{ticket[-2:]}"
        expected_quality.add(quality_id)
        if not re.search(rf"(?m)^## Testes automatizados · {quality_id}$", markdown):
            errors.append(f"{ticket} precisa descrever como executar {quality_id}.")

    if quality_plan != expected_quality:
        errors.append("O catálogo de testes automatizados precisa ter um TA por ticket.")
    if cases != case_coverage:
        errors.append(f"Cenários sem ticket: {sorted(cases - case_coverage)}.")

    matrix = {}
    for requirement, tickets, linked_cases in re.findall(
        r"(?m)^\| (RF\d{2}|RNF\d{2}) \| ([^|]+) \| ([^|]+) \|$", documents[INDEX]
    ):
        matrix[requirement] = set(re.findall(r"TF-\d{2}", tickets))
        references = set(re.findall(r"AC\d{2}", linked_cases))
        if not references or not references <= cases:
            errors.append(f"A matriz referencia cenários inválidos para {requirement}.")
    if trace != matrix or any(not related for related in trace.values()):
        errors.append("A matriz precisa vincular todos os RF/RNF às fichas correspondentes.")

    indexed_states = dict(
        re.findall(r"(?m)^\| \[(TF-\d{2}) · [^\]]+\]\([^)]+\) \| [^|]+ \| ([^|]+) \|", documents[INDEX])
    )
    if indexed_states != states:
        mismatches = sorted(
            ticket for ticket in indexed_states.keys() | states.keys()
            if indexed_states.get(ticket) != states.get(ticket)
        )
        errors.append(f"O estado precisa coincidir na ficha e no índice para {', '.join(mismatches)}.")
    if not {f"TF-{number:02d}" for number in range(1, 16)} <= dependencies.keys():
        errors.append("O planejamento precisa preservar a rastreabilidade de TF-01 a TF-15.")
    unknown_dependencies = set().union(*dependencies.values()) - dependencies.keys()
    if unknown_dependencies:
        errors.append(f"Dependências sem ficha: {sorted(unknown_dependencies)}.")

    remaining = dict(dependencies)
    while remaining:
        ready = {ticket for ticket, parents in remaining.items() if not parents}
        if not ready:
            errors.append(f"Dependências cíclicas ou inválidas nos tickets {sorted(remaining)}.")
            break
        remaining = {ticket: parents - ready for ticket, parents in remaining.items() if ticket not in ready}

    return Counter(states.values()), len(requirements), len(cases), len(quality_plan)


def check_json_references(document, errors, path):
    nodes = [document]
    while nodes:
        node = nodes.pop()
        if isinstance(node, list):
            nodes.extend(node)
        elif isinstance(node, dict):
            if "$ref" in node:
                reference = node["$ref"]
                try:
                    if not reference.startswith("#/"):
                        raise KeyError(reference)
                    target = document
                    for part in unquote(reference[2:]).split("/"):
                        key = part.replace("~1", "/").replace("~0", "~")
                        target = target[int(key)] if isinstance(target, list) else target[key]
                except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                    errors.append(f"{path.name} tem uma referência fora do arquivo ou inválida: {reference}.")
            nodes.extend(node.values())


def check_import(source, errors):
    sections = {int(number) for number in re.findall(r"(?m)^## (\d+)\.", source)}
    if not set(range(1, 17)) <= sections:
        errors.append("A cópia local do DEARS precisa conter as seções 1 a 16.")

    diagrams = set((DEARS / "diagramas").glob("*.html"))
    contracts = set((DEARS / "contratos").glob("*.json"))
    if len(diagrams) != 11 or len(contracts) != 2:
        errors.append("A importação da v2.3 precisa conter 11 diagramas e dois contratos.")
    network_asset = re.compile(
        r"(?:\b(?:src|href)\s*=\s*['\"]|url\(\s*['\"]?)(?:https?:|//)|@import", re.I
    )
    for path in sorted(diagrams | contracts):
        if path.relative_to(DEARS).as_posix() not in source:
            errors.append(f"{path.name} precisa estar ligado ao DEARS local.")

        content = path.read_text(encoding="utf-8-sig")
        if path in diagrams:
            if "<html" not in content.lower() or network_asset.search(content):
                errors.append(f"{path.name} precisa ser um diagrama HTML utilizável offline.")
            continue

        try:
            document = json.loads(content)
            check_json_references(document, errors, path)
        except json.JSONDecodeError as error:
            errors.append(f"JSON inválido em {path.name}: {error.msg}.")

    return len(diagrams), len(contracts)


def main():
    documents = {}
    for folder, directories, files in os.walk(PROJECT):
        directories[:] = [name for name in directories if name not in LOCAL_DATA_DIRECTORIES]
        for name in files:
            if name.endswith(".md"):
                file = Path(folder) / name
                documents[file] = file.read_text(encoding="utf-8")
    if ROOT_INSTRUCTIONS.is_file():
        documents[ROOT_INSTRUCTIONS] = ROOT_INSTRUCTIONS.read_text(encoding="utf-8")
    required = {
        ROOT_INSTRUCTIONS,
        PROJECT_INSTRUCTIONS,
        SOURCE,
        DEARS / "historico-de-decisoes.md",
        DOCS / "ACERVO.md",
        DOCS / "requisitos-funcionais.md",
        DOCS / "requisitos-nao-funcionais.md",
        DOCS / "testes-e-evidencias.md",
        DOCS / "testes-automatizados.md",
        PROTOCOL,
        INDEX,
    }
    missing = required - documents.keys()
    if missing:
        for file in sorted(missing):
            print(f"Documento obrigatório ausente: {file.relative_to(REPO)}", file=sys.stderr)
        return 1

    errors = []
    links = check_links(documents, errors)
    check_protocol(documents, errors)
    ticket_states, requirements, cases, quality_checks = check_tickets(documents, errors)
    diagrams, contracts = check_import(documents[SOURCE], errors)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    print(f"Acervo íntegro: {len(documents)} documentos, {links} links locais, {diagrams} diagramas e {contracts} contratos.")
    print("Protocolo íntegro: instruções da raiz e do projeto ligadas aos três checklists.")
    print(f"Cobertura: {requirements} requisitos, {sum(ticket_states.values())} tickets, {cases} cenários de aceite e {quality_checks} controles automatizados.")
    execution_status = " · ".join(f"{label}: {ticket_states[label]}" for label in TICKET_STATES)
    print(f"Estado dos tickets: {execution_status}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
