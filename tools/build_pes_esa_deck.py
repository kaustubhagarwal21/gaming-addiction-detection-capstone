# -*- coding: utf-8 -*-
"""Build the Phase-3 End Semester Assessment deck ON THE DEPARTMENT'S TEMPLATE (docs/PES_ESA_DECK.pptx).

Template: docs/templates/ESA_Phase3_PPT-Template.pptx (13.333 x 7.5 in, white, 12 slides).
  - slide 1 (title: "UE23CS441A - Capstone Project Phase - 3 / SEMESTER - VII / END SEMESTER
    ASSESSMENT" and the Project Title / ID / Guide / Team box), slide 2 (Outline: the template's
    own list of the nine ESA sections, kept as it is) and slide 12 (Thank You) are KEPT and
    filled in;
  - slides 3-11 (one instruction slide per section) are removed properly (sldIdLst entry and
    presentation relationship), and the slide parts are renumbered;
  - every content slide is added on the template's BLANK layout (which carries the footer
    placeholder) and gets the template's own chrome deep-copied from template slide 3
    ("Abstract"): orange heading top-left (Calibri 40 pt bold, theme accent 2, left-aligned;
    shrunk only when it does not fit on one line left of the logo), grey project title
    top-left (Arial 12), PES logo top-right (same image part) and the grey names footer
    (placeholder idx 11, bottom centre).
Under the heading each slide states its takeaway first (bold, left-aligned with the heading),
then the body: black on white with orange accents, as in the Review 3 deck.

Slide text: docs/esa/NN_name.json (JSON lists of slide entries, merged and sorted by "order").
Order blocks: 100-199 Abstract, 200-299 Modules and Implementation Details, 300-399 Project
Demonstration, 400-499 Results and Discussion, 500-599 Depth of Understanding, 600-699
Applicability of Proposed Methodology in Other Domains, 700-799 Research Frontiers, 800-899
Documentation; a slide's "heading" must be its block's section title. An entry is either
  {"order": N, "use": "<id of a slide in docs/review3/*.json>", ...top-level overrides}
(the Review 3 slide is copied and every field given replaces its own; without a "heading"
override the block's section title is used), or a complete slide object in the Review 3 schema
with its own unique "id". The References pages are generated from
docs/review3/90_references.json (IEEE style, auto-paginated, after the last section: order 900+).
Every number is a {placeholder} filled by tools/project_numbers.fill(), so the deck cannot drift
from the data.

Kinds: the Review 3 renderers (bullets, table, pseudocode, steps, twocol, chart) and two more:
  image  {"image": repo-relative PNG/JPG (or a PDF, page "page", default 1),
          "side_bullets": [...], "image_side": "left"|"right", "side_title", "caption",
          "footer"}: the picture is scaled to fit the content area, as large as the side text
          allows (>= 16 pt if possible), with the side bullets beside it when given; its caption
          goes under it, or, beside a tall picture, at the foot of the side column;
  video  {"videos": [{"path": repo-relative .mp4, "label": short caption, "poster_at": s,
          "badge_y": share of the height}, ... at most 2], "side_bullets": [...], "image_side",
          "side_title", "footer"}: each video is embedded with python-pptx add_movie (video/mp4)
          behind a poster frame that ffmpeg cuts at 25 % of its duration (or at "poster_at"
          seconds), marked with a play symbol (in the middle, or centred at "badge_y" when the
          middle holds text, as on a title card), sized to keep its aspect ratio and labelled
          underneath with "Click to play" and its length.
          The slide gets PowerPoint's own Insert > Video timing: a click on a video plays it, a
          second click pauses it. A missing video fails a strict build (--preview draws a
          placeholder). "seconds" is the spoken time only; the timing report lists playback
          separately, and the notes get a line naming each video and its length.

Fitting: text is measured with the real TrueType fonts (Trebuchet MS, Consolas; Calibri for the
heading) and each block takes the largest size that fits between the takeaway and the footer
(body >= 14 pt, tables and code >= 11 pt). A slide that cannot fit at the minimum is reported.

Usage:
  python tools/build_pes_esa_deck.py               # strict: unknown or pending keys, missing media raise
  python tools/build_pes_esa_deck.py --preview     # pending keys render as [pending]; missing media drawn
  python tools/build_pes_esa_deck.py --src DIR --out FILE   # other slide files / output (e.g. a test)
Needs ffmpeg and ffprobe on PATH for video slides. Render with PowerPoint (Windows):
  & tools/render_pptx.ps1 -Pptx <absolute path to the deck> -OutDir <dir> -Width 1600
"""
import argparse
import copy
import glob
import io
import json
import math
import os
import re
import subprocess
import sys

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
TPL = os.path.join(DOCS, 'templates', 'ESA_Phase3_PPT-Template.pptx')
R3 = os.path.join(DOCS, 'review3')            # Review 3 slides ("use") and the references
OUT = os.path.join(DOCS, 'PES_ESA_DECK.pptx')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import project_numbers as PN  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('--preview', action='store_true',
                help="render not-yet-available numbers as '[pending]' and missing media as "
                     "placeholders instead of failing")
ap.add_argument('--src', default=os.path.join(DOCS, 'esa'),
                help='directory of NN_name.json slide files (default: docs/esa)')
ap.add_argument('--out', default=OUT, help='output .pptx (default: docs/PES_ESA_DECK.pptx)')
ARGS = ap.parse_args()
PENDING = '[pending]' if ARGS.preview else None
SRC = os.path.abspath(ARGS.src)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def F(s):
    """Fill {placeholders}; strict unless --preview (unknown keys always raise)."""
    return PN.fill(s, pending=PENDING)


# ---------------------------------------------------------------- facts
TITLE = 'AI-Driven Gaming Addiction Screening System'
PROJECT_ID = 'PW26_SAS-03'
GUIDE = 'Prof. Shridevi Sawant'
GUIDE_ROLE = 'Associate Professor of Practice'
TEAM = ['Kaustubh Agarwal (PES1UG23CS291)', 'Khushee P Kiran (PES1UG23CS303)',
        'Kanak Goyal (PES1UG23CS279)', 'Vidisha Murali (PES1UG23CS681)']
FOOT = 'Kaustubh_Khushee_Kanak_Vidisha'
PRESENTERS = ('Kaustubh', 'Khushee', 'Kanak', 'Vidisha')

# the ESA sections, in the template's order (its Outline slide lists exactly these + References)
SECTIONS = {1: 'Abstract', 2: 'Modules and Implementation Details', 3: 'Project Demonstration',
            4: 'Results and Discussion', 5: 'Depth of Understanding',
            6: 'Applicability of Proposed Methodology in Other Domains', 7: 'Research Frontiers',
            8: 'Documentation'}
REFS = 'References'

# ---------------------------------------------------------------- brand (template theme + Review 3 accents)
ORANGE = RGBColor(0xED, 0x7D, 0x31)   # theme accent2: the template's heading orange; bullets, frames
RUST = RGBColor(0xBD, 0x58, 0x2C)     # takeaway, table header, side titles (as in Review 3 and its figures)
BLACK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x5F, 0x5F, 0x5F)
DARK = RGBColor(0x5A, 0x2E, 0x0E)
LIGHT = RGBColor(0xFB, 0xF3, 0xEA)
CODEBG = RGBColor(0xF7, 0xF4, 0xEF)
PALE = RGBColor(0xEE, 0xC9, 0x9E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT, MONO, HFONT = 'Trebuchet MS', 'Consolas', 'Calibri'

# ---------------------------------------------------------------- geometry (inches)
SW = 13.333
HEAD_SIZES = (40, 36, 32, 30, 28, 26, 24)   # template heading 40 pt; smaller only if it must
HEAD_INS = 0.1               # the heading box's own left/right insets (91425 EMU)
LOGO_GAP = 0.04              # heading box ends this far left of the logo's box
X0 = 0.9667                  # body left edge: body text starts under the heading's first letter
X1 = 12.733                  # body right edge (0.6 in margin, as in Review 3)
BODY_W = X1 - X0
HEAD_TEXT_BOTTOM = 1.42      # a one-line 40 pt heading's descenders end here (measured in a render)
TAKE_Y = 1.45                # takeaway box top, just under the heading
REF_TOP = 1.56               # content top when a slide has no takeaway
FOOT_TOP = 6.95              # top of the names footer placeholder (its text sits at 7.10-7.23)
BOTTOM = 6.88                # nothing of ours goes below this
LH = 1.2                     # line pitch / font size used for measuring
INS, INS_V = 0.05, 0.03      # text-box insets
BUL = 0.3                    # bullet hanging indent
CM_LR, CM_TB = 0.07, 0.045   # table cell margins
SIDE_GAP = 0.35              # between a picture/video block and its side text
SIDE_MIN = 3.4               # narrowest side-text column tried
POSTER_AT = 0.25             # poster frame position, as a share of the video's duration

WARN = []
INFO = []                    # expected adjustments, reported but not warnings
VIDEOS = []                  # (slide number, path, seconds) for the timing report


def warn(msg):
    if msg not in WARN:
        WARN.append(msg)


def info(msg):
    if msg not in INFO:
        INFO.append(msg)


# ---------------------------------------------------------------- text measurement
_FONT_FILES = {
    (FONT, 0, 0): 'trebuc.ttf', (FONT, 1, 0): 'trebucbd.ttf',
    (FONT, 0, 1): 'trebucit.ttf', (FONT, 1, 1): 'trebucbi.ttf',
    (MONO, 0, 0): 'consola.ttf', (MONO, 1, 0): 'consolab.ttf',
    (MONO, 0, 1): 'consolai.ttf', (MONO, 1, 1): 'consolaz.ttf',
    (HFONT, 0, 0): 'calibri.ttf', (HFONT, 1, 0): 'calibrib.ttf',
    (HFONT, 0, 1): 'calibrii.ttf', (HFONT, 1, 1): 'calibriz.ttf',
}
_FC = {}


def _pil(font, bold, italic):
    key = (font, int(bool(bold)), int(bool(italic)))
    if key not in _FC:
        fname = _FONT_FILES.get(key, 'arial.ttf')
        try:
            _FC[key] = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts', fname), 200)
        except OSError:
            _FC[key] = None
    return _FC[key]


def text_w(t, size, bold=False, italic=False, font=FONT):
    """Width in inches of `t` set at `size` pt."""
    t = t.replace('\u200b', '')
    f = _pil(font, bold, italic)
    if f is None:   # no font file: conservative estimate
        return len(t) * size * (0.6 if font == MONO else 0.55) / 72
    return f.getlength(t) / 200 * size / 72


# a word plus its trailing space; a hyphen ends a token too, since PowerPoint may wrap after it
_TOK = re.compile(r'[^\s\u200b]+?(?:-(?=[A-Za-z])|[\s\u200b]+|$)')


def typo(s):
    """Display text only: a hyphen used as a minus sign ('[-0.002') becomes U+2212, which
    PowerPoint never separates from its number; ranges such as 'Feb-May' or '3-5' stay."""
    return re.sub(r'(?<![\w.)\]])-(?=\.?\d)', '\u2212', s)


WF = 1.025   # PowerPoint wraps a hair earlier than the fonts' nominal advances (seen in renders)


def n_lines(parts, size, width, font=FONT, italic=False):
    """Greedy word wrap of [(text, bold)] runs into `width` inches -> number of lines."""
    lines, cur = 1, 0.0
    for t, b in parts:
        lead = len(t) - len(t.lstrip(' '))
        if lead and cur > 0:     # the space that joins this run to the previous one
            cur += text_w(' ' * lead, size, b, italic, font) * WF
        for m in _TOK.finditer(t):
            tok = m.group(0)
            wb = text_w(tok.rstrip(), size, b, italic, font) * WF
            wf = text_w(tok, size, b, italic, font) * WF
            if cur > 0 and cur + wb > width:
                lines += 1
                cur = 0.0
            if wb > width:          # one over-long word: PowerPoint breaks it anywhere
                lines += int(wb // width)
                cur = wb % width + (wf - wb)
            else:
                cur += wf
    return lines


def prep(parts, size, width, font=FONT):
    """Let PowerPoint wrap identifiers wider than the column: zero-width space after _ / ."""
    def fix(m):
        w = m.group(0)
        if text_w(w, size, True, False, font) <= width:
            return w
        return re.sub(r'([_/.])(?=\w)', '\\1\u200b', w)
    return [(re.sub(r'\S+', fix, t), b) for t, b in parts]


def _md(s):
    """'**bold**' markup -> [(text, bold)]."""
    out, bold, buf, i = [], False, '', 0
    while i < len(s):
        if s.startswith('**', i):
            if buf:
                out.append((buf, bold))
            buf, bold, i = '', not bold, i + 2
        else:
            buf += s[i]
            i += 1
    if buf:
        out.append((buf, bold))
    return out


def P(text, size, color=BLACK, bold=False, italic=False, font=FONT, align=None, after=0.0,
      bullet=False, label=None, hang=0.0):
    parts = _md(typo(text))
    if bold:
        parts = [(t, True) for t, _ in parts]
    return dict(parts=parts, size=size, color=color, italic=italic, font=font, align=align,
                after=after, bullet=bullet, label=label, hang=hang)


def _text_width(pd, width):
    return width - (BUL if pd['bullet'] else 0) - pd['hang']


def p_height(pd, width):
    """Height (in) of one paragraph laid out in a text area `width` inches wide."""
    w = _text_width(pd, width)
    parts = prep(pd['parts'], pd['size'], w, pd['font'])
    return n_lines(parts, pd['size'], w, pd['font'], pd['italic']) * pd['size'] * LH / 72 + pd['after'] / 72


def ps_height(ps, box_w):
    """Height (in) of a text box `box_w` wide holding paragraphs `ps` (insets included)."""
    return sum(p_height(pd, box_w - 2 * INS) for pd in ps) + 2 * INS_V


# ---------------------------------------------------------------- drawing helpers
def _bullet(p, color=ORANGE):
    pPr = p._p.get_or_add_pPr()
    pPr.set('marL', str(Inches(BUL)))
    pPr.set('indent', str(-Inches(BUL)))
    for el in pPr.findall(qn('a:buNone')):
        pPr.remove(el)
    clr = etree.SubElement(pPr, qn('a:buClr'))
    etree.SubElement(clr, qn('a:srgbClr'), val=str(color))
    etree.SubElement(pPr, qn('a:buSzPct'), val='100000')
    etree.SubElement(pPr, qn('a:buFont'), typeface='Arial')
    etree.SubElement(pPr, qn('a:buChar'), char='\u25aa')


def _hang(p, hang):
    pPr = p._p.get_or_add_pPr()
    pPr.set('marL', str(Inches(hang)))
    pPr.set('indent', str(-Inches(hang)))
    tabs = etree.SubElement(pPr, qn('a:tabLst'))
    etree.SubElement(tabs, qn('a:tab'), pos=str(Inches(hang)), algn='l')


def _run(p, text, size, bold=False, italic=False, color=BLACK, font=FONT):
    r = p.add_run()
    r.text = text
    f = r.font
    f.size, f.bold, f.italic, f.name = Pt(size), bold, italic, font
    f.color.rgb = color
    return r


def _fill_para(p, pd, width):
    if pd['align'] is not None:
        p.alignment = pd['align']
    if pd['after']:
        p.space_after = Pt(pd['after'])
    if pd['bullet']:
        _bullet(p)
    if pd['hang']:
        _hang(p, pd['hang'])
    if pd['label'] is not None:
        _run(p, pd['label'] + '\t', pd['size'], False, pd['italic'], pd['color'], pd['font'])
    for t, b in prep(pd['parts'], pd['size'], _text_width(pd, width), pd['font']):
        _run(p, t, pd['size'], b, pd['italic'], pd['color'], pd['font'])


def add_text(s, x, y, w, h, ps, anchor=MSO_ANCHOR.TOP):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = Inches(INS)
    tf.margin_top = tf.margin_bottom = Inches(INS_V)
    tf.vertical_anchor = anchor
    for i, pd in enumerate(ps):
        _fill_para(tf.paragraphs[0] if i == 0 else tf.add_paragraph(), pd, w - 2 * INS)
    return box


def add_box(s, x, y, w, h, fill=LIGHT, line=ORANGE, lw=1.5, shape=MSO_SHAPE.ROUNDED_RECTANGLE, adj=0.05):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = adj
    if fill is None:
        b.fill.background()
    else:
        b.fill.solid()
        b.fill.fore_color.rgb = fill
    if line is None:
        b.line.fill.background()
    else:
        b.line.color.rgb = line
        b.line.width = Pt(lw)
    b.shadow.inherit = False
    return b


def fit(sizes, build, avail):
    """First (largest) size whose block fits `avail` inches; else the last, flagged."""
    for size in sizes:
        res = build(size)
        if res[0] <= avail + 1e-6:
            return size, res, True
    return sizes[-1], res, False


# ---------------------------------------------------------------- template surgery
prs = Presentation(TPL)
if abs(prs.slide_width - Inches(13.333)) > Inches(0.01) or len(prs.slides) != 12:
    raise SystemExit('template changed: expected 12 slides at 13.333 x 7.5 in')
T = list(prs.slides)
S_TITLE, S_OUTLINE, S_THANKS, S_CHROME = T[0], T[1], T[11], T[2]
BLANK = next(lay for lay in prs.slide_layouts if lay.name == 'BLANK')


def _find(slide, pred, what):
    for sh in slide.shapes:
        if pred(sh):
            return sh
    raise SystemExit(f'template changed: {what} not found')


def _txt(sh):
    return sh.text_frame.text.strip() if sh.has_text_frame else ''


_head = _find(S_CHROME, lambda sh: _txt(sh) == 'Abstract' and sh.is_placeholder, 'orange "Abstract" heading')
_logo = _find(S_CHROME, lambda sh: sh.shape_type == MSO_SHAPE_TYPE.PICTURE, 'PES logo')
_ptitle = _find(S_CHROME, lambda sh: _txt(sh) == 'Title of the Project', 'project-title box')
_foot = _find(S_CHROME, lambda sh: sh.is_placeholder and sh.placeholder_format.idx == 11, 'footer placeholder')
if not any(ph.placeholder_format.idx == 11 for ph in BLANK.placeholders):
    raise SystemExit('template changed: the BLANK layout has no footer placeholder (idx 11)')
CHROME = {}
for key, sh in (('heading', _head), ('logo', _logo), ('title', _ptitle), ('footer', _foot)):
    el = copy.deepcopy(sh._element)
    el[0].find(qn('p:cNvPr')).set('name', 'ESA chrome ' + key)
    CHROME[key] = el
LOGO_PART = S_CHROME.part.related_part(_logo._element.blip_rId)
EMU = 914400.0
HEAD_X = _head.left / EMU
HEAD_MID = (_head.top + _head.height / 2) / EMU          # the heading is anchored at its box's middle
LOGO_X, LOGO_BOTTOM = _logo.left / EMU, (_logo.top + _logo.height) / EMU
HEAD_W = LOGO_X - LOGO_GAP - HEAD_X                      # the template box ran under the logo
if abs(X0 + INS - (HEAD_X + HEAD_INS)) > 0.01:
    raise SystemExit('template changed: the heading moved; re-measure X0')

# Without a title placeholder on the BLANK layout, the copied heading would inherit the master's
# title style (Arial 14 black) wherever the slide does not say otherwise: spell out what the
# template's OBJECT layout gave it (Calibri, bold, accent 2, left, 90 % line pitch, middle).
for _rpr in list(CHROME['heading'].iter(qn('a:rPr'))) + list(CHROME['heading'].iter(qn('a:endParaRPr'))):
    _rpr.set('b', '1')
    for _tag in ('a:latin', 'a:ea', 'a:cs', 'a:sym'):
        for _old in _rpr.findall(qn(_tag)):
            _rpr.remove(_old)
    for _tag in ('a:latin', 'a:ea', 'a:cs'):
        etree.SubElement(_rpr, qn(_tag), typeface=HFONT)

# remove template slides 3-11: sldIdLst entry + the presentation's relationship to it
_lst = prs.slides._sldIdLst
for _sid in list(_lst)[2:11]:
    _rid = _sid.rId
    _lst.remove(_sid)
    prs.part.drop_rel(_rid)
prs.part.rename_slide_parts([sid.rId for sid in _lst])   # slide1..3, so new parts never collide


def _set_runs(el, text):
    """Put `text` in the first run of a copied shape and drop any other runs."""
    runs = list(el.iter(qn('a:r')))
    runs[0].find(qn('a:t')).text = text
    for r in runs[1:]:
        r.getparent().remove(r)


def _set_shape_text(slide, pred, text, what):
    _set_runs(_find(slide, pred, what)._element, text)


def _notes(s, presenter, text):
    tf = s.notes_slide.notes_text_frame
    if tf is None:
        warn('notes placeholder missing on a slide')
        return
    tf.text = f'[Presenter: {presenter}] ' + F(text)


def heading_size(heading):
    """Template size (40 pt) unless the heading would run under the logo; then the largest that fits."""
    avail = HEAD_W - 2 * HEAD_INS
    for z in HEAD_SIZES:
        if text_w(heading, z, True, False, HFONT) * WF <= avail:
            return z, True
    return HEAD_SIZES[-1], False


def chrome(heading, takeaway=None):
    """New slide on the BLANK layout with the template's chrome; returns (slide, content top)."""
    s = prs.slides.add_slide(BLANK)
    tree = s.shapes._spTree
    els = {}
    for key in ('heading', 'logo', 'title', 'footer'):
        els[key] = copy.deepcopy(CHROME[key])
        tree.append(els[key])
    els['logo'].find('.//' + qn('a:blip')).set(qn('r:embed'), s.part.relate_to(LOGO_PART, RT.IMAGE))
    _set_runs(els['title'], TITLE)
    _set_runs(els['footer'], FOOT)
    _set_runs(els['heading'], heading)
    els['heading'].find('.//' + qn('a:xfrm')).find(qn('a:ext')).set('cx', str(Inches(HEAD_W)))
    z, one_line = heading_size(heading)
    if z != HEAD_SIZES[0]:
        for rpr in list(els['heading'].iter(qn('a:rPr'))) + list(els['heading'].iter(qn('a:endParaRPr'))):
            rpr.set('sz', str(int(z * 100)))
        if one_line:   # by design: a long section title is set smaller, not wrapped
            info(f'heading set at {z} pt to stay on one line left of the logo: {heading}')
        else:
            warn(f'heading wraps to two lines even at {z} pt: {heading}')
    take_y = TAKE_Y
    if not one_line:   # a second line grows the centred heading downwards by half a line
        take_y += z * 1.22 * 0.9 / 72 / 2
    if not takeaway:
        return s, take_y + (REF_TOP - TAKE_Y)

    def build(zz):   # one line at the largest size that keeps it to one line (two only if it must)
        ps = [P(takeaway, zz, RUST, bold=True)]
        return ps_height(ps, BODY_W), ps
    size, (h, ps), ok = fit((17, 16, 15), build, 17 * LH / 72 + 2 * INS_V + 1e-3)
    if not ok:
        warn(f'takeaway wraps to two lines: {takeaway}')
    add_text(s, X0, take_y, BODY_W, h, ps)
    return s, take_y + h + 0.1


# ---------------------------------------------------------------- renderers (Review 3)
def _footer_ps(text, align=PP_ALIGN.LEFT):
    return [P(text, 14, DARK, italic=True, align=align)]


def r_bullets(s, sd, top):
    x, w = X0, BODY_W
    foot = F(sd['footer']) if sd.get('footer') else None
    fh = ps_height(_footer_ps(foot), w) if foot else 0.0

    def build(z):
        ps = []
        if sd.get('intro'):
            ps.append(P(F(sd['intro']), z, BLACK, after=z * 0.8))
        for b in sd['bullets']:
            sub = b.startswith('  ')
            ps.append(P(F(b.strip()), z - (2 if sub else 0), BLACK, after=z * 0.6, bullet=True))
        return ps_height(ps, w), ps
    size, (h, ps), ok = fit((20, 19, 18, 17, 16, 15, 14), build, BOTTOM - top - (fh + 0.1 if foot else 0))
    if not ok:
        warn(f"{sd['id']}: bullets overflow at {size} pt")
    add_text(s, x, top, w, h, ps)
    if foot:
        add_text(s, x, top + h + 0.1, w, fh, _footer_ps(foot))


def row_heights(rows, widths, size):
    out = []
    for r, row in enumerate(rows):
        best = 0.0
        for c, w in zip(row, widths):
            parts = _md(c)
            if r == 0:
                parts = [(t, True) for t, _ in parts]
            parts = prep(parts, size, w - 2 * CM_LR)
            best = max(best, n_lines(parts, size, w - 2 * CM_LR) * size * LH / 72)
        out.append(best + 2 * CM_TB)
    return out


def add_table(s, rows, x, y, widths, heights, size):
    shp = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y),
                             Inches(sum(widths)), Inches(sum(heights)))
    t = shp.table
    t.first_row, t.horz_banding = True, False
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    for i, h in enumerate(heights):
        t.rows[i].height = Inches(h)
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            cell = t.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(CM_LR)
            cell.margin_top = cell.margin_bottom = Inches(CM_TB)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE if r == 0 else MSO_ANCHOR.TOP
            tf = cell.text_frame
            tf.word_wrap = True
            todo = r > 0 and v.startswith('[') and v.endswith(']')   # row the team fills in by hand
            parts = _md(v)
            if r == 0:
                parts = [(tt, True) for tt, _ in parts]
            col = WHITE if r == 0 else (GREY if todo else BLACK)
            for tt, b in prep(parts, size, widths[c] - 2 * CM_LR):
                _run(tf.paragraphs[0], tt, size, b, todo, col)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RUST if r == 0 else (LIGHT if r % 2 == 0 else WHITE)
    return shp


def _pdf_page(rel, page, dpi=150):
    """One page of a PDF as an in-memory PNG (PyMuPDF), so the deck can show a document page
    without writing an image file; returns (stream, width/height) or None if PyMuPDF is absent."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        warn(f'PyMuPDF not installed: {rel} page {page} not shown (pip install pymupdf)')
        return None
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        raise SystemExit(f'side page missing: {rel}')
    with fitz.open(path) as doc:
        pix = doc[page - 1].get_pixmap(dpi=dpi)
        return io.BytesIO(pix.tobytes('png')), pix.width / pix.height


def r_table(s, sd, top):
    tb = sd['table']
    rows = [[typo(F(c)) for c in tb['header']]] + [[typo(F(c)) for c in row] for row in tb['rows']]
    x, bw = X0, BODY_W
    sp = sd.get('side_page')   # a document page (e.g. the IEEE draft's first page) left of the table
    page = _pdf_page(sp['pdf'], sp.get('page', 1)) if sp else None
    if page:
        png, ar = page
        cap = F(sp.get('caption') or '')
        pw = 3.6
        for _ in range(4):   # tallest page that leaves room for its caption above the footer
            cap_h = ps_height([P(cap, 12, GREY, italic=True)], pw) if cap else 0.0
            ph = BOTTOM - top - cap_h - 0.04
            if abs(ph * ar - pw) < 1e-3:
                break
            pw = ph * ar
        pic = s.shapes.add_picture(png, Inches(X0), Inches(top), Inches(pw), Inches(ph))
        pic.line.color.rgb = PALE
        pic.line.width = Pt(0.75)
        if cap:
            add_text(s, X0, top + ph + 0.04, pw, cap_h, [P(cap, 12, GREY, italic=True)])
        x = X0 + pw + 0.3
        bw = X1 - x
    widths = tb.get('col_widths_in') or [bw / len(rows[0])] * len(rows[0])
    k = bw / sum(widths)
    widths = [w * k for w in widths]
    y = top
    if sd.get('intro'):
        ips = [P(F(sd['intro']), 15, BLACK)]
        ih = ps_height(ips, bw)
        add_text(s, x, y, bw, ih, ips)
        y += ih + 0.06
    foot = F(sd['footer']) if sd.get('footer') else None
    fh = ps_height(_footer_ps(foot), bw) if foot else 0.0
    avail = BOTTOM - y - (fh + 0.08 if foot else 0)

    def build(z):
        hs = row_heights(rows, widths, z)
        return sum(hs), hs
    size, (th, hs), ok = fit((14, 13.5, 13, 12.5, 12, 11.5, 11), build, avail)
    if not ok:
        warn(f"{sd['id']}: table needs {th:.2f} in, has {avail:.2f} in at {size} pt")
    add_table(s, rows, x, y, widths, hs, size)
    if foot:
        add_text(s, x, y + th + 0.08, bw, fh, _footer_ps(foot))


_INLINE_COMMENT = re.compile(r'^(.*?\S)(\s{2,}#.*)$')


def r_pseudocode(s, sd, top):
    code = sd['code']
    title = F(code['title'])
    lines = [F(ln) for ln in code['lines']]
    H = BOTTOM - top
    pad = 0.12
    tps = [P(F(sd.get('side_title') or 'In plain words'), 16, RUST, bold=True)]
    cps = [P('Code: ' + F(sd['code_ref']), 11, GREY, italic=True)] if sd.get('code_ref') else []

    def code_need(z):
        maxw = max(text_w(ln, z, font=MONO) for ln in lines)
        pw = min(max(maxw + 2 * pad + 2 * INS + 0.06, 5.8), 7.7)
        inner = pw - 2 * pad - 2 * INS
        nl = sum(max(1, math.ceil(text_w(ln, z, font=MONO) / inner - 1e-9)) for ln in lines)
        th = n_lines([(title, True)], 14, inner) * 14 * LH / 72 + 5 / 72
        return th + nl * z * LH / 72 + 2 * INS_V + 0.16, pw

    def side_fit(pw, sizes):
        sw = X1 - (X0 + pw + 0.3)
        avail = H - ps_height(tps, sw) - 0.04 - (ps_height(cps, sw) + 0.08 if cps else 0)
        return fit(sizes, lambda z: (ps_height(
            [P(F(b), z, BLACK, after=z * 0.55, bullet=True) for b in sd.get('side_bullets', [])], sw), z), avail)

    # largest code size whose panel leaves the explanation room at >= 15 pt, else >= 14 pt
    choice = None
    for side_sizes in ((17, 16, 15), (17, 16, 15, 14)):
        for cs in (13, 12.5, 12, 11.5, 11):
            need, pw = code_need(cs)
            if need <= H and side_fit(pw, side_sizes)[2]:
                choice = cs, pw
                break
        if choice:
            break
    if choice is None:
        cs, (need, pw) = 11, code_need(11)
        warn(f"{sd['id']}: code + explanation do not fit at the minimum sizes")
    else:
        cs, pw = choice
    ph = min(H, code_need(cs)[0] + 0.1)     # panel hugs the code
    add_box(s, X0, top, pw, ph, fill=CODEBG, line=ORANGE, lw=1.5, shape=MSO_SHAPE.RECTANGLE)
    box = s.shapes.add_textbox(Inches(X0 + pad), Inches(top + 0.08), Inches(pw - 2 * pad), Inches(ph - 0.16))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = Inches(INS)
    tf.margin_top = tf.margin_bottom = Inches(INS_V)
    p = tf.paragraphs[0]
    p.space_after = Pt(5)
    _run(p, title, 14, True, False, RUST)
    for ln in lines:
        p = tf.add_paragraph()
        if ln.lstrip().startswith('#'):
            _run(p, ln, cs, False, True, GREY, MONO)
            continue
        m = _INLINE_COMMENT.match(ln)
        _run(p, m.group(1) if m else ln, cs, False, False, BLACK, MONO)
        if m:
            _run(p, m.group(2), cs, False, True, GREY, MONO)
    # right: plain-words explanation, then where it lives in the code
    sx = X0 + pw + 0.3
    sw = X1 - sx
    tht = ps_height(tps, sw)
    add_text(s, sx, top, sw, tht, tps)
    if cps:
        ch = ps_height(cps, sw)
        add_text(s, sx, BOTTOM - ch, sw, ch, cps)
    z, (h, _), ok = side_fit(pw, (17, 16, 15, 14))
    ps = [P(F(b), z, BLACK, after=z * 0.55, bullet=True) for b in sd.get('side_bullets', [])]
    add_text(s, sx, top + tht + 0.04, sw, h, ps)


def _badge(s, x, y, d, n):
    """Orange disc with a white step number."""
    bd = add_box(s, x, y, d, d, ORANGE, None, shape=MSO_SHAPE.OVAL)
    tf = bd.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf.paragraphs[0], str(n), 18 if d >= 0.48 else 16, True, False, WHITE)


def r_steps(s, sd, top):
    steps = sd['steps']
    if len(steps) >= 5:
        return r_flow(s, sd, top)
    n = len(steps)
    gap = 0.42
    bw = (BODY_W - gap * (n - 1)) / n
    inner = bw - 0.3
    foot = F(sd['footer']) if sd.get('footer') else None
    fh = ps_height(_footer_ps(foot, PP_ALIGN.CENTER), BODY_W) if foot else 0.0
    avail = BOTTOM - top - (fh + 0.14 if foot else 0)
    data = [(F(st['title']), F(st['body']), 'Result: ' + F(st['result'])) for st in steps]

    def build(z):
        ts, bs, rs = z
        hh = max(max(0.5, ps_height([P(t, ts, DARK, bold=True)], bw - 0.78)) for t, _, _ in data)
        bh = max(ps_height([P(b, bs, BLACK)], inner + 2 * INS) for _, b, _ in data)
        rh = max(ps_height([P(r, rs, RUST, bold=True)], inner - 0.1) for _, _, r in data) + 0.08
        return 0.1 + hh + 0.06 + bh + 0.14 + rh + 0.12, (hh, bh, rh)
    z, (need, (hh, bh, rh)), ok = fit(((18, 17, 15), (17, 16, 15), (16, 16, 15), (16, 15, 14), (15, 14, 14),
                                       (14, 14, 14)), build, avail)
    if not ok:
        warn(f"{sd['id']}: steps need {need:.2f} in, have {avail:.2f} in")
    ts, bs, rs = z
    box_h = min(avail, need + 0.15)
    for i, (t, b, r) in enumerate(data):
        x = X0 + (bw + gap) * i
        add_box(s, x, top, bw, box_h, LIGHT, ORANGE, 1.75, adj=0.06)
        _badge(s, x + 0.14, top + 0.1 + (hh - 0.44) / 2, 0.44, i + 1)
        add_text(s, x + 0.66, top + 0.1, bw - 0.78, hh, [P(t, ts, DARK, bold=True)], anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + 0.15 - INS, top + 0.1 + hh + 0.06, inner + 2 * INS, bh, [P(b, bs, BLACK)])
        ry = top + box_h - 0.1 - rh
        add_box(s, x + 0.08, ry, bw - 0.16, rh, WHITE, PALE, 0.75, MSO_SHAPE.RECTANGLE)
        add_text(s, x + 0.13, ry + 0.04, bw - 0.26, rh - 0.08, [P(r, rs, RUST, bold=True)], anchor=MSO_ANCHOR.MIDDLE)
        if i < n - 1:
            a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + bw + 0.06), Inches(top + box_h / 2 - 0.16),
                                   Inches(gap - 0.12), Inches(0.32))
            a.fill.solid()
            a.fill.fore_color.rgb = ORANGE
            a.line.fill.background()
    if foot:
        add_text(s, X0, top + box_h + 0.14, BODY_W, fh, _footer_ps(foot, PP_ALIGN.CENTER))


def r_flow(s, sd, top):
    """Five or more steps: one numbered row per step, read top to bottom."""
    steps = sd['steps']
    n = len(steps)
    foot = F(sd['footer']) if sd.get('footer') else None
    fh = ps_height(_footer_ps(foot, PP_ALIGN.CENTER), BODY_W) if foot else 0.0
    avail = BOTTOM - top - (fh + 0.12 if foot else 0)
    badge = 0.5
    rx = X0 + badge + 0.18
    rw = X1 - rx
    c1, c3 = 2.55, 3.35
    c2 = rw - c1 - c3 - 0.5
    gap = 0.12
    data = [(F(st['title']), F(st['body']), '\u2192 ' + F(st['result'])) for st in steps]

    def build(z):
        ts, bs, rs = z
        hs = []
        for t, b, r in data:
            hs.append(max(ps_height([P(t, ts, DARK, bold=True)], c1), ps_height([P(b, bs, BLACK)], c2),
                          ps_height([P(r, rs, RUST, bold=True)], c3), badge) + 0.12)
        return sum(hs) + gap * (n - 1), hs
    z, (need, hs), ok = fit(((17, 17, 16), (16, 16, 15), (16, 15, 15), (15, 15, 14), (15, 14, 14), (14, 14, 14)),
                            build, avail)
    if not ok:
        warn(f"{sd['id']}: flow needs {need:.2f} in, has {avail:.2f} in")
    ts, bs, rs = z
    y = top
    centres = []
    for i, ((t, b, r), h) in enumerate(zip(data, hs)):
        add_box(s, rx, y, rw, h, LIGHT, ORANGE, 1.25, adj=0.12)
        by = y + (h - badge) / 2
        centres.append((by, by + badge))
        _badge(s, X0, by, badge, i + 1)
        cx = rx + 0.15
        add_text(s, cx, y, c1, h, [P(t, ts, DARK, bold=True)], anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, cx + c1 + 0.1, y, c2, h, [P(b, bs, BLACK)], anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, cx + c1 + c2 + 0.2, y, c3, h, [P(r, rs, RUST, bold=True)], anchor=MSO_ANCHOR.MIDDLE)
        y += h + gap
    for (a0, a1), (b0, b1) in zip(centres, centres[1:]):   # thin spine joining the numbers
        add_box(s, X0 + badge / 2 - 0.02, a1, 0.04, b0 - a1, ORANGE, None, shape=MSO_SHAPE.RECTANGLE)
    if foot:
        add_text(s, X0, y - gap + 0.12, BODY_W, fh, _footer_ps(foot, PP_ALIGN.CENTER))


def r_twocol(s, sd, top):
    cols = sd['cols'][:2]
    gap = 0.3
    cw = (BODY_W - gap) / 2
    inner = cw - 0.36
    foot = F(sd['footer']) if sd.get('footer') else None
    fh = ps_height(_footer_ps(foot, PP_ALIGN.CENTER), BODY_W) if foot else 0.0
    avail = BOTTOM - top - (fh + 0.12 if foot else 0)

    def build(z):
        th = max(ps_height([P(F(c['title']), z + 1, RUST, bold=True)], inner) for c in cols)
        bh = max(ps_height([P(F(b), z, BLACK, after=z * 0.55, bullet=True) for b in c['bullets']], inner)
                 for c in cols)
        return 0.1 + th + 0.04 + bh + 0.1, (th, bh)
    z, (need, (th, bh)), ok = fit((18, 17, 16, 15, 14), build, avail)
    if not ok:
        warn(f"{sd['id']}: columns need {need:.2f} in, have {avail:.2f} in")
    box_h = min(avail, need + 0.12)
    for i, c in enumerate(cols):
        x = X0 + (cw + gap) * i
        add_box(s, x, top, cw, box_h, LIGHT, ORANGE, 1.75, adj=0.04)
        add_text(s, x + 0.18, top + 0.1, inner, th, [P(F(c['title']), z + 1, RUST, bold=True)])
        add_text(s, x + 0.18, top + 0.1 + th + 0.04, inner, bh,
                 [P(F(b), z, BLACK, after=z * 0.55, bullet=True) for b in c['bullets']])
    if foot:
        add_text(s, X0, top + box_h + 0.12, BODY_W, fh, _footer_ps(foot, PP_ALIGN.CENTER))


def r_chart(s, sd, top):
    ch = sd['chart']
    path = os.path.join(ROOT, ch['image'])
    if not os.path.exists(path):
        raise SystemExit(f"{sd['id']}: chart image missing: {ch['image']}")
    with Image.open(path) as im:
        ar = im.size[0] / im.size[1]
    cap = F(ch.get('caption') or '')
    foot = F(sd['footer']) if sd.get('footer') else None
    fps = [P(foot, 14, DARK, bold=True, italic=True)] if foot else []
    # Review 3's 7.4 in chart; narrower (0.1 in at a time) only if the side text cannot fit even at 14 pt
    # beside it: this template's body is 0.37 in narrower than Review 3's
    for w0 in [7.4 - 0.1 * k for k in range(26)]:
        w = w0
        for _ in range(4):   # widest image that leaves room for its caption above the footer
            cap_h = ps_height([P(cap, 12, GREY, italic=True)], w) if cap else 0.0
            maxh = BOTTOM - top - cap_h - 0.04
            if w / ar <= maxh + 1e-6:
                break
            w = maxh * ar
        sx = X0 + w + 0.35
        sw = X1 - sx
        fh = ps_height(fps, sw - 0.2) + 0.1 if foot else 0.0
        avail = BOTTOM - top - (fh + 0.15 if foot else 0)

        def side(z):
            ps = [P(F(b), z, BLACK, after=z * 0.6, bullet=True) for b in sd.get('side_bullets', [])]
            return ps_height(ps, sw), ps
        z, (bh, ps), ok = fit((18, 17, 16, 15, 14), side, avail)
        if ok:
            break
    if not ok:
        warn(f"{sd['id']}: chart side text needs {bh:.2f} in, has {avail:.2f} in")
    h = w / ar
    pic = s.shapes.add_picture(path, Inches(X0), Inches(top), Inches(w), Inches(h))
    pic.line.color.rgb = PALE
    pic.line.width = Pt(0.75)
    if cap:
        add_text(s, X0, top + h + 0.04, w, cap_h, [P(cap, 12, GREY, italic=True)])
    add_text(s, sx, top, sw, bh, ps)
    if foot:
        fy = top + bh + 0.15
        add_box(s, sx, fy, sw, fh, LIGHT, None, shape=MSO_SHAPE.RECTANGLE)
        add_box(s, sx, fy, 0.06, fh, ORANGE, None, shape=MSO_SHAPE.RECTANGLE)
        add_text(s, sx + 0.15, fy + 0.05, sw - 0.2, fh - 0.1, fps, anchor=MSO_ANCHOR.MIDDLE)


# ---------------------------------------------------------------- media: picture or video beside side text
def _side_layout(sd, sw, avail_h, sizes, cps=None):
    """Side column `sw` wide, at most `avail_h` tall: optional title, bullets, optional footer box,
    and optionally a picture's caption pinned to the column's bottom."""
    title = F(sd['side_title']) if sd.get('side_title') else None
    tps = [P(title, 17, RUST, bold=True)] if title else []
    th = ps_height(tps, sw) + 0.04 if title else 0.0
    foot = F(sd['footer']) if sd.get('footer') else None
    fps = [P(foot, 14, DARK, bold=True, italic=True)] if foot else []
    fh = ps_height(fps, sw - 0.2) + 0.1 if foot else 0.0
    ch = ps_height(cps, sw) if cps else 0.0
    avail = avail_h - th - (fh + 0.15 if foot else 0) - (ch + 0.12 if cps else 0)

    def side(z):
        ps = [P(F(b), z, BLACK, after=z * 0.6, bullet=True) for b in sd.get('side_bullets', [])]
        return ps_height(ps, sw), ps
    z, (bh, ps), ok = fit(sizes, side, avail)
    return ok, dict(z=z, tps=tps, th=th, ps=ps, bh=bh, fps=fps, fh=fh, cps=cps or [], ch=ch,
                    need=avail_h - avail + bh, avail=avail_h)


def _draw_side(s, x, top, sw, L):
    y = top
    if L['tps']:
        add_text(s, x, y, sw, L['th'] - 0.04, L['tps'])
        y += L['th']
    if L['ps']:
        add_text(s, x, y, sw, L['bh'], L['ps'])
        y += L['bh']
    if L['fps']:
        fy = y + 0.15
        add_box(s, x, fy, sw, L['fh'], LIGHT, None, shape=MSO_SHAPE.RECTANGLE)
        add_box(s, x, fy, 0.06, L['fh'], ORANGE, None, shape=MSO_SHAPE.RECTANGLE)
        add_text(s, x + 0.15, fy + 0.05, sw - 0.2, L['fh'] - 0.1, L['fps'], anchor=MSO_ANCHOR.MIDDLE)
    if L['cps']:
        add_text(s, x, top + L['avail'] - L['ch'], sw, L['ch'], L['cps'])


def _media_group(items, wm, hm, gap):
    """Items side by side, all one height, as large as fits `wm` x `hm` with each label under its
    item. An item is (aspect w/h, slot width for an item w wide, label height in a slot so wide):
    a slot may be wider than its item so the label stays on one line; slots are `gap` apart.
    Returns (h, item widths, slot widths, label height)."""
    def lay(h):
        ws = [h * ar for ar, _, _ in items]
        slots = [slot(w) for (_, slot, _), w in zip(items, ws)]
        return ws, slots, max(lab(sl) for (_, _, lab), sl in zip(items, slots))

    def ok(h):
        ws, slots, lh = lay(h)
        return sum(slots) + gap * (len(items) - 1) <= wm + 1e-6 and h + lh <= hm + 1e-6
    if ok(hm):
        h = hm
    else:   # largest height that fits (bisection; a narrower slot can wrap its label)
        lo, hi = 0.2, hm
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ok(mid) else (lo, mid)
        h = lo
    ws, slots, lh = lay(h)
    return h, ws, slots, lh


def _media_layout(sd, top, items, gap, cps=None):
    """Place a media block (one picture or up to two videos) and its side text.
    Without side text the block is centred and as large as the content area allows; with it the
    block gets the largest size that still leaves the side text room at >= 16 pt (else 15, 14).
    `cps`: a caption to pin to the bottom of the side column."""
    H = BOTTOM - top
    n = len(items)
    has_side = bool(sd.get('side_bullets') or sd.get('side_title'))
    if not has_side:
        foot = F(sd['footer']) if sd.get('footer') else None
        fps = _footer_ps(foot, PP_ALIGN.CENTER) if foot else []
        fh = ps_height(fps, BODY_W) if foot else 0.0
        h, ws, slots, lh = _media_group(items, BODY_W, H - (fh + 0.1 if foot else 0), gap)
        wg = sum(slots) + gap * (n - 1)
        return dict(x=X0 + (BODY_W - wg) / 2, h=h, ws=ws, slots=slots, lh=lh, side=None, fps=fps, fh=fh)
    right = sd.get('image_side', 'left') == 'right'
    best = None
    for sizes in ((18, 17, 16), (18, 17, 16, 15), (18, 17, 16, 15, 14)):
        wm = BODY_W - SIDE_GAP - SIDE_MIN
        while wm > 1.0:
            h, ws, slots, lh = _media_group(items, wm, H, gap)
            wg = sum(slots) + gap * (n - 1)
            sw = BODY_W - wg - SIDE_GAP
            ok, L = _side_layout(sd, sw, H, sizes, cps)
            best = (h, ws, slots, lh, wg, sw, L)
            if ok:
                break
            wm -= 0.1
        if ok:
            break
    h, ws, slots, lh, wg, sw, L = best
    if not ok:
        warn(f"{sd['id']}: side text needs {L['need']:.2f} in, has {H:.2f} in at {L['z']} pt")
    mx = X1 - wg if right else X0
    sx = X0 if right else X0 + wg + SIDE_GAP
    return dict(x=mx, h=h, ws=ws, slots=slots, lh=lh, side=(sx, sw, L), fps=[], fh=0.0)


def _media_finish(s, sd, top, lay):
    """Side text (or, without it, the footer line under the block)."""
    if lay['side']:
        sx, sw, L = lay['side']
        _draw_side(s, sx, top, sw, L)
    elif lay['fps']:
        add_text(s, X0, top + lay['h'] + lay['lh'] + 0.1, BODY_W, lay['fh'], lay['fps'])


def _missing(s, x, y, w, h, msg):
    """Preview only: a dashed frame where a missing picture or video will go."""
    b = add_box(s, x, y, w, h, CODEBG, GREY, 1.0, shape=MSO_SHAPE.RECTANGLE)
    b.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    tf = b.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf.paragraphs[0], msg, 12, False, True, GREY)


def _image_source(sd):
    """(file path or PNG stream, aspect w/h) for an image slide, or None if the file is missing."""
    rel = sd['image']
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        msg = f"{sd['id']}: image missing: {rel}"
        if PENDING is None:
            raise SystemExit(msg)
        warn(msg)
        return None
    if rel.lower().endswith('.pdf'):
        return _pdf_page(rel, sd.get('page', 1))
    with Image.open(path) as im:
        return path, im.size[0] / im.size[1]


def r_image(s, sd, top):
    src = _image_source(sd)
    ar = src[1] if src else 16 / 9
    cap = F(sd.get('caption') or '')
    has_side = bool(sd.get('side_bullets') or sd.get('side_title'))
    # beside a tall picture a caption under it would wrap and steal its height: pin it to the
    # foot of the side column instead (as pseudocode slides do with their code reference)
    side_cap = bool(cap) and has_side and ar < 1.25
    under = [P(cap, 12, GREY, italic=True, align=None if has_side else PP_ALIGN.CENTER)] if cap and not side_cap else []
    if under and not has_side:   # alone on the slide: the caption may be wider than the picture
        w1 = text_w(typo(cap), 12, italic=True) * WF + 2 * INS + 0.02

        def slot(w):
            return max(w, min(w1, BODY_W))
    else:
        def slot(w):
            return w
    items = [(ar, slot, lambda sl: ps_height(under, sl) + 0.04 if under else 0.0)]
    lay = _media_layout(sd, top, items, 0.0, [P(cap, 12, GREY, italic=True)] if side_cap else None)
    sl, w, h = lay['slots'][0], lay['ws'][0], lay['h']
    x = lay['x'] + (sl - w) / 2
    if src:
        pic = s.shapes.add_picture(src[0], Inches(x), Inches(top), Inches(w), Inches(h))
        pic.line.color.rgb = PALE
        pic.line.width = Pt(0.75)
        pic.name = 'ESA image ' + os.path.basename(sd['image'])
    else:
        _missing(s, x, top, w, h, f"image missing: {sd['image']}")
    if under:
        add_text(s, lay['x'], top + h + 0.04, sl, lay['lh'] - 0.04, under)
    _media_finish(s, sd, top, lay)


# ---------------------------------------------------------------- video
_VC = {}


def _run_tool(args, what):
    try:
        return subprocess.run(args, capture_output=True, check=True).stdout
    except FileNotFoundError:
        raise SystemExit(f'{args[0]} not found on PATH: needed for {what}')
    except subprocess.CalledProcessError as e:
        raise SystemExit(f'{args[0]} failed on {what}: {e.stderr.decode(errors="replace")[-300:]}')


def _play_badge(png, at_y=None):
    """Poster frame with a translucent round play mark, so it reads as a video: in the middle, or
    centred at `at_y` (a share of the height) when the middle holds text, as on a title card."""
    im = Image.open(io.BytesIO(png)).convert('RGBA')
    w, h = im.size
    d = min(w, h) * 0.24
    cx, cy = w / 2, h * (0.5 if at_y is None else min(max(float(at_y), 0.15), 0.85))
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    dr.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(0, 0, 0, 120),
               outline=(255, 255, 255, 230), width=max(2, int(d / 22)))
    dr.polygon([(cx - d * 0.15, cy - d * 0.22), (cx - d * 0.15, cy + d * 0.22), (cx + d * 0.24, cy)],
               fill=(255, 255, 255, 240))
    buf = io.BytesIO()
    Image.alpha_composite(im, ov).convert('RGB').save(buf, 'PNG')
    return buf.getvalue()


def _video_info(rel, at=None, badge_y=None):
    """{'path', 'dur' (s), 'poster' (PNG bytes), 'ar' (w/h)} for a repo-relative video, or None
    if the file is missing. The poster is the frame at `at` seconds (default 25 % in), with the
    play mark at height share `badge_y` (default: the middle)."""
    key = (rel, at, badge_y)
    if key not in _VC:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            _VC[key] = None
            return None
        what = f'the poster frame of {rel}'
        out = _run_tool(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                         '-of', 'default=noprint_wrappers=1:nokey=1', path], what)
        dur = float(out.decode().strip())
        t = dur * POSTER_AT if at is None else min(float(at), max(dur - 0.1, 0.0))
        png = _run_tool(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1',
                         '-f', 'image2pipe', '-c:v', 'png', '-'], what)
        if not png:
            raise SystemExit(f'ffmpeg returned no frame at {t:.1f} s of {rel}')
        with Image.open(io.BytesIO(png)) as im:   # ffmpeg has applied any rotation tag already
            ar = im.size[0] / im.size[1]
        _VC[key] = dict(path=path, dur=dur, poster=_play_badge(png, badge_y), ar=ar)
    return _VC[key]


def _mmss(sec):
    sec = int(round(sec))
    return f'{sec // 60}:{sec % 60:02d}'


# What PowerPoint itself writes for Insert > Video (seen by inserting one through its object model):
# an interactive sequence triggered by a click on the video, whose one effect toggles play / pause
# (preset 2, class "mediacall"), plus the video's media node. python-pptx writes only the media
# node, which gives hover controls but no click trigger.
_SEQ = ('<p:seq concurrent="1" nextAc="seek"><p:cTn id="{a}" restart="whenNotActive" fill="hold" '
        'evtFilter="cancelBubble" nodeType="interactiveSeq"><p:stCondLst><p:cond evt="onClick" delay="0">'
        '<p:tgtEl><p:spTgt spid="{sp}"/></p:tgtEl></p:cond></p:stCondLst><p:endSync evt="end" delay="0">'
        '<p:rtn val="all"/></p:endSync><p:childTnLst><p:par><p:cTn id="{b}" fill="hold"><p:stCondLst>'
        '<p:cond delay="0"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{c}" fill="hold"><p:stCondLst>'
        '<p:cond delay="0"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{d}" presetID="2" '
        'presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="clickEffect"><p:stCondLst>'
        '<p:cond delay="0"/></p:stCondLst><p:childTnLst><p:cmd type="call" cmd="togglePause"><p:cBhvr>'
        '<p:cTn id="{e}" dur="1" fill="hold"/><p:tgtEl><p:spTgt spid="{sp}"/></p:tgtEl></p:cBhvr></p:cmd>'
        '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
        '</p:childTnLst></p:cTn><p:nextCondLst><p:cond evt="onClick" delay="0"><p:tgtEl>'
        '<p:spTgt spid="{sp}"/></p:tgtEl></p:cond></p:nextCondLst></p:seq>')
_MEDIA = ('<p:video><p:cMediaNode vol="80000"><p:cTn id="{a}" fill="hold" display="0"><p:stCondLst>'
          '<p:cond delay="indefinite"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{sp}"/></p:tgtEl>'
          '</p:cMediaNode></p:video>')


def _click_to_play(s, spids):
    """Replace the slide's timing with PowerPoint's own for its videos: a click on one plays it,
    a second click pauses it."""
    sld = s._element
    for old in sld.findall(qn('p:timing')):
        sld.remove(old)
    ids = iter(range(2, 10000))
    seqs = ''.join(_SEQ.format(sp=sp, a=next(ids), b=next(ids), c=next(ids), d=next(ids), e=next(ids))
                   for sp in spids)
    media = ''.join(_MEDIA.format(sp=sp, a=next(ids)) for sp in spids)
    timing = etree.fromstring(
        '<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par>'
        '<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        f'{seqs}{media}</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    ext = sld.find(qn('p:extLst'))   # p:sld: cSld, clrMapOvr, transition, timing, extLst
    if ext is not None:
        ext.addprevious(timing)
    else:
        sld.append(timing)


def r_video(s, sd, top):
    vids = sd.get('videos') or []
    if not vids:
        raise SystemExit(f"{sd['id']}: a video slide needs \"videos\"")
    if len(vids) > 2:
        warn(f"{sd['id']}: {len(vids)} videos given, only the first 2 are shown")
        vids = vids[:2]
    gap, extra = 0.3, 1.0    # slots 0.3 in apart; a label may be up to 1 in wider than its video
    items, infos = [], []
    for v in vids:
        info = _video_info(v['path'], v.get('poster_at'), v.get('badge_y'))
        if info is None:
            msg = f"{sd['id']}: video missing: {v['path']}"
            if PENDING is None:
                raise SystemExit(msg)
            warn(msg)
        label = F(v.get('label') or os.path.basename(v['path']))
        meta = f"Click to play \u00b7 {_mmss(info['dur'])}" if info else 'video file not found yet'
        lps = [P(label, 14, DARK, bold=True, align=PP_ALIGN.CENTER),
               P(meta, 12, GREY, italic=True, align=PP_ALIGN.CENTER)]
        w1 = max(text_w(typo(label), 14, True), text_w(meta, 12, False, True)) * WF + 2 * INS + 0.02
        items.append((info['ar'] if info else 16 / 9,
                      (lambda w1: lambda w: max(w, min(w1, w + extra)))(w1),
                      (lambda ps: lambda sl: ps_height(ps, sl) + 0.06)(lps)))
        infos.append((v, info, lps))
    lay = _media_layout(sd, top, items, gap)
    x, h = lay['x'], lay['h']
    said, spids = [], []
    for i, ((v, info, lps), w, sl) in enumerate(zip(infos, lay['ws'], lay['slots'])):
        vx = x + (sl - w) / 2    # each video centred over its label
        if info:
            mv = s.shapes.add_movie(info['path'], Inches(vx), Inches(top), Inches(w), Inches(h),
                                    poster_frame_image=io.BytesIO(info['poster']), mime_type='video/mp4')
            mv.name = f"ESA video {i + 1} {os.path.basename(v['path'])}"
            mv.line.color.rgb = PALE
            mv.line.width = Pt(0.75)
            spids.append(mv.shape_id)
            VIDEOS.append((len(prs.slides) - 1, v['path'], info['dur']))   # Thank You moves to the end
            said.append(f"{F(v.get('label') or os.path.basename(v['path']))}, {_mmss(info['dur'])} "
                        f"({os.path.basename(v['path'])})")
        else:
            _missing(s, vx, top, w, h, f"video missing: {v['path']}")
        add_text(s, x, top + h + 0.06, sl, lay['lh'] - 0.06, lps)
        x += sl + gap
    if spids:
        _click_to_play(s, spids)
    _media_finish(s, sd, top, lay)
    if said:
        return ('VIDEO ON THIS SLIDE: ' + '; '.join(said) + '. Click a video to play it and click it again '
                'to pause; the playing time is not counted in this slide\'s time.')


RENDER = {'bullets': r_bullets, 'table': r_table, 'pseudocode': r_pseudocode, 'steps': r_steps,
          'twocol': r_twocol, 'chart': r_chart, 'image': r_image, 'video': r_video}


# ---------------------------------------------------------------- references (IEEE), auto-paginated
REF_HANG = 0.55


def ref_pages(refs, size, target=None):
    """Greedy pages of [n] entries; with `target`, break near that height to balance pages."""
    avail = BOTTOM - REF_TOP
    pages, cur, h = [], [], 2 * INS_V
    for i, r in enumerate(refs, 1):
        pd = P(r, size, BLACK, after=4, label=f'[{i}]', hang=REF_HANG)
        rh = p_height(pd, BODY_W - 2 * INS)
        limit = avail if target is None else min(avail, target + rh / 2)
        if cur and h + rh > limit:
            pages.append(cur)
            cur, h = [], 2 * INS_V
        cur.append(pd)
        h += rh
    if cur:
        pages.append(cur)
    return pages


def references():
    refs = [F(r) for r in json.load(open(os.path.join(R3, '90_references.json'), encoding='utf-8'))['references']]
    # The security tools were cited only by a Review-3 testing row that the ESA deck does not carry.
    refs = [r for r in refs if not any(k in r for k in ('Bandit', 'detect-secrets', 'MobSF'))]
    best = None
    for size in (12, 11.5, 11):
        pages = ref_pages(refs, size)
        if best is None or len(pages) < len(best[1]):
            best = (size, pages)
    size, pages = best
    total = sum(p_height(pd, BODY_W - 2 * INS) for page in pages for pd in page)
    balanced = ref_pages(refs, size, target=total / len(pages))
    if len(balanced) == len(pages):
        pages = balanced
    for k, page in enumerate(pages):
        s, top = chrome(REFS)
        add_text(s, X0, top, BODY_W, BOTTOM - top, page)
        _notes(s, 'Kaustubh', 'IEEE format. Do not read these out: point at the slide, say the full '
               'details are in the report, and move on.' if k == 0 else 'IEEE format, continued.')
    return len(pages), size


# ---------------------------------------------------------------- kept template slides
def fill_title_slide(s):
    lab = _find(s, lambda sh: _txt(sh).startswith('Project Title'), 'title-slide labels')
    body = lab.text_frame._txBody
    paras = body.findall(qn('a:p'))
    pPr0 = copy.deepcopy(paras[0].find(qn('a:pPr')))
    rPr0 = copy.deepcopy(paras[0].find(qn('a:r')).find(qn('a:rPr')))
    for p in paras:
        body.remove(p)
    labels = ['Project Title', 'Project ID', 'Project Guide', 'Project Team']
    values = [TITLE, PROJECT_ID, f'{GUIDE}, {GUIDE_ROLE}'] + TEAM
    top = 3.95                                   # under "END SEMESTER ASSESSMENT"
    for size in (24, 22, 20, 18):                # the template's 24 pt unless a value would wrap
        t1 = max(text_w(lbl, size) for lbl in labels) + 0.3
        t2 = t1 + text_w(':', size) + 0.3
        bw = t2 + max(text_w(v, size) for v in values) * WF + 0.25
        bh = len(values) * size * LH / 72 + 0.1
        if bw <= SW - 1.6 and top + bh <= 7.2:
            break
    rPr0.set('sz', str(size * 100))
    rows = list(zip(labels, values[:4])) + [('', m) for m in values[4:]]
    for label, value in rows:
        p = etree.SubElement(body, qn('a:p'))
        pPr = copy.deepcopy(pPr0)
        p.append(pPr)
        tabs = etree.Element(qn('a:tabLst'))
        for pos in (t1, t2):
            etree.SubElement(tabs, qn('a:tab'), pos=str(Inches(pos)), algn='l')
        nxt = [c for c in pPr if c.tag in (qn('a:defRPr'), qn('a:extLst'))]
        if nxt:
            nxt[0].addprevious(tabs)
        else:
            pPr.append(tabs)
        r = etree.SubElement(p, qn('a:r'))
        r.append(copy.deepcopy(rPr0))
        etree.SubElement(r, qn('a:t')).text = (f'{label}\t:\t' if label else '\t\t') + value
    lab.left, lab.top, lab.width, lab.height = Inches((SW - bw) / 2), Inches(top), Inches(bw), Inches(bh)
    _notes(s, 'Vidisha', f'Good morning. We are team {PROJECT_ID}, guided by {GUIDE}. Our project is the '
           f'{TITLE}. Each of us presents what we built: Kaustubh the models and validation; Khushee the '
           'ChildApp, capture and the demonstration; Kanak the backend, deployment and testing; and I the '
           'ParentApp, ethics and applicability.')


def fill_outline_slide(s):
    _set_shape_text(s, lambda sh: _txt(sh) == 'Title of the Project', TITLE, 'outline project title')
    _set_shape_text(s, lambda sh: sh.is_placeholder and sh.placeholder_format.idx == 11, FOOT, 'outline footer')
    box = _find(s, lambda sh: 'Abstract' in _txt(sh) and 'Documentation' in _txt(sh), 'outline list')
    items = [p.text.strip() for p in box.text_frame.paragraphs if p.text.strip()]
    if items != [SECTIONS[k] for k in sorted(SECTIONS)] + [REFS]:
        raise SystemExit(f'template changed: the outline lists {items}')
    _notes(s, 'Vidisha', "We follow the department's End Semester Assessment template in order: the abstract; "
           'the modules and how each is implemented; the demonstration; results and discussion; depth of '
           'understanding, meaning our ablations and design choices; how the method carries to other '
           'domains; research frontiers; the status of our documentation; and the references.')


def fill_thanks_slide(s):
    ty = _find(s, lambda sh: 'Thank' in _txt(sh), 'Thank You text')
    ty.left, ty.width = Inches((SW - 5.0) / 2), Inches(5.0)
    for p in ty.text_frame.paragraphs:
        p.alignment = PP_ALIGN.CENTER
    el = copy.deepcopy(CHROME['footer'])
    s.shapes._spTree.append(el)
    _set_runs(el, FOOT)
    _notes(s, 'Kanak', 'Thank the panel and invite questions; each of us answers for the modules we built.')


# ---------------------------------------------------------------- slide files
def _slide_list(path):
    data = json.load(open(path, encoding='utf-8'))
    return data if isinstance(data, list) else data['slides']


def load_review3():
    out = {}
    for f in sorted(glob.glob(os.path.join(R3, '*.json'))):
        if os.path.basename(f).startswith('90_'):
            continue
        for sd in _slide_list(f):
            out[sd['id']] = sd
    return out


def _bad(msg):
    """Contract violation: fatal in a strict build, a warning in --preview."""
    if PENDING is None:
        raise SystemExit(msg)
    warn(msg)


def load_slides():
    files = sorted(glob.glob(os.path.join(SRC, '[0-9][0-9]_*.json')))
    if not files:
        raise SystemExit(f'no slide files (NN_name.json) in {SRC}')
    r3 = load_review3()
    out = []
    for f in files:
        data = json.load(open(f, encoding='utf-8'))
        if isinstance(data, dict) and 'references' in data:
            warn(f'{os.path.basename(f)} ignored: the References come from docs/review3/90_references.json')
            continue
        for i, e in enumerate(data if isinstance(data, list) else data['slides']):
            where = f'{os.path.basename(f)}[{i}]'
            if 'use' in e:
                if e['use'] not in r3:
                    raise SystemExit(f"{where}: no slide with id {e['use']!r} in docs/review3")
                sd = copy.deepcopy(r3[e['use']])
                sd.update({k: copy.deepcopy(v) for k, v in e.items() if k != 'use'})
                if 'heading' not in e:
                    sd['heading'] = None   # the block's section title, below
            else:
                sd = copy.deepcopy(e)
            sd['_where'] = where
            for k in ('order', 'id', 'kind'):
                if k not in sd:
                    raise SystemExit(f'{where}: missing "{k}"')
            order = sd['order']
            if not isinstance(order, (int, float)) or not 100 <= order < 900:
                raise SystemExit(f'{where}: order {order!r} is outside 100-899 (900+ is the References)')
            section = SECTIONS[int(order) // 100]
            if sd.get('heading') is None:
                sd['heading'] = section
            elif sd['heading'] != section:
                _bad(f"{where} ({sd['id']}): heading {sd['heading']!r} is not the section title {section!r} "
                     f'of order block {int(order) // 100 * 100}')
            if sd['kind'] not in RENDER:
                raise SystemExit(f"{where} ({sd['id']}): unknown kind {sd['kind']!r}")
            if sd.get('presenter') not in PRESENTERS:
                _bad(f"{where} ({sd['id']}): presenter {sd.get('presenter')!r} is not one of {', '.join(PRESENTERS)}")
                sd['presenter'] = sd.get('presenter') or '?'
            if not isinstance(sd.get('seconds'), (int, float)):
                _bad(f"{where} ({sd['id']}): no \"seconds\"")
                sd['seconds'] = 0
            out.append(sd)
    ids = [sd['id'] for sd in out]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SystemExit(f"duplicate slide ids in {SRC}: {', '.join(dup)} (give each reuse its own \"id\")")
    orders = [sd['order'] for sd in out]
    for o in sorted({o for o in orders if orders.count(o) > 1}):
        warn(f'order {o} is used by more than one slide; they keep their file order')
    out.sort(key=lambda sd: sd['order'])
    have = {int(sd['order']) // 100 for sd in out}
    for k in sorted(SECTIONS):
        if k not in have:
            warn(f'section "{SECTIONS[k]}" (order {k * 100}-{k * 100 + 99}) has no slides')
    return out


def check_geometry():
    n = len(prs.slides)
    for i, s in enumerate(prs.slides, 1):
        if i in (1, 2, n):
            continue
        for sh in s.shapes:
            if sh.name.startswith('ESA chrome') or sh.is_placeholder:
                continue
            x, top = sh.left / EMU, sh.top / EMU
            right, bot = x + sh.width / EMU, top + sh.height / EMU
            if bot > FOOT_TOP:
                warn(f'slide {i}: {sh.name} reaches {bot:.2f} in (footer at {FOOT_TOP})')
            if top < HEAD_TEXT_BOTTOM:
                warn(f'slide {i}: {sh.name} starts at {top:.2f} in, inside the heading')
            if right > LOGO_X and top < LOGO_BOTTOM:
                warn(f'slide {i}: {sh.name} runs under the logo')
            if x < 0.05 or right > SW - 0.05:
                warn(f'slide {i}: {sh.name} leaves the slide ({x:.2f}-{right:.2f} in)')


def main():
    slides = load_slides()
    fill_title_slide(S_TITLE)
    fill_outline_slide(S_OUTLINE)
    fill_thanks_slide(S_THANKS)
    for sd in slides:
        try:
            s, top = chrome(F(sd['heading']), F(sd['subheading']) if sd.get('subheading') else None)
            extra = RENDER[sd['kind']](s, sd, top)
            notes = sd.get('notes', '')
            _notes(s, sd['presenter'], notes + ('\n\n' + extra if extra else ''))
        except (KeyError, ValueError) as e:
            raise SystemExit(f"{sd['id']} ({sd['_where']}): {e}")
    n_ref, ref_size = references()
    # Thank You last
    lst = prs.slides._sldIdLst
    ty = next(sid for sid in lst if prs.part.related_part(sid.rId) is S_THANKS.part)
    lst.remove(ty)
    lst.append(ty)
    prs.part.rename_slide_parts([sid.rId for sid in lst])
    check_geometry()
    prs.save(ARGS.out)

    print(f'wrote {ARGS.out}  ({len(prs.slides)} slides; {len(slides)} content + {n_ref} references '
          f'at {ref_size} pt + title, outline, thank-you){"  [PREVIEW]" if PENDING else ""}')
    tot = {}
    for sd in slides:
        a = tot.setdefault(sd['presenter'], [0, 0, 0, 0])
        a[0] += sd['seconds']
        a[1] += 1
        if not sd.get('skip_if_short'):
            a[2] += sd['seconds']
            a[3] += 1
    for who, (sec, n, sec_ns, n_ns) in sorted(tot.items(), key=lambda kv: -kv[1][0]):
        print(f'  {who:9s} {sec:5d} s ({n} slides)   non-skippable {sec_ns:5d} s ({n_ns})')
    total = sum(a[0] for a in tot.values())
    print(f"  {'total':9s} {total:5d} s = {total / 60:.1f} min   non-skippable "
          f"{sum(a[2] for a in tot.values()):5d} s   (spoken; target 20-22 min)")
    secs = {}
    for sd in slides:
        secs.setdefault(SECTIONS[int(sd['order']) // 100], []).append(sd['seconds'])
    print('  by section: ' + ' | '.join(f'{k} {sum(v)} s ({len(v)})' for k, v in secs.items()))
    for no, rel, dur in VIDEOS:
        print(f'  video on slide {no}: {rel}  {_mmss(dur)} (playback, not in the spoken total)')
    if not 1200 <= total <= 1320:
        warn(f'spoken total {total / 60:.1f} min is outside the 20-22 min target')
    for m in INFO:
        print('note:', m)
    for w in WARN:
        print('WARNING:', w)


if __name__ == '__main__':
    main()
