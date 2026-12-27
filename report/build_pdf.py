"""Tiny markdown -> PDF converter (headings, bullets, pipe tables, bold/italic) using reportlab."""
import re, sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem, Preformatted
def inline(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t); t = re.sub(r"(?<!\*)\*(?!\s)(.+?)\*", r"<i>\1</i>", t)
    return re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t)
def build(md, out, base=9.5, margin=16):
    ss = getSampleStyleSheet()
    N = ParagraphStyle("N", parent=ss["Normal"], fontSize=base, leading=base*1.32, spaceAfter=3)
    H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=base+7, spaceAfter=4, spaceBefore=2)
    H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=base+2.5, spaceAfter=2, spaceBefore=6, textColor=colors.HexColor("#1f3a5f"))
    H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontSize=base+1, spaceAfter=1, spaceBefore=4)
    C = ParagraphStyle("C", parent=N, fontSize=base-1.5, leading=(base-1.5)*1.25, spaceAfter=0)
    st, lines, i = [], md.split("\n"), 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            j = i+1; blk = []
            while not lines[j].startswith("```"): blk.append(lines[j]); j += 1
            st.append(Preformatted("\n".join(blk), ParagraphStyle("P", fontName="Courier", fontSize=base-2, leading=base, backColor=colors.HexColor("#f3f3f3")))); i = j+1; continue
        if l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[\s\-:|]+\|$", lines[i]): rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            w = A4[0]-2*margin*mm; n = len(rows[0]); lens = [max(len(r[k]) if k < len(r) else 0 for r in rows) for k in range(n)]
            tot = sum(min(x, 60)+6 for x in lens); cw = [w*(min(x, 60)+6)/tot for x in lens]
            data = [[Paragraph(inline(c), C) for c in r] + [""]*(n-len(r)) for r in rows]
            t = Table(data, colWidths=cw, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe7f2")), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
            st += [t, Spacer(1, 4)]; continue
        if l.startswith("# "): st.append(Paragraph(inline(l[2:]), H1))
        elif l.startswith("## "): st.append(Paragraph(inline(l[3:]), H2))
        elif l.startswith("### "): st.append(Paragraph(inline(l[4:]), H3))
        elif re.match(r"^(\-|\d+\.) ", l):
            items = []; num = bool(re.match(r"^\d+\.", l))
            while i < len(lines) and re.match(r"^(\-|\d+\.) ", lines[i]):
                items.append(ListItem(Paragraph(inline(re.sub(r"^(\-|\d+\.) ", "", lines[i])), N), leftIndent=12)); i += 1
            st.append(ListFlowable(items, bulletType="1" if num else "bullet", start=1 if num else None, leftIndent=12, bulletFontSize=base-1)); continue
        elif l.strip(): st.append(Paragraph(inline(l), N))
        i += 1
    SimpleDocTemplate(out, pagesize=A4, leftMargin=margin*mm, rightMargin=margin*mm, topMargin=margin*mm, bottomMargin=margin*mm).build(st)
if __name__ == "__main__":
    build(open(sys.argv[1]).read(), sys.argv[2], base=float(sys.argv[3]) if len(sys.argv) > 3 else 9.5)
