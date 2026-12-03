"""Build the AGU26 poster (44 x 44 in, square) from poster_text.md + the figure PNGs beside it.

    /scratch/tpj8/envs/pptx/bin/python reports/agu_2026-12/build_poster.py [--render]

Python: /scratch/tpj8/envs/pptx (python-pptx 1.0.2; the sfincs env has no python-pptx). --render needs
LibreOffice (/scratch/tpj8/lo/bin/soffice, how the 11-16 Rutgers PDF was made) and poppler (pdftoppm,
pdftotext, in the same pptx env); run it through srun on a compute node, not on the vscode node.

Starts from the Rutgers print file (reports/poster_2026-11-13/poster_final_2026-11-16.pptx) so the theme
(scarlet CC0033, PT Serif headings, Source Sans 3 body) and the Rutgers logo carry over; every other shape is
dropped and the slide is re-flowed to 44 x 44 in. Layout (user 12-01: an academic poster like the Rutgers one):
Abstract + Methods (table, Fig. 1) on the left; Results 1 (Figs. 2-4) and Results 2 (Figs. 5-6) on the right;
a bottom band with Conclusions and the footnotes / references / credits.

FONTS (12-01): the template carried PowerPoint's embedded font SUBSETS (only the glyphs the Rutgers poster used:
no '%' or ':' in PT Serif Bold), and LibreOffice used them, so the PDF lost glyphs in strict viewers. The build
now DROPS the embedded fonts and LibreOffice renders with the full files in ./fonts (PT Serif, Source Sans 3, OFL),
copied into LibreOffice's own font folder (FONT_DIR). To edit the .pptx elsewhere, install both families.

Text: every word comes from poster_text.md. Figures: the FIGS files in this folder, each fitted (aspect kept)
into its slot; a missing figure becomes a labelled dashed box.

Overflow: python-pptx does not autofit, so each text box is sized here with the real fonts' metrics, shrinking
from the design size down to a floor; anything still too big is printed as a WARNING. --render then checks the
real rendering (every word in the PDF must sit inside its text box) and draws the preview with Ghostscript, the
stricter renderer that showed the missing glyphs.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

import segno
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TEMPLATE = REPO / "reports/poster_2026-11-13/poster_final_2026-11-16.pptx"
TEXT = HERE / "poster_text.md"
OUT = HERE / "poster_agu_2026.pptx"
SOFFICE = Path("/scratch/tpj8/lo/bin/soffice")
LO_PROFILE = "file:///scratch/tpj8/lo/lo_profile"
POPPLER = Path("/scratch/tpj8/envs/pptx/bin")
FONT_DIR = Path("/scratch/tpj8/lo/root/opt/libreoffice26.2/share/fonts/truetype")
FONTS_HERE = HERE / "fonts"

# --- design constants (inches / points) ---------------------------------------------------------------
W = H = 44.0
M = 0.75  # outer margin
GAP = 0.4
SCARLET = RGBColor(0xCC, 0x00, 0x33)
INK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x62, 0x66, 0x6A)
TILE = RGBColor(0xEF, 0xEF, 0xEF)
MISSING = RGBColor(0xC0, 0x00, 0xC0)  # unfilled {placeholder}
LINE = 1.15  # exact line spacing, x font size
OUTLINE_EMU = 19050  # 1.5 pt, as the Rutgers panels

BODY_MIN = 28  # floor for body text at print size
TITLE_PT = 92
HEAD_PT = 52  # section headings
STRIPE = RGBColor(0xF2, 0xF2, 0xF2)  # methods-table alternate rows

FIGS = {  # slot name -> file
    "model": "fig_model.png",
    "hwm": "fig_validation_hwm.png",
    "gauges": "fig_validation_gauges.png",
    "fema": "fig_validation_fema.png",
    "power": "fig_power.png",
    "slr": "fig_slr.png",
}


# --- text source ----------------------------------------------------------------------------------------
def read_text(path):
    """{section: [lines]} from poster_text.md; '>' note lines and blank lines dropped."""
    sec, cur = {}, None
    for raw in path.read_text().splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            cur = line[3:].strip()
            sec[cur] = []
        elif cur and line.strip() and not line.lstrip().startswith(">"):
            sec[cur].append(line.strip())
    # keep a number with its unit, and NJ-SFINCS in one piece, on one line (no-break space /
    # no-break hyphen; all three fonts carry U+00A0 and U+2011, checked 12-01)
    for k, lines in sec.items():
        if k in ("qr", "contact"):
            continue
        sec[k] = [
            re.sub(r"(\d) (%|m\b|km\b|h\b)", "\\1\u00a0\\2", t).replace(
                "NJ-SFINCS", "NJ\u2011SFINCS"
            )
            for t in lines
        ]
    values = {}
    for line in sec.pop("values", []):
        k, _, v = line.partition(":")
        values[k.strip()] = v.strip()
    return sec, values


def items(lines):
    """'- left | right' list items -> [(left, right)]."""
    out = []
    for line in lines:
        left, _, right = line.lstrip("- ").partition("|")
        out.append((left.strip(), right.strip()))
    return out


TOKEN = re.compile(r"(\*\*|\^[^^]+\^|\{[a-z_]+\})")


def runs_of(text, values, missing):
    """Inline markup -> [(text, bold, sup, magenta)]: **bold**, ^sup^, {value}."""
    out, bold = [], False
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok == "**":
            bold = not bold
        elif tok.startswith("^") and tok.endswith("^") and len(tok) > 2:
            out.append((tok[1:-1], bold, True, False))
        elif tok.startswith("{") and tok.endswith("}"):
            key = tok[1:-1]
            val = values.get(key, "")
            if val:
                out.append((val, bold, False, False))
            else:
                missing.add(key)
                out.append((tok, bold, False, True))
        else:
            out.append((tok, bold, False, False))
    return out


# --- measuring (the real fonts) ------------------------------------------------------------------------
_FONTS = {}


def _font(face, bold):
    key = (face, bold)
    if key not in _FONTS:
        name = {
            ("mn", False): "SourceSans3-Regular.ttf",
            ("mn", True): "SourceSans3-Bold.ttf",
            ("mj", False): "PTSerif-Regular.ttf",
            ("mj", True): "PTSerif-Bold.ttf",
        }[key]
        _FONTS[key] = ImageFont.truetype(str(FONTS_HERE / name), 1000)
    return _FONTS[key]


def text_width(s, face, bold, pt):
    return 1.02 * _font(face, bold).getlength(s) / 1000.0 * pt / 72.0  # 2 % margin


def wrap_lines(runs, face, pt, width, base_bold=False):
    """Greedy word wrap of one paragraph's runs; returns (n_lines, widest line in inches)."""
    words = []  # (width_in, followed_by_space)
    for text, bold, sup, _ in runs:
        size = pt * 0.6 if sup else pt
        parts = re.split(r"( )", text)
        for p in parts:
            if p == " ":
                if words:
                    words[-1][1] = True
                continue
            if not p:
                continue
            w = text_width(p, face, bold or base_bold, size)
            if (
                words and not words[-1][1]
            ):  # glued to the previous token (no space): same word
                words[-1][0] += w
            else:
                words.append([w, False])
    space = text_width(" ", face, base_bold, pt)
    n, cur, widest = 1, 0.0, 0.0
    for w, _ in words:
        add = w if cur == 0 else space + w
        if cur > 0 and cur + add > width:
            widest = max(widest, cur)
            n, cur = n + 1, w
        else:
            cur += add
    return n, max(widest, cur)


# --- pptx helpers -----------------------------------------------------------------------------------------
class Poster:
    def __init__(self, values):
        self.prs = Presentation(str(TEMPLATE))
        self.prs.slide_width = Inches(W)
        self.prs.slide_height = Inches(H)
        self.slide = self.prs.slides[0]
        self.values = values
        self.missing = set()
        self.warnings = []
        self.boxes = []  # (name, x, y, w, h) inches, for the render check
        self.words = {}  # name -> word count (body accounting)
        self.sizes = {}  # name -> (size used, design size)
        self.used = {}  # name -> inches of text height at the size used
        self.logo = None
        self._strip_template()

    def _strip_template(self):
        tree = self.slide.shapes._spTree
        for sh in list(self.slide.shapes):
            if sh.shape_type == 13 and sh.image.size == (2447, 626):  # the Rutgers logo
                self.logo = sh
                continue
            tree.remove(sh._element)
        xml = self.slide._element.xml
        for rid, rel in list(self.slide.part.rels.items()):
            if rel.reltype.endswith(("/image", "/chart")) and f'"{rid}"' not in xml:
                self.slide.part.drop_rel(rid)
        notes = self.slide.notes_slide.notes_text_frame
        notes.text = "AGU26 poster, built by reports/agu_2026-12/build_poster.py from poster_text.md."

    # text --------------------------------------------------------------------------------------------
    def text(
        self,
        name,
        x,
        y,
        w,
        h,
        paras,
        pt,
        floor=None,
        face="mn",
        bold=False,
        color=INK,
        align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP,
        max_lines=None,
        space_after=0.0,
        count=None,
        line=LINE,
    ):
        """A text box whose font shrinks from pt to floor until the paragraphs fit.

        A paragraph starting '- ' is a bullet, one starting 'N. ' is numbered; both hang."""
        floor = floor or pt
        kinds, texts = [], []
        for ptxt in paras:
            m = re.match(r"^(\d+)\. (.*)$", ptxt)
            if ptxt.startswith("- "):
                kinds.append(("bullet", 0))
                texts.append(ptxt[2:])
            elif m:
                kinds.append(("num", int(m.group(1))))
                texts.append(m.group(2))
            else:
                kinds.append(None)
                texts.append(ptxt)
        runs = [runs_of(t, self.values, self.missing) for t in texts]

        def hang(s):
            return 1.25 * s / 72 if any(kinds) else 0.0

        def need(s):
            lines = [
                wrap_lines(r, face, s, w - (hang(s) if k else 0.0), bold)[0]
                for r, k in zip(runs, kinds)
            ]
            hh = sum(lines) * s * line / 72 + space_after * s / 72 * (len(runs) - 1)
            return lines, hh

        size = None
        for s in range(int(pt), int(floor) - 1, -1):
            lines, hh = need(s)
            if hh <= h and (max_lines is None or max(lines) <= max_lines):
                size = s
                break
        if size is None:
            size = int(floor)
            lines, hh = need(size)
            self.warnings.append(
                f"{name}: does not fit at the {floor} pt floor "
                f"({sum(lines)} lines, {hh:.2f} in of {h:.2f} in)"
            )
        self.used[name] = need(size)[1]
        tb = self.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tb.name = name
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = anchor
        for i, (r, k) in enumerate(zip(runs, kinds)):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.alignment = align
            para.line_spacing = Pt(size * line)
            if space_after and i < len(runs) - 1:
                para.space_after = Pt(space_after * size)
            if k:
                pPr = para._p.get_or_add_pPr()
                hg = str(int(Inches(hang(size))))
                pPr.set("marL", hg)
                pPr.set("indent", "-" + hg)
                if k[0] == "bullet":
                    bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
                else:
                    bu = pPr.makeelement(
                        qn("a:buAutoNum"),
                        {"type": "arabicPeriod", "startAt": str(k[1])},
                    )
                pPr.append(bu)
            for t, b, sup, magenta in r:
                run = para.add_run()
                run.text = t
                f = run.font
                f.name = "+mj-lt" if face == "mj" else "+mn-lt"
                f.size = Pt(size)
                f.bold = bool(b or bold)
                f.color.rgb = MISSING if magenta else color
                if sup:
                    f._rPr.set("baseline", "30000")
        self.boxes.append((name, x, y, w, h))
        self.sizes[name] = (size, pt)
        if count:
            plain = " ".join("".join(t for t, *_ in r) for r in runs)
            self.words[count] = self.words.get(count, 0) + sum(
                1 for t in plain.split() if re.search(r"[\w{}]", t)
            )
        return size

    def heading(self, name, x, y, w, txt):
        self.text(
            name,
            x,
            y,
            w,
            1.0,
            [txt],
            HEAD_PT,
            40,
            face="mj",
            bold=True,
            color=SCARLET,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
            max_lines=1,
        )

    def table(self, name, x, y, w, rows, pt, floor, label_w, max_h, pad=0.09):
        """Two-column table (bold label | text), alternate rows shaded; font shrinks to fit max_h.
        Returns its height."""
        tw = w - label_w - 0.45

        def heights(s):
            out = []
            for lab, txt in rows:
                nl = wrap_lines(runs_of(lab, {}, set()), "mn", s, label_w - 0.25, True)[
                    0
                ]
                nt = wrap_lines(runs_of(txt, self.values, set()), "mn", s, tw)[0]
                out.append(max(nl, nt) * s * LINE / 72 + 2 * pad)
            return out

        size = floor
        for s in range(int(pt), int(floor) - 1, -1):
            if sum(heights(s)) <= max_h:
                size = s
                break
        else:
            self.warnings.append(f"{name}: table does not fit at {floor} pt")
        hs = heights(size)
        yy = y
        for i, ((lab, txt), rh) in enumerate(zip(rows, hs)):
            if i % 2 == 0:
                self.rect(
                    x, yy, w, rh, fill=STRIPE, outline=False, name=f"{name} row {i}"
                )
            self.text(
                f"{name} label {i}",
                x + 0.2,
                yy,
                label_w - 0.25,
                rh,
                [lab],
                size,
                size,
                bold=True,
                anchor=MSO_ANCHOR.MIDDLE,
                count="methods",
            )
            self.text(
                f"{name} text {i}",
                x + label_w + 0.2,
                yy,
                tw,
                rh,
                [txt],
                size,
                size,
                anchor=MSO_ANCHOR.MIDDLE,
                count="methods",
            )
            yy += rh
        top = self.rect(x, y, w, yy - y, name=f"{name} frame")
        top.line.width = Emu(OUTLINE_EMU)
        return yy - y

    # shapes ------------------------------------------------------------------------------------------
    def rect(self, x, y, w, h, fill=None, outline=True, name=None, dash=False):
        sh = self.slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
        )
        if name:
            sh.name = name
        if fill is None:
            sh.fill.background()
        else:
            sh.fill.solid()
            sh.fill.fore_color.rgb = fill
        if outline:
            sh.line.color.rgb = GREY if dash else INK
            sh.line.width = Emu(OUTLINE_EMU)
            if dash:
                sh.line.dash_style = 4  # MSO_LINE.DASH
        else:
            sh.line.fill.background()
        sh.shadow.inherit = False
        return sh

    def aspect(self, key, default=1.0):
        path = HERE / FIGS[key]
        if not path.exists():
            return default
        with Image.open(path) as im:
            return im.size[0] / im.size[1]

    def figure(self, key, x, y, w, h):
        path = HERE / FIGS[key]
        if path.exists():
            with Image.open(path) as im:
                pw, ph = im.size
            scale = min(w / pw, h / ph)
            fw, fh = pw * scale, ph * scale
            pic = self.slide.shapes.add_picture(
                str(path),
                Inches(x + (w - fw) / 2),
                Inches(y + (h - fh) / 2),
                Inches(fw),
                Inches(fh),
            )
            pic.name = f"Figure {key}"
            drawn = pw / 300.0  # the figures are drawn at print size, 300 dpi
            print(
                f"  figure {FIGS[key]:26s} -> {fw:.2f} x {fh:.2f} in "
                f"({fw * fh / (w * h):.0%} of its slot; printed at {fw / drawn:.2f} x drawn size)"
            )
        else:
            self.rect(x, y, w, h, name=f"Slot {key}", dash=True)
            print(
                f"  figure {FIGS[key]:26s} MISSING -> placeholder {w:.1f} x {h:.1f} in"
            )

    def save(self, path):
        # the logo goes on top of the banner rectangle drawn after it
        if self.logo is not None:
            tree = self.slide.shapes._spTree
            tree.remove(self.logo._element)
            tree.append(self.logo._element)
        # drop the template's embedded font SUBSETS (they lack glyphs, e.g. '%' in PT Serif Bold)
        pres = self.prs.part._element
        for el in pres.findall(qn("p:embeddedFontLst")):
            pres.remove(el)
        for rid, rel in list(self.prs.part.rels.items()):
            if rel.reltype.endswith("/font"):
                self.prs.part.drop_rel(rid)
        cp = self.prs.core_properties
        cp.author = cp.last_modified_by = "Tyler P. Janoski"
        cp.title = (
            "AGU26 poster: threats to NJ electric infrastructure from coastal flooding"
        )
        self.prs.save(str(path))


# --- layout -------------------------------------------------------------------------------------------
def build(sec, values):
    P = Poster(values)

    # banner ---------------------------------------------------------------------------------------------
    bx, by, bw, bh = M, M, W - 2 * M, 5.2
    P.rect(bx, by, bw, bh, fill=RGBColor(0xFF, 0xFF, 0xFF), name="Banner")
    logo_w = 7.6
    logo_h = logo_w * 626 / 2447
    lx = bx + bw - 0.45 - logo_w
    P.logo.left, P.logo.top = Inches(lx), Inches(by + 0.3)
    P.logo.width, P.logo.height = Inches(logo_w), Inches(logo_h)
    qy = by + 0.3 + logo_h + 0.2
    q = by + bh - 0.25 - qy
    qr_png = HERE / "qr_site.png"
    segno.make(sec["qr"][0], error="m").save(
        str(qr_png), scale=40, border=2, dark="black", light="white"
    )
    P.slide.shapes.add_picture(
        str(qr_png), Inches(lx), Inches(qy), Inches(q), Inches(q)
    ).name = "QR site"
    P.text(
        "Contact",
        lx + q + 0.3,
        qy,
        logo_w - q - 0.3,
        q,
        sec["contact"],
        28,
        22,
        anchor=MSO_ANCHOR.MIDDLE,
        max_lines=1,
    )
    tx, tw = bx + 0.45, bw - 0.45 - logo_w - 0.9
    P.text(
        "Title",
        tx,
        by + 0.2,
        tw,
        2.65,
        sec["title"],
        TITLE_PT,
        56,
        face="mj",
        bold=True,
        color=SCARLET,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.BOTTOM,
        max_lines=1,
        line=0.95,
    )
    P.text(
        "Authors",
        tx,
        by + 2.95,
        tw,
        0.95,
        sec["authors"],
        48,
        40,
        align=PP_ALIGN.CENTER,
        max_lines=1,
    )
    P.text(
        "Affiliations",
        tx,
        by + 3.95,
        tw,
        0.8,
        sec["affiliations"],
        32,
        26,
        align=PP_ALIGN.CENTER,
    )

    # every block is sized to its measured content (user 12-01: less white space, bigger
    # captions and figures); the space this frees goes to the figures
    top = by + bh + GAP
    PAD = 0.3  # inner padding of a panel
    HEAD = 1.25  # heading block at the top of a panel
    CAP_PT = 32  # figure captions

    def meas(paras, w, pt, space_after=0.0):
        """Height (in) of paragraphs at pt in width w; numbered / bulleted ones hang."""
        hh = 0.0
        for p in paras:
            t, hang = p, 0.0
            if p.startswith("- "):
                t, hang = p[2:], 1.25 * pt / 72
            elif re.match(r"^\d+\. ", p):
                t, hang = p.split(" ", 1)[1], 1.25 * pt / 72
            n = wrap_lines(runs_of(t, values, set()), "mn", pt, w - hang)[0]
            hh += n * pt * LINE / 72
        return hh + space_after * pt / 72 * (len(paras) - 1)

    def cap(key, w):
        return meas(sec[key], w, CAP_PT) + 0.05

    # bottom band: conclusions (left), footnotes + references + credits (right) -------------------------------
    cw = 29.0
    con_w = cw - 2 * PAD - 0.4
    con_pt = 36
    band_h = 1.2 + meas(sec["conclusions"], con_w, con_pt, 0.25) + 0.35
    band_y = H - M - band_h
    bottom = band_y - GAP  # bottom of the two upper columns
    P.rect(
        M, band_y, cw, band_h, fill=RGBColor(0xFF, 0xFF, 0xFF), name="Panel conclusions"
    )
    P.heading(
        "Heading conclusions",
        M + PAD,
        band_y + 0.12,
        cw - 2 * PAD,
        sec["conclusions_heading"][0],
    )
    P.text(
        "Conclusions",
        M + PAD + 0.2,
        band_y + 1.2,
        con_w,
        band_h - 1.2 - 0.2,
        sec["conclusions"],
        con_pt,
        BODY_MIN,
        space_after=0.25,
        count="conclusions",
    )
    nx = M + cw + GAP
    nw = W - M - nx
    # 12-02 (Fable print check, user): the footnotes hold the definitions (estimator, the
    # 0.15 m site rule, "a flooded site need not fail"), so they print larger than the
    # references + credits under them
    fn_pt = 20
    fn_h = meas(sec["footnotes"], nw, fn_pt) + 0.1
    P.text(
        "Footnotes",
        nx,
        band_y,
        nw,
        fn_h,
        sec["footnotes"],
        fn_pt,
        18,
        color=GREY,
    )
    P.text(
        "Notes",
        nx,
        band_y + fn_h + 0.15,
        nw,
        band_h - fn_h - 0.15,
        sec["references"] + sec["credits"],
        16,
        12,
        color=GREY,
        space_after=0.2,
    )

    # left column: abstract, methods ------------------------------------------------------------------------
    ax, aw = M, 13.4
    ix, iw = ax + PAD, aw - 2 * PAD
    abs_pt = 34
    abs_h = meas(sec["abstract"], iw, abs_pt) + 0.1
    ab_box = HEAD + abs_h + 0.3
    P.rect(ax, top, aw, ab_box, name="Panel abstract")
    P.heading("Heading abstract", ix, top + 0.15, iw, "Abstract")
    P.text(
        "Abstract",
        ix,
        top + HEAD,
        iw,
        abs_h,
        sec["abstract"],
        abs_pt,
        BODY_MIN,
        count="abstract",
    )

    my = top + ab_box + GAP
    P.rect(ax, my, aw, bottom - my, name="Panel methods")
    P.heading("Heading methods", ix, my + 0.15, iw, "Methods")
    fig1_h = iw / P.aspect("model")
    c1 = cap("caption_model", iw)
    t_max = bottom - my - HEAD - 0.3 - fig1_h - 0.08 - c1 - 0.2
    t_h = P.table(
        "Methods", ix, my + HEAD, iw, items(sec["methods"]), 36, 24, 2.9, t_max
    )
    fy = my + HEAD + t_h + 0.3
    fh = bottom - 0.2 - c1 - 0.08 - fy
    P.figure("model", ix, fy, iw, fh)
    P.text(
        "Caption model",
        ix,
        fy + fh + 0.08,
        iw,
        c1,
        sec["caption_model"],
        CAP_PT,
        26,
        count="captions",
    )

    # right: results 1 ---------------------------------------------------------------------------------------
    rx = ax + aw + GAP
    rw = W - M - rx
    jx, jw = rx + PAD, rw - 2 * PAD
    ra = 7.3  # row a: marks + gauges
    rb = 7.9  # row b: FEMA map (+ the notes beside it); the rest goes to the power map
    hw = ra * P.aspect("hwm")
    gx = jx + hw + GAP
    gw = jx + jw - gx
    # James 12-02: the caption starts at the drawn figure's left edge, not the slot's (the figure is
    # centred in a slot wider than it)
    gwi = min(gw, ra * P.aspect("gauges"))
    gxi = gx + (gw - gwi) / 2
    ca = max(cap("caption_hwm", hw), cap("caption_gauges", gwi))
    fw = rb * P.aspect("fema")
    fx = jx + jw - fw
    cb = cap("caption_fema", fw)
    r1_h = HEAD + ra + 0.08 + ca + 0.3 + rb + 0.08 + cb + 0.2
    P.rect(rx, top, rw, r1_h, name="Panel results 1")
    P.heading("Heading results 1", jx, top + 0.15, jw, sec["results_1_heading"][0])
    ya = top + HEAD
    P.figure("hwm", jx, ya, hw, ra)
    P.text(
        "Caption hwm",
        jx,
        ya + ra + 0.08,
        hw,
        ca,
        sec["caption_hwm"],
        CAP_PT,
        26,
        count="captions",
    )
    P.figure("gauges", gx, ya, gw, ra)
    P.text(
        "Caption gauges",
        gxi,
        ya + ra + 0.08,
        gwi,
        ca,
        sec["caption_gauges"],
        CAP_PT,
        26,
        count="captions",
    )
    yb = ya + ra + 0.08 + ca + 0.3
    P.figure("fema", fx, yb, fw, rb)
    P.text(
        "Caption fema",
        fx,
        yb + rb + 0.08,
        fw,
        cb,
        sec["caption_fema"],
        CAP_PT,
        26,
        count="captions",
    )
    # James 12-01: spread the notes down their column (paragraph gaps fill the height)
    r1w, r1h, r1pt = fx - GAP - jx, rb + 0.08 + cb, 36
    n1 = len(sec["results_1"])
    gap1 = (r1h - 0.3 - meas(sec["results_1"], r1w, r1pt)) / max(n1 - 1, 1)
    sa1 = max(0.45, min(2.5, gap1 / (r1pt / 72)))
    P.text(
        "Results 1",
        jx,
        yb,
        r1w,
        r1h,
        sec["results_1"],
        r1pt,
        BODY_MIN,
        space_after=sa1,
        anchor=MSO_ANCHOR.MIDDLE,
        count="results",
    )

    # right: results 2 ---------------------------------------------------------------------------------------
    r2y = top + r1_h + GAP
    P.rect(rx, r2y, rw, bottom - r2y, name="Panel results 2")
    P.heading("Heading results 2", jx, r2y + 0.15, jw, sec["results_2_heading"][0])
    # James 12-01: no text bullets here; Figs 5 and 6 share the full width
    fy = r2y + HEAD
    c2 = 1.1
    for _ in range(3):  # caption height depends on the figure width, which depends on f
        f = bottom - 0.2 - c2 - 0.08 - fy
        pw_ = f * P.aspect("power")
        sw = jw - pw_ - GAP
        c2 = max(cap("caption_power", pw_), cap("caption_slr", sw))
    P.figure("power", jx, fy, pw_, f)
    P.text(
        "Caption power",
        jx,
        fy + f + 0.08,
        pw_,
        c2,
        sec["caption_power"],
        CAP_PT,
        26,
        count="captions",
    )
    sx = jx + pw_ + GAP
    P.figure("slr", sx, fy, sw, f)
    P.text(
        "Caption slr",
        sx,
        fy + f + 0.08,
        sw,
        c2,
        sec["caption_slr"],
        CAP_PT,
        26,
        count="captions",
    )
    return P


# --- render + check -------------------------------------------------------------------------------------
def render(pptx_path, boxes):
    outdir = pptx_path.parent
    cmd = [
        str(SOFFICE),
        f"-env:UserInstallation={LO_PROFILE}",
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(outdir),
        str(pptx_path),
    ]
    subprocess.run(cmd, check=True, timeout=600)
    pdf = pptx_path.with_suffix(".pdf")
    stem = outdir / (pptx_path.stem + "_preview")
    # Ghostscript, not poppler: it is the renderer that showed the missing glyphs (12-01)
    subprocess.run(
        [
            "gs",
            "-q",
            "-dNOPAUSE",
            "-dBATCH",
            "-sDEVICE=png16m",
            "-r50",
            f"-sOutputFile={stem}.png",
            str(pdf),
        ],
        check=True,
    )
    fonts = subprocess.run(
        [str(POPPLER / "pdffonts"), str(pdf)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    print(fonts)
    print(f"rendered {pdf.name} + {stem.name}.png")
    # every rendered word must lie inside a text box (tolerance 3 pt)
    html = subprocess.run(
        [str(POPPLER / "pdftotext"), "-bbox", str(pdf), "-"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    words = re.findall(
        r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>',
        html,
    )
    tol = 3.0
    rects = [(n, x * 72, y * 72, (x + w) * 72, (y + h) * 72) for n, x, y, w, h in boxes]
    bad = []
    for *box, t in words:
        x0, y0, x1, y1 = map(float, box)
        vt = max(tol, 0.2 * (y1 - y0))  # a glyph box reaches above the exact line pitch
        inside = any(
            rx0 - tol <= x0 and x1 <= rx1 + tol and ry0 - vt <= y0 and y1 <= ry1 + vt
            for _, rx0, ry0, rx1, ry1 in rects
        )
        if not inside:
            bad.append((t, round(x0 / 72, 2), round(y0 / 72, 2)))
    print(f"render check: {len(words)} words, {len(bad)} outside their text boxes")
    for b in bad[:40]:
        print("  OUTSIDE", b)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--render",
        action="store_true",
        help="PDF + PNG preview via LibreOffice, then a fit check",
    )
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    sec, values = read_text(TEXT)
    P = build(sec, values)
    out = Path(a.out)
    P.save(out)
    body = sum(v for k, v in P.words.items())
    print(f"wrote {out}")
    print(
        "body words:",
        body,
        dict(P.words),
        "(target ~500; title/authors/footnotes/references/credits not counted)",
    )
    if P.missing:
        print("PLACEHOLDERS unfilled (printed magenta):", ", ".join(sorted(P.missing)))
    shrunk = {k: v for k, v in P.sizes.items() if v[0] < v[1]}
    print(
        "text sizes (pt):",
        ", ".join(
            f"{k} {v[0]}" for k, v in P.sizes.items() if not k.startswith("Slot")
        ),
    )
    if shrunk:
        print(
            "shrunk to fit (proxy metrics):",
            ", ".join(f"{k} {v[1]}->{v[0]}" for k, v in shrunk.items()),
        )
    for w in P.warnings:
        print("WARNING:", w)
    if a.render:
        if not SOFFICE.exists() or not shutil.which(str(POPPLER / "pdftoppm")):
            sys.exit("no LibreOffice / poppler at the configured paths")
        render(out, P.boxes)


if __name__ == "__main__":
    main()
