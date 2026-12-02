import io, re
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Emu, Inches, Pt as PPt

LABELS = {
    "uk": dict(work="Реферат", subj="з предмету", on="на тему:", by="Виконав(ла): учень(иця)", cls="клас", thes="Тези до презентації", notes="Текст виступу"),
    "ru": dict(work="Реферат", subj="по предмету", on="на тему:", by="Выполнил(а): ученик(ца)", cls="класса", thes="Тезисы к презентации", notes="Текст выступления"),
    "en": dict(work="Report", subj="Subject:", on="Topic:", by="Author: student", cls="grade", thes="Presentation outline", notes="Speech text"),
}
DOC_STYLE = {  # (цвет заголовков, заголовок 1 по центру и капсом, курсив у подзаголовков)
    "minimal": ("000000", False, False),
    "strict": ("000000", True, False),
    "newspaper": ("5A1A1A", False, True),
}


def _tnr(run, size=14, bold=None, italic=None, color=None):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def _setup(doc, style):
    sec = doc.sections[0]
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(3), Cm(1.5), Cm(2), Cm(2)
    color, _, italic = DOC_STYLE[style]
    n = doc.styles["Normal"]
    n.font.name, n.font.size = "Times New Roman", Pt(14)
    n.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    n.paragraph_format.line_spacing = 1.5
    n.paragraph_format.space_after = Pt(0)
    for name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 14)):
        h = doc.styles[name]
        h.font.name, h.font.size, h.font.bold = "Times New Roman", Pt(size), True
        h.font.italic = italic and name != "Heading 1"
        h.font.color.rgb = RGBColor.from_string(color)
        h.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        h.element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
        h.element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
        h.paragraph_format.line_spacing = 1.5
        h.paragraph_format.space_before = Pt(12)


def _inline(par, text, size=14):
    for i, chunk in enumerate(re.split(r"\*\*", text)):
        if chunk:
            _tnr(par.add_run(chunk), size, bold=(i % 2 == 1) or None)


def _para(doc, text, align=None, size=14, bold=None, space_before=0, indent=False):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    if indent:
        p.paragraph_format.first_line_indent = Cm(1.25)
    if bold:
        _tnr(p.add_run(text), size, bold=True)
    else:
        _inline(p, text, size)
    return p


def _title_page(doc, cfg, subject, topic, work):
    L = LABELS.get(cfg["lang"], LABELS["uk"])
    C = WD_ALIGN_PARAGRAPH.CENTER
    _para(doc, work.upper(), C, 20, True, space_before=140)
    _para(doc, f"{L['subj']} «{subject}»", C, 16, space_before=12)
    _para(doc, L["on"], C, 14, space_before=30)
    _para(doc, f"«{topic}»", C, 18, True, space_before=6)
    _para(doc, f"{L['by']} {cfg['klass']} {L['cls']}", WD_ALIGN_PARAGRAPH.RIGHT, 14, space_before=120)
    _para(doc, f"{cfg['first_name']} {cfg['last_name']}", WD_ALIGN_PARAGRAPH.RIGHT, 14, True)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def make_referat_docx(path, cfg, subject, topic, markdown, style="minimal"):
    doc = Document()
    _setup(doc, style)
    L = LABELS.get(cfg["lang"], LABELS["uk"])
    _title_page(doc, cfg, subject, topic, L["work"])
    center_h1 = DOC_STYLE[style][1]
    for line in markdown.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", s)
        if m:
            level, txt = len(m.group(1)), m.group(2).replace("**", "")
            h = doc.add_heading(level=min(level, 3))
            _tnr(h.add_run(txt.upper() if (center_h1 and level <= 2) else txt), 16 if level == 1 else 14, True,
                 color=DOC_STYLE[style][0])
            if center_h1 and level <= 2:
                h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif re.match(r"^[-*•]\s+", s):
            p = doc.add_paragraph(style="List Bullet")
            _inline(p, re.sub(r"^[-*•]\s+", "", s))
        elif re.match(r"^\d+[.)]\s+", s):
            p = doc.add_paragraph(style="List Number")
            _inline(p, re.sub(r"^\d+[.)]\s+", "", s))
        else:
            p = _para(doc, s, WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True)
    doc.save(path)


def make_theses_docx(path, cfg, subject, topic, slides, style="minimal"):
    doc = Document()
    _setup(doc, style)
    L = LABELS.get(cfg["lang"], LABELS["uk"])
    _title_page(doc, cfg, subject, topic, L["thes"])
    for i, s in enumerate(slides, 1):
        h = doc.add_heading(level=2)
        _tnr(h.add_run(f"{i}. {s['title']}"), 14, True, color=DOC_STYLE[style][0])
        for b in s.get("bullets", []):
            _inline(doc.add_paragraph(style="List Bullet"), b)
        if s.get("speaker_notes"):
            _para(doc, s["speaker_notes"], WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True)
    doc.save(path)


THEMES = {
    "minimal": dict(bg="FFFFFF", fg="1F2937", accent="2563EB", font="Calibri"),
    "strict": dict(bg="F5F6F8", fg="111827", accent="1E3A8A", font="Times New Roman"),
    "newspaper": dict(bg="F2EAD8", fg="2B2118", accent="8B1E1E", font="Georgia"),
}


def _rgb(h):
    return PRGB.from_string(h)


def _text(slide, x, y, w, h, text, size, color, font, bold=False, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.size, r.font.bold, r.font.name = PPt(size), bold, font
    r.font.color.rgb = _rgb(color)
    return tf


def make_pptx(path, cfg, topic, slides, images, style="minimal"):
    """slides: [{title,bullets,speaker_notes}], images: список JPEG-байтов или None (по числу слайдов)."""
    T = THEMES[style]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    W, H = prs.slide_width, prs.slide_height
    for i, s in enumerate(slides):
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl.background.fill.solid()
        sl.background.fill.fore_color.rgb = _rgb(T["bg"])
        bar = sl.shapes.add_shape(1, 0, 0, Inches(0.25), H)
        bar.fill.solid(); bar.fill.fore_color.rgb = _rgb(T["accent"]); bar.line.fill.background()
        img = images[i] if i < len(images) else None
        if i == 0:
            _text(sl, Inches(0.9), Inches(2.2), Inches(8 if img else 11.5), Inches(2), s["title"] or topic, 44, T["fg"], T["font"], True, MSO_ANCHOR.BOTTOM)
            _text(sl, Inches(0.9), Inches(4.5), Inches(8 if img else 11.5), Inches(1),
                  f"{cfg['first_name']} {cfg['last_name']}, {cfg['klass']}", 22, T["accent"], T["font"])
            box = (Inches(9.2), Inches(1.5), Inches(3.6), Inches(4.5))
        else:
            _text(sl, Inches(0.9), Inches(0.5), Inches(11.5), Inches(1.1), s["title"], 34, T["fg"], T["font"], True, MSO_ANCHOR.MIDDLE)
            bw = Inches(6.4) if img else Inches(11.5)
            tf = _text(sl, Inches(0.9), Inches(1.9), bw, Inches(5), "", 22, T["fg"], T["font"])
            first = True
            for b in s.get("bullets", []):
                p = tf.paragraphs[0] if first else tf.add_paragraph()
                first = False
                r = p.add_run(); r.text = "•  " + b
                r.font.size, r.font.name = PPt(22), T["font"]
                r.font.color.rgb = _rgb(T["fg"])
                p.space_after = PPt(12)
            box = (Inches(7.6), Inches(1.9), Inches(5.2), Inches(4.8))
        if img:
            iw, ih = Image.open(io.BytesIO(img)).size
            bx, by, bw_, bh = box
            scale = min(bw_ / iw, bh / ih)
            w, h = int(iw * scale), int(ih * scale)
            sl.shapes.add_picture(io.BytesIO(img), bx + (bw_ - w) // 2, by + (bh - h) // 2, w, h)
        if s.get("speaker_notes"):
            sl.notes_slide.notes_text_frame.text = s["speaker_notes"]
    prs.save(path)
