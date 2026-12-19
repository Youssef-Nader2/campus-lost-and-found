# Rebuild from the editable Markdown using Python 3.12+, ReportLab 5.x and Mistune 3.x.
# Run from any working directory: python docs/milestone-b/build_final_report.py
# This report builder reads local images/configs only and performs no AWS/app operations.
from pathlib import Path
from html import escape
import json
import mistune
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image, Table, TableStyle, Preformatted

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "milestone-b"
EVID = ROOT / "evidence" / "milestone-b"
MD = DOC / "MILESTONE_B_TECHNICAL_CHECKPOINT_FINAL.md"
PDF = DOC / "MILESTONE_B_TECHNICAL_CHECKPOINT_FINAL.pdf"
MARKER = "<!-- CONFIG_APPENDICES -->"

def appendix(title, files):
    out = ["<!-- page -->", "# " + title, ""]
    for label, path, note in files:
        out += ["## " + label, "", note, ""]
        out += ["    " + line for line in path.read_text(encoding="utf-8").rstrip().splitlines()]
        out.append("")
    return "\n".join(out)

def prepare_source():
    md = MD.read_text(encoding="utf-8")
    if MARKER in md:
        pages = []
        pages.append(appendix("Appendix A. Full sanitized base Compose configuration", [
            ("compose.yaml", ROOT / "compose.yaml", "Verified base file. The private .env is excluded; placeholders remain.")
        ]))
        pages.append(appendix("Appendix A. Local and AWS Compose overlays", [
            ("compose.local.yaml", ROOT / "compose.local.yaml", "Local loopback web port and persistent local photo volume."),
            ("compose.aws.yaml", ROOT / "compose.aws.yaml", "Existing EBS path, loopback app binding, private S3 configuration.")
        ]))
        pages.append(appendix("Appendix A. Admin and test Compose overlays", [
            ("compose.local-admin.yaml", ROOT / "compose.local-admin.yaml", "Optional loopback-only database route for the host-native local admin service."),
            ("compose.test.yaml", ROOT / "compose.test.yaml", "Isolated test target; no production database configuration.")
        ]))
        pages.append(appendix("Appendix B. Complete Dockerfile", [
            ("Dockerfile", ROOT / "Dockerfile", "Full verified Dockerfile; base is digest-pinned and runtime runs as UID/GID 10001.")
        ]))
        pages.append(appendix("Appendix C. Local checkpoint transcript", [
            ("Sanitized actual output, 14 December 2026", EVID / "local-checkpoint.txt", "Recorded local Compose, migration, health, SQL, focused test and cleanup results.")
        ]))
        browser = (EVID / "aws-live-browser.json").read_text(encoding="utf-8")
        aws_summary = (EVID / "aws-live-acceptance.md").read_text(encoding="utf-8")
        awsfile = EVID / "aws-live-browser.json"
        pages.append(appendix("Appendix D. Latest AWS live acceptance evidence", [
            ("Sanitized browser result JSON, 16 December 2026", awsfile, "Actual saved results; no active URL, account ID, or credential."),
            ("Release summary", EVID / "aws-live-acceptance.md", "Sanitized actual live acceptance and command record.")
        ]))
        provenance = [
            ["Embedded evidence", "Origin/date", "Use and qualification"],
            ["Figure 1 AWS topology", "M6 as-built diagram, 1 Dec 2026", "Historical reconciled VPC/EC2 design. Latest release reused existing infrastructure."],
            ["Figure 2 creation form", "M1 local browser validation, 1 Dec 2026", "Actual local UI screenshot; later successful create has HTTP/SQL evidence."],
            ["Figure 3 search/filter", "Latest AWS browser, 16 Dec 2026", "Actual synthetic result and live filter behavior."],
            ["Figure 4 photo detail", "Latest AWS browser, 16 Dec 2026", "Actual synthetic S3 photo; signed URL redacted."],
            ["Figure 5 admin", "M1 local admin validation, 1 Dec 2026", "Historical local UI, not AWS. Latest AWS change has HTTP/SQL evidence."],
            ["Local transcript", "Milestone B checkpoint, 14 Dec 2026", "Compose status, migration, health, synthetic SQL and focused tests."],
            ["AWS result/report", "Latest release, 16 Dec 2026", "Live health, S3, admin, rollback, persistence and cleanup."],
            ["Schema/backup", "M4 closeout, 1 Dec 2026", "Schema-only live dump and synthetic-only restore; no live row restore."],
            ["Official rubric", "CSE363 assignment pp. 6 and 8", "Milestone B criteria and LabRole alternative cited in report."]
        ]
        matrix = "| " + " | ".join(provenance[0]) + " |\n|---|---|---|\n"
        matrix += "\n".join("| " + " | ".join(row) + " |" for row in provenance[1:])
        pages.append("<!-- page -->\n# Appendix E. Evidence register, provenance, limitations\n\n" + matrix +
                     "\n\nUnavailable/not claimed: latest AWS console screenshot of the admin transition. The AWS result is evidenced by actual HTTP outcomes and database status read-back. No secret-bearing output, live presigned URL, production user data, or external repository hyperlink is embedded. The architecture figure is a prior dated capture paired with the later release evidence.\n\nReport ends. The PDF includes cover, contents, 18 report sections and appendices.")
        md = md.replace(MARKER, "\n\n".join(pages))
        MD.write_text(md, encoding="utf-8")
    if MARKER in md:
        raise RuntimeError("Appendix marker remains in editable source")

styles = getSampleStyleSheet()
NAVY = colors.HexColor("#16324F")
TEAL = colors.HexColor("#087F70")
INK = colors.HexColor("#233244")
MUTED = colors.HexColor("#5B6B7A")
LIGHT = colors.HexColor("#F4F7FA")
LINE = colors.HexColor("#D7E0E8")
styles.add(ParagraphStyle(name="H1x", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=NAVY, spaceAfter=9))
styles.add(ParagraphStyle(name="H2x", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10, leading=12, textColor=TEAL, spaceBefore=6, spaceAfter=4))
styles.add(ParagraphStyle(name="Bodyx", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.1, leading=10.2, textColor=INK, spaceAfter=4))
styles.add(ParagraphStyle(name="Smallx", parent=styles["BodyText"], fontName="Helvetica", fontSize=6.9, leading=8.4, textColor=INK, spaceAfter=3))
styles.add(ParagraphStyle(name="Captionx", parent=styles["BodyText"], fontName="Helvetica-Oblique", fontSize=7, leading=8.3, textColor=MUTED, alignment=1, spaceBefore=3, spaceAfter=5))
styles.add(ParagraphStyle(name="Cellx", parent=styles["BodyText"], fontName="Helvetica", fontSize=6.65, leading=8, textColor=INK))
styles.add(ParagraphStyle(name="Headcellx", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=6.75, leading=8.1, textColor=colors.white))
styles.add(ParagraphStyle(name="Codex", fontName="Courier", fontSize=6.2, leading=7.2, textColor=INK, backColor=LIGHT, borderColor=LINE, borderWidth=.3, borderPadding=4, spaceBefore=2, spaceAfter=3))
styles.add(ParagraphStyle(name="Coverx", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=NAVY, alignment=1, spaceAfter=12))
styles.add(ParagraphStyle(name="Subx", parent=styles["Normal"], fontName="Helvetica", fontSize=13, leading=17, textColor=TEAL, alignment=1, spaceAfter=8))

W = A4[0] - 84

def inlines(tokens):
    out = []
    for tok in tokens or []:
        typ = tok.get("type")
        raw = tok.get("raw", "")
        if typ == "text":
            out.append(escape(raw))
        elif typ == "strong":
            out.append("<b>" + inlines(tok.get("children")) + "</b>")
        elif typ == "emphasis":
            out.append("<i>" + inlines(tok.get("children")) + "</i>")
        elif typ == "codespan":
            out.append('<font name="Courier">' + escape(raw) + "</font>")
        elif typ in ("softbreak", "linebreak"):
            out.append(" ")
        elif typ == "link":
            out.append(inlines(tok.get("children")))
        elif typ == "image":
            out.append(inlines(tok.get("children")))
        else:
            if raw:
                out.append(escape(raw))
            elif tok.get("children"):
                out.append(inlines(tok.get("children")))
    return "".join(out)

def image_flow(url, width=None, max_height=5.75*inch):
    path = (DOC / url).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"missing embedded figure: {path}")
    im = Image(str(path))
    width = width or (W - 4)
    ratio = min(width / im.imageWidth, max_height / im.imageHeight)
    im.drawWidth = im.imageWidth * ratio
    im.drawHeight = im.imageHeight * ratio
    im.hAlign = "CENTER"
    return im

def table_widths(header, n):
    h = " ".join(header).lower()
    if n == 3 and header and header[0].lower() == "id":
        return [38, 152, W-190]
    if n == 3:
        return [106, 214, W-320]
    if n == 2:
        if "team member" in h: return [4.25*inch, W-4.25*inch]
        if "section" in h: return [W-56, 56]
        if "objective" in h: return [1.55*inch, W-1.55*inch]
        if "risk" in h: return [1.55*inch, W-1.55*inch]
        return [1.42*inch, W-1.42*inch]
    return [W/n] * n

def render_table(token):
    heads = token["children"][0].get("children", [])
    rows = [[inlines(c.get("children")) for c in heads]]
    for body in token["children"][1:]:
        for row in body.get("children", []):
            rows.append([inlines(c.get("children")) for c in row.get("children", [])])
    cols = len(rows[0])
    widths = table_widths([re.sub("<.*?>", "", x) for x in rows[0]], cols)
    data = []
    for ri, row in enumerate(rows):
        sty = "Headcellx" if ri == 0 else "Cellx"
        data.append([Paragraph(cell, styles[sty]) for cell in row])
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [("GRID",(0,0),(-1,-1),.3,LINE),("VALIGN",(0,0),(-1,-1),"TOP"),
                ("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),
                ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
                ("BACKGROUND",(0,0),(-1,0),NAVY)]
    if len(data)>1:
        commands.append(("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT]))
    t.setStyle(TableStyle(commands))
    return t

def blocks(page, index):
    ast = mistune.create_markdown(renderer="ast", plugins=["table"])(page)
    result = []
    headings = 0
    creation_gallery = False
    for tok in ast:
        typ = tok.get("type")
        if typ in ("blank_line", "thematic_break"):
            continue
        if typ == "heading":
            text = inlines(tok.get("children"))
            lvl = tok.get("attrs", {}).get("level", 1)
            if index == 0:
                if lvl == 1:
                    result += [Spacer(1, .18*inch), Paragraph(text, styles["Subx"])]
                elif lvl == 2:
                    result.append(Paragraph(text, styles["Coverx"]))
                else:
                    result.append(Paragraph(text, styles["Subx"]))
            else:
                result.append(Paragraph(text, styles["H1x"] if lvl == 1 else styles["H2x"]))
                headings += 1
        elif typ == "paragraph":
            children = tok.get("children", [])
            pics = [c for c in children if c.get("type") == "image"]
            if pics and len(children) == 1:
                if index == 12:
                    if not creation_gallery:
                        images = [c for block in ast if block.get("type") == "paragraph" for c in block.get("children", []) if c.get("type") == "image"]
                        half = (W - 10) / 2
                        pair = [image_flow(c.get("attrs", {}).get("url", ""), half, 3.2*inch) for c in images[:2]]
                        grid = Table([pair], colWidths=[half,half], hAlign="CENTER")
                        grid.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),2),("RIGHTPADDING",(0,0),(-1,-1),2)]))
                        result.append(grid)
                        creation_gallery = True
                else:
                    result.append(image_flow(pics[0].get("attrs", {}).get("url", "")))
            else:
                text = inlines(children)
                is_caption = text.startswith("<i>Figure") or text.startswith("<i>Historical") or text.startswith("<i>Actual")
                result.append(Paragraph(text, styles["Captionx"] if is_caption else styles["Bodyx"]))
        elif typ == "table":
            result.append(render_table(tok))
            result.append(Spacer(1,4))
        elif typ == "block_code":
            raw = tok.get("raw", "").rstrip()
            result.append(Preformatted(raw, styles["Codex"], maxLineLength=125))
        elif typ == "list":
            ordered = tok.get("attrs", {}).get("ordered", False)
            for i, item in enumerate(tok.get("children", []), 1):
                text = []
                for sub in item.get("children", []):
                    if sub.get("type") == "paragraph":
                        text.append(inlines(sub.get("children")))
                    elif sub.get("type") == "block_text":
                        text.append(inlines(sub.get("children")))
                bullet = f"{i}." if ordered else "•"
                result.append(Paragraph(escape(bullet) + " " + " ".join(text), styles["Bodyx"]))
    return result

def on_page(canvas, doc):
    n = canvas.getPageNumber()
    if n == 1: return
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(LINE)
    canvas.line(42, height-36, width-42, height-36)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(42, height-28, "CSE363  |  CAMPUS LOST & FOUND  |  MILESTONE B")
    canvas.line(42, 35, width-42, 35)
    canvas.drawString(42, 22, "Self-contained technical checkpoint · 16 December 2026")
    canvas.drawRightString(width-42, 22, str(n))
    canvas.restoreState()

def build():
    prepare_source()
    md = MD.read_text(encoding="utf-8")
    pages = [p.strip() for p in md.split("<!-- page -->")]
    if len(pages) != 29:
        raise RuntimeError(f"expected 29 authored pages, found {len(pages)}")
    story = []
    for idx, page in enumerate(pages):
        story.extend(blocks(page, idx))
        if idx < len(pages)-1:
            story.append(PageBreak())
    doc = SimpleDocTemplate(str(PDF), pagesize=A4, rightMargin=42, leftMargin=42, topMargin=47, bottomMargin=44,
        title="Campus Lost & Found — Milestone B Technical Checkpoint", author="CSE363 Cloud Computing Project Team")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("PDF", PDF)
    print("MARKDOWN", MD)
    print("BYTES", PDF.stat().st_size)
    print("AUTHORED_PAGES", len(pages))

if __name__ == "__main__":
    import re
    build()
