"""Builds a professional PDF from a LexWarden report (plain dict)."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

RISK_COLORS = {"RED": "#C0392B", "YELLOW": "#D68910", "GREEN": "#1A8A4A"}
RISK_ORDER = {"RED": 0, "YELLOW": 1, "GREEN": 2}
INK = colors.HexColor("#1B2333")
MUTED = colors.HexColor("#5B6B8A")
RULE = colors.HexColor("#D5DCEA")
FAVOURS = {"counterparty": "Favours the other party", "reviewing_party": "Favours your side", "balanced": "Balanced"}
DISCLAIMER = ("AI-generated first-pass review. It is not legal advice and may contain errors or omissions. "
              "A qualified lawyer must review the contract and this report before anyone relies on them.")
FOOTER_NOTE = "LexWarden - AI-generated first-pass review, not legal advice. Have a qualified lawyer review."


def _t(value) -> str:
    """Make text safe for the PDF: escape markup and swap characters the built-in font can't draw."""
    text = "" if value is None else str(value)
    text = text.encode("cp1252", "replace").decode("cp1252")
    return escape(text).replace("\n", "<br/>")


def _styles():
    base = dict(fontName="Helvetica", textColor=INK, alignment=TA_LEFT)
    return {
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=INK, spaceAfter=2),
        "sub": ParagraphStyle("sub", fontSize=9.5, leading=13, textColor=MUTED, **{k: v for k, v in base.items() if k not in ("textColor",)}),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=INK, spaceBefore=14, spaceAfter=6),
        "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=MUTED, spaceBefore=8, spaceAfter=7, keepWithNext=1),
        "body": ParagraphStyle("body", fontSize=9.5, leading=14, **base),
        "small": ParagraphStyle("small", fontSize=8.5, leading=12.5, **base),
        "quote": ParagraphStyle("quote", fontName="Helvetica", fontSize=8.8, leading=13, textColor=INK, backColor=colors.HexColor("#F3F5FA"),
                                borderPadding=(6, 7, 6, 7), leftIndent=4, rightIndent=4, spaceBefore=4, spaceAfter=8),
        "revision": ParagraphStyle("revision", fontName="Helvetica", fontSize=8.8, leading=13, textColor=colors.HexColor("#145A32"),
                                   backColor=colors.HexColor("#EAF7EF"), borderPadding=(6, 7, 6, 7), leftIndent=4, rightIndent=4,
                                   spaceBefore=4, spaceAfter=8),
        "clause_title": ParagraphStyle("clause_title", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK),
        "chip": ParagraphStyle("chip", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white, alignment=1),
        "bullet": ParagraphStyle("bullet", fontSize=9.5, leading=14, leftIndent=12, bulletIndent=2, **base),
    }


def _footer(canvas, doc):
    canvas.saveState()
    w, _ = A4
    canvas.setStrokeColor(RULE)
    canvas.line(18 * mm, 16 * mm, w - 18 * mm, 16 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 11.5 * mm, FOOTER_NOTE)
    canvas.drawRightString(w - 18 * mm, 11.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _favours_label(c: dict, report: dict):
    """'Favours ApexForge (Provider)' using the real party names (falls back to older reports' wording)."""
    f = c.get("favours")
    if f == "party_a" and report.get("party_a"):
        return f"Favours {report['party_a']}"
    if f == "party_b" and report.get("party_b"):
        return f"Favours {report['party_b']}"
    if f == "balanced":
        return "Balanced"
    return FAVOURS.get(c.get("who_it_favours"))


def _highlight(clause_text: str, flagged: str) -> str:
    """Clause text with the flagged wording highlighted (when it can be found)."""
    safe_clause = _t(clause_text)
    flagged = (flagged or "").strip()
    if flagged:
        safe_flag = _t(flagged)
        if safe_flag in safe_clause:
            return safe_clause.replace(safe_flag, f'<font backColor="#FFE9A8">{safe_flag}</font>', 1)
    return safe_clause


def build_report_pdf(report: dict) -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=22 * mm,
                            title=f"LexWarden review - {report.get('filename', '')}", author="LexWarden")
    width = A4[0] - 36 * mm
    summary_only = report.get("overall_status") == "SUMMARY ONLY"
    clauses = sorted(report.get("clauses_analyzed", []), key=lambda c: RISK_ORDER.get(c.get("risk_level"), 3))
    counts = {k: sum(1 for c in clauses if c.get("risk_level") == k) for k in RISK_COLORS}

    story = [Paragraph("LexWarden", ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=9, textColor=colors.HexColor("#2A7FE0"), spaceAfter=4)),
             Paragraph("Contract Review Report", st["title"])]
    when = report.get("uploaded_at")
    try:
        when = datetime.fromisoformat(str(when).replace("Z", "+00:00")).strftime("%d %B %Y, %H:%M")
    except Exception:
        when = str(when or "")
    reviewed = "summary only" if summary_only else f"{len(clauses)} clauses reviewed"
    story.append(Paragraph(_t(f"{report.get('filename', 'Document')}  |  analysed {when}  |  {reviewed}"), st["sub"]))
    story.append(Spacer(1, 8))

    # Verdict + counts
    risky = "RED" in (report.get("overall_status") or "")
    verdict_color = "#2A7FE0" if summary_only else (RISK_COLORS["RED"] if risky else RISK_COLORS["GREEN"])
    verdict = "SUMMARY ONLY" if summary_only else ("RISKY - RED FLAGS FOUND" if risky else "COMPLIANT - NO RED FLAGS")
    counts_text = (Paragraph("Clause-by-clause review was not run. Choose a full review to see risk ratings.", st["body"])
                   if summary_only else Paragraph(f'<font color="{RISK_COLORS["RED"]}"><b>{counts["RED"]}</b></font> red   '
                        f'<font color="{RISK_COLORS["YELLOW"]}"><b>{counts["YELLOW"]}</b></font> caution   '
                        f'<font color="{RISK_COLORS["GREEN"]}"><b>{counts["GREEN"]}</b></font> compliant', st["body"]))
    cells = [[Paragraph(verdict, st["chip"]), counts_text]]
    t = Table(cells, colWidths=[62 * mm, width - 62 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), colors.HexColor(verdict_color)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7), ("LEFTPADDING", (1, 0), (1, 0), 12)]))
    story += [t, Spacer(1, 4)]

    # Who benefits: counts per party
    if report.get("party_a") and report.get("party_b") and any(c.get("favours") for c in clauses):
        n = lambda k: sum(1 for c in clauses if c.get("favours") == k)
        story.append(Paragraph(
            f'<b>Who the clauses favour:</b>  {_t(report["party_a"])}: <b>{n("party_a")}</b>   |   '
            f'{_t(report["party_b"])}: <b>{n("party_b")}</b>   |   Balanced: <b>{n("balanced")}</b>', st["small"]))

    # Brief summary of the whole contract (when requested)
    if report.get("brief_summary"):
        story.append(Paragraph("Summary of the contract", st["h2"]))
        story.append(Paragraph(_t(report["brief_summary"]), st["body"]))
        for line in report.get("at_a_glance") or []:
            label, sep, rest = str(line).partition(":")
            text = f"<b>{_t(label)}:</b>{_t(rest)}" if sep and len(label) <= 45 else _t(line)
            story.append(Paragraph(text, st["bullet"], bulletText="\u2022"))

    # Overview
    if report.get("summary") or report.get("doc_type_label"):
        story.append(Paragraph("Document overview", st["h2"]))
        head = _t(report.get("doc_type_label") or "Contract")
        if report.get("reviewing_as"):
            head += f'  <font color="#5B6B8A" size="9">- reviewed from the side of {_t(report["reviewing_as"])}</font>'
        story.append(Paragraph(f"<b>{head}</b>", st["body"]))
        if report.get("summary"):
            story += [Spacer(1, 3), Paragraph(_t(report["summary"]), st["body"])]
        if report.get("parties"):
            story += [Paragraph("PARTIES", st["label"]), Paragraph(_t("; ".join(report["parties"])), st["body"])]
        if report.get("governing_law"):
            story += [Paragraph("GOVERNING LAW AND DISPUTES", st["label"]), Paragraph(_t(report["governing_law"]), st["body"])]
        if report.get("key_terms"):
            story.append(Paragraph("KEY TERMS", st["label"]))
            story += [Paragraph(_t(k), st["bullet"], bulletText="\u2022") for k in report["key_terms"]]
        if report.get("missing_protections"):
            story.append(Paragraph("PROTECTIONS MISSING FROM THIS DOCUMENT", st["label"]))
            story += [Paragraph(_t(m), st["bullet"], bulletText="\u2022") for m in report["missing_protections"]]

    # Clauses
    if not summary_only:
        story.append(Paragraph("Clause-by-clause analysis", st["h2"]))
    for i, c in enumerate(clauses, 1):
        level = c.get("risk_level", "")
        color = colors.HexColor(RISK_COLORS.get(level, "#5B6B8A"))
        title = c.get("issue_title") or (c.get("scanned_clause", "")[:80] + "...")
        head = Table([[Paragraph(_t(level), st["chip"]), Paragraph(f"{i}. {_t(title)}", st["clause_title"])]],
                     colWidths=[20 * mm, width - 20 * mm])
        head.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), color), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                  ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                                  ("LEFTPADDING", (1, 0), (1, 0), 8), ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE)]))
        block = [head]
        fav = _favours_label(c, report)
        if fav:
            block.append(Paragraph(_t(fav), ParagraphStyle("fav", parent=st["small"], textColor=MUTED, spaceBefore=3)))
        block += [Paragraph("CLAUSE", st["label"]), Paragraph(_highlight(c.get("scanned_clause", ""), c.get("problematic_text", "")), st["quote"])]
        flagged = (c.get("problematic_text") or "").strip()
        if flagged and _t(flagged) not in _t(c.get("scanned_clause", "")):
            block += [Paragraph("FLAGGED WORDING", st["label"]), Paragraph(_t(flagged), st["quote"])]
        first_block = KeepTogether(block[:3])
        story += [first_block] + block[3:]
        story += [Paragraph("WHY IT MATTERS IN THIS DOCUMENT", st["label"]), Paragraph(_t(c.get("explanation") or "-"), st["body"])]
        if c.get("practical_impact"):
            story += [Paragraph("PRACTICAL IMPACT", st["label"]), Paragraph(_t(c["practical_impact"]), st["body"])]
        if level != "GREEN" and c.get("suggested_revision"):
            story += [Paragraph("SUGGESTED REVISION", st["label"]), Paragraph(_t(c["suggested_revision"]), st["revision"])]
        if c.get("references"):
            links = "<br/>".join(
                f'\u2022 <link href="{escape(r.get("url", ""), {chr(34): "&quot;"})}" color="#2A7FE0">{_t(r.get("title", ""))}</link> '
                f'<font color="#5B6B8A">({_t(r.get("domain", ""))})</font>' for r in c["references"])
            story += [Paragraph("SOURCES CONSULTED (APPROVED LIST)", st["label"]), Paragraph(links, st["small"])]
        story.append(Spacer(1, 12))

    story += [Spacer(1, 6), Paragraph(_t(DISCLAIMER), ParagraphStyle("disc", parent=st["small"], textColor=MUTED))]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
