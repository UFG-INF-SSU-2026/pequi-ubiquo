from datetime import datetime
from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape


def render_pdf(path, snapshot, document):
    import reportlab
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    fonts = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont("TowerMinutes", str(fonts / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("TowerMinutesBold", str(fonts / "VeraBd.ttf")))
    ink = colors.HexColor("#1F2834")
    muted = colors.HexColor("#465360")
    accent = colors.HexColor("#284D62")
    body = ParagraphStyle("Body", fontName="TowerMinutes", fontSize=10, leading=15, textColor=ink,
                          spaceAfter=7, splitLongWords=True)
    title = ParagraphStyle("Title", parent=body, fontName="TowerMinutesBold", fontSize=24, leading=30,
                           spaceAfter=12)
    heading = ParagraphStyle("Heading", parent=body, fontName="TowerMinutesBold", fontSize=12, leading=16,
                             textColor=accent, spaceBefore=13, spaceAfter=6, keepWithNext=True)
    small = ParagraphStyle("Small", parent=body, fontSize=9, leading=13, textColor=muted, spaceAfter=5)
    warning = ParagraphStyle("Warning", parent=body, fontName="TowerMinutesBold", textColor=colors.HexColor("#872E24"),
                             backColor=colors.HexColor("#FBEFEA"), borderPadding=8, spaceBefore=6, spaceAfter=12)

    def text(value, style=body):
        value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value))
        return Paragraph(escape(value.replace("\r\n", "\n").replace("\r", "\n")).replace("\n", "<br/>"), style)

    meta = snapshot["metadata"]
    before, after = (_local_date(meta[key]) for key in ("started_at", "ended_at"))
    state = "Registro completo"
    if not snapshot["complete"]:
        state = "Registro incompleto" if meta.get("multichannel") else "Ata parcial autorizada · registro incompleto"
    story = [
        text("Tower AI", small), text(meta["title"], title),
        text(f"Sala {snapshot['room_id']}   |   Versão {snapshot['version']}", small),
        text(f"Início {before}   |   Encerramento {after}", small),
        text(f"Duração líquida do áudio registrado {_duration(meta['net_audio_ms'])}", small),
    ]
    if meta["participants"]:
        story.append(text(f"Coordenação · {meta['coordinator']}", small))
        story.append(text("Participantes · " + ", ".join(meta["participants"]), small))
    story.append(text(state, small if snapshot["complete"] else warning))
    if document.get("unverified_items"):
        story.append(text("A síntese omitiu conteúdo que não pôde ser confirmado. "
                          "Consulte as evidências da transcrição ao final da ata.", warning))
    if meta["losses"]:
        story.append(text("Lacunas registradas", heading))
        for loss in meta["losses"]:
            detail = ("extensão final desconhecida" if loss["cause"] == "UNKNOWN_TAIL"
                      else f"frames {loss['first_seq']} a {loss['last_seq']} ausentes")
            story.append(text(f"Turno {loss['turn']} · {detail}"))

    notices = {item["code"]: item for item in meta.get("acoustic_warnings", [])}
    if fallback := notices.get("MONO_FALLBACK"):
        reasons = {
            "SINGLE_MICROPHONE": "A sala recebeu áudio de um único microfone.",
            "NO_SIMULTANEOUS_AUDIO": "Houve trechos sem dois microfones captando ao mesmo tempo.",
            "GSS_COVERAGE": "A separação de falantes ficou incompleta em trechos com dois ou mais microfones.",
        }
        message = "Trechos processados em canal único."
        for reason in fallback.get("reasons", ()):
            if reason in reasons:
                message += " " + reasons[reason]
        if fallback.get("possible_overlap_loss", True):
            message += " Falas simultâneas podem ter sido perdidas."
        story.append(text(message, warning))
    acoustic_labels = {
        "MISSING_CHUNKS": "Foram detectados blocos ausentes em pelo menos um microfone.",
        "UNKNOWN_TAIL": "Pelo menos um microfone ficou sem confirmação de fim de fluxo.",
        "NO_CHANNEL": "Há intervalos sem áudio de nenhum microfone.",
        "NO_AUDIO": "Nenhum microfone forneceu áudio para este registro.",
        "CLOCK_DISCONTINUITY": "Foram detectadas descontinuidades no relógio de captura.",
        "CHANNEL_LIMIT": "O número de microfones excedeu o limite de processamento.",
    }
    for code, message in acoustic_labels.items():
        if code in notices:
            story.append(text(message, warning))
    sections = [
        ("summary", "Resumo executivo", "Nenhum trecho de resumo disponível."),
        ("decisions", "Decisões", "Nenhuma decisão documentada."),
        ("action_items", "Plano de ação", "Nenhuma ação documentada."),
    ]
    if meta.get("multichannel"):
        sections[1:1] = [("topics", "Assuntos discutidos", None), ("proposals", "Propostas", None)]
        sections.extend([("pending", "Pendências", None), ("conclusions", "Conclusões", None)])
    for key, label, empty in sections:
        if not document.get(key) and empty is None:
            continue
        story.append(text(label, heading))
        for item in document[key]:
            line = f"{item['quote']} [{item['evidence']}]"
            if key == "action_items":
                line += f"\nResponsável · {item['owner'] or 'Não informado'}   |   Prazo · {item['due'] or 'Não informado'}"
            story.append(text(line))
        if not document[key]:
            story.append(text(empty, small))
    story.extend([Spacer(1, 5), text("Evidências da transcrição", heading)])
    if not snapshot["segments"]:
        story.append(text("Nenhum segmento final registrado.", small))
    for item in snapshot["segments"]:
        if meta.get("multichannel"):
            details = [item["evidence"], _duration(item["start_ms"]), item["speaker"]]
            if item["overlapping"]:
                details.append("fala sobreposta")
            if item["low_confidence"]:
                details.append("baixa confiança")
            story.append(text(" · ".join(details), small))
        else:
            story.append(text(f"{item['evidence']} · Turno {item['turn']} · {_duration(item['start_ms'])} · {item['speaker']}", small))
        story.append(text(item["text"]))

    pdf = SimpleDocTemplate(
        str(path), pagesize=A4, leftMargin=47, rightMargin=47, topMargin=42, bottomMargin=56,
        title=meta["title"], author="Tower AI",
    )

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#D9E2E7"))
        canvas.line(doc.leftMargin, 43, A4[0] - doc.rightMargin, 43)
        canvas.setFont("TowerMinutes", 8)
        canvas.setFillColor(muted)
        canvas.drawString(doc.leftMargin, 29, f"Tower AI · versão {snapshot['version']}")
        canvas.drawRightString(A4[0] - doc.rightMargin, 29, f"Página {doc.page}")

    pdf.build(story, onFirstPage=footer, onLaterPages=footer)


def _local_date(value):
    return datetime.fromisoformat(value).astimezone().strftime("%d/%m/%Y %H:%M:%S %z")


def _duration(milliseconds):
    minutes, seconds = divmod(milliseconds // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def append_revision(path, source, previous, version, note):
    from pypdf import PdfWriter
    from pypdf.errors import PdfReadError
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    styles = getSampleStyleSheet()
    appendix = BytesIO()
    clean_note = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", note)
    lines = [
        Paragraph(f"Correção da ata · versão {version}", styles["Title"]),
        Paragraph("Coordenação · " + escape(previous["metadata"]["coordinator"]), styles["Normal"]),
        Paragraph(f"Versão anterior · {previous['version']}", styles["Normal"]),
        Paragraph("SHA-256 da versão anterior · " + previous["sha256"], styles["Normal"]),
        *(Paragraph(escape(line), styles["BodyText"]) for line in clean_note.splitlines() if line.strip()),
    ]
    SimpleDocTemplate(appendix, pagesize=A4).build(lines)
    appendix.seek(0)
    try:
        with PdfWriter() as writer:
            writer.append(source)
            writer.append(appendix)
            writer.add_metadata({"/Title": previous["metadata"]["title"] + f" · versão {version}"})
            writer.write(path)
    except PdfReadError as error:
        raise ValueError("Não foi possível ler o PDF de origem") from error
