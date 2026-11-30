from datetime import datetime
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
    state = "Ata parcial autorizada · registro incompleto" if not snapshot["complete"] else "Registro completo"
    story = [
        text("Tower AI", small), text(meta["title"], title),
        text(f"Sala {snapshot['room_id']}   |   Versão {snapshot['version']}", small),
        text(f"Início {before}   |   Encerramento {after}", small),
        text(f"Duração líquida do áudio registrado {_duration(meta['net_audio_ms'])}", small),
        text(f"Coordenação · {meta['coordinator']}", small),
        text("Participantes · " + ", ".join(meta["participants"]), small),
        text(state, small if snapshot["complete"] else warning),
    ]
    if meta["losses"]:
        story.append(text("Lacunas registradas", heading))
        for loss in meta["losses"]:
            detail = ("extensão final desconhecida" if loss["cause"] == "UNKNOWN_TAIL"
                      else f"frames {loss['first_seq']} a {loss['last_seq']} ausentes")
            story.append(text(f"Turno {loss['turn']} · {detail}"))

    for key, label, empty in (
        ("summary", "Resumo executivo", "Nenhum trecho de resumo disponível."),
        ("topics", "Tópicos discutidos", "Nenhum tópico registrado."),
        ("decisions", "Decisões", "Nenhuma decisão documentada."),
        ("action_items", "Plano de ação", "Nenhuma ação documentada."),
    ):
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
