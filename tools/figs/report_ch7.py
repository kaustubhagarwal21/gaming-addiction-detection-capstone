# -*- coding: utf-8 -*-
"""Flowcharts for Chapter 7 (Implementation) of the project report.

Draws the four core algorithms of Section 7.7 as flowcharts, in the style of the
Chapter 5 diagrams (tools/figs/report_ch5.py: same colours, fonts and arrow heads),
and saves each as a 200-dpi PNG exactly 15 cm wide, so the report places it at 1:1
scale and every label stays at 9 pt or larger:

  docs/figures/report/ch7_flow_workflow.png    one monitored session, phone to parent
  docs/figures/report/ch7_flow_behaviour.png   behaviour score of one session
  docs/figures/report/ch7_flow_chat.png        one chat line, and the session chat score
  docs/figures/report/ch7_flow_voice.png       voice channel, 10-second clip to score

Shapes: rounded terminals start and end a flow, rectangles are steps and diamonds are
decisions; the fill says where a step runs (orange: ChildApp, rust: backend, grey:
ParentApp). Thresholds and weights are read from backend/app.py, backend/
audio_features.py and render.yaml, so a changed default cannot leave a stale number in
a chart. Every chart is checked for text that overflows its shape or collides with
other text; problems are printed as WARN lines.

Run from the repository root:  python tools/figs/report_ch7.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import report_ch5 as c5                                  # noqa: E402  (style + primitives)
from matplotlib.patches import FancyBboxPatch, Polygon   # noqa: E402
import matplotlib.pyplot as plt                          # noqa: E402

ROOT, OUT = c5.ROOT, c5.OUT
CM, WIDTH, FS = c5.CM, c5.WIDTH, c5.FS
INK, NOTE, LINE = c5.INK, c5.NOTE, c5.LINE
PHONE, SERVER, PARENT = c5.PHONE, c5.SERVER, c5.EXTERNAL
lh = c5.lh


# ------------------------------------------------------------------ facts from code
def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


APP = _read('backend', 'app.py')


def env_default(name, src=APP):
    m = re.search(rf"_env_(?:float|int)\(\s*'{name}',\s*([0-9.]+)", src)
    if not m:
        raise SystemExit(f'report_ch7: default of {name} not found in backend/app.py')
    return m.group(1)


CHAT_ALERT_T = env_default('CHAT_ALERT_T')
CHAT_ALERT_HIGH_T = env_default('CHAT_ALERT_HIGH_T')
CHAT_STREAK_BAR = env_default('CHAT_STREAK_BAR')
CHAT_STREAK_N = env_default('CHAT_STREAK_N')
VOICE_RISK = dict(re.findall(r"'(\w+)':\s*([0-9.]+)",
                             re.search(r'^VOICE_RISK = \{([^}]*)\}', APP, re.M).group(1)))
VAD_CODE = re.search(r"os\.environ\.get\('VOICE_VAD_MIN_SPEECH',\s*'([0-9.]+)'\)",
                     _read('backend', 'audio_features.py')).group(1)
VAD_PROD = re.search(r"key: VOICE_VAD_MIN_SPEECH\s*\n\s*value:\s*\"([0-9.]+)\"",
                     _read('render.yaml')).group(1)
W_BEH, W_CHAT, W_VOICE = re.search(
    r"if b_present: components\.append\(\(([0-9.]+),.*?\n\s*if c_present: components\.append"
    r"\(\(([0-9.]+),.*?\n\s*if v_present: components\.append\(\(([0-9.]+),", APP, re.S).groups()

# ------------------------------------------------------------------ primitives
_SHAPED = []        # (text artist, shape, (cx, cy, w, h)) for the containment check


def canvas(h_cm):
    fig = plt.figure(figsize=(WIDTH * CM, h_cm * CM), dpi=200)
    fig.patch.set_facecolor('white')
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, h_cm)
    ax.axis('off')
    _SHAPED.clear()
    return fig, ax


class Node:
    """A drawn shape with its anchor points."""

    def __init__(self, cx, cy, w, h):
        self.cx, self.cy, self.w, self.h = cx, cy, w, h

    @property
    def top(self):
        return (self.cx, self.cy + self.h / 2)

    @property
    def bottom(self):
        return (self.cx, self.cy - self.h / 2)

    @property
    def left(self):
        return (self.cx - self.w / 2, self.cy)

    @property
    def right(self):
        return (self.cx + self.w / 2, self.cy)


def _text_block(ax, cx, cy, lines, shape, dims, bold_first=False, z=4):
    """Centred lines; a (text, 'note') tuple is set in italic secondary ink."""
    rows = []
    for k, ln in enumerate(lines):
        if isinstance(ln, tuple):
            rows.append((ln[0], 'normal', 'italic', NOTE))
        else:
            rows.append((ln, 'bold' if (bold_first and k == 0) else 'normal', 'normal', INK))
    h_line = lh(FS)
    y = cy + h_line * len(rows) / 2
    for txt, weight, style, color in rows:
        y -= h_line
        t = ax.text(cx, y + h_line / 2, txt, fontsize=FS, fontweight=weight,
                    fontstyle=style, color=color, ha='center', va='center', zorder=z)
        _SHAPED.append((t, shape, dims))


def step(ax, cx, cy, w, lines, style, h=None, bold_first=False, dashed=False):
    """Rectangle (slightly rounded): one processing step."""
    h = h or lh(FS) * len(lines) + 0.36
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                boxstyle='round,pad=0,rounding_size=0.06',
                                fc=style['fc'], ec=style['ec'], lw=1.1,
                                ls=(0, (4, 2.5)) if dashed else '-', zorder=2))
    _text_block(ax, cx, cy, lines, 'rect', (cx, cy, w, h), bold_first)
    return Node(cx, cy, w, h)


def terminal(ax, cx, cy, w, lines, style, h=None, bold_first=False):
    """Stadium shape: start or end of a flow."""
    h = h or lh(FS) * len(lines) + 0.34
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                boxstyle=f'round,pad=0,rounding_size={h / 2:.3f}',
                                fc='white', ec=style['ec'], lw=1.4, zorder=2))
    _text_block(ax, cx, cy, lines, 'stadium', (cx, cy, w, h), bold_first)
    return Node(cx, cy, w, h)


def decision(ax, cx, cy, w, h, lines, style):
    """Diamond: a yes/no question."""
    ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2),
                          (cx - w / 2, cy)], closed=True, fc='white', ec=style['ec'],
                         lw=1.2, zorder=2))
    _text_block(ax, cx, cy, lines, 'diamond', (cx, cy, w, h))
    return Node(cx, cy, w, h)


def flow(ax, *pts, end=True, ls='-'):
    c5.arrow(ax, pts, end=end, ls=ls)


def tag(ax, x, y, s, ha='center', va='center'):
    """Yes / No label on a decision exit."""
    return ax.text(x, y, s, fontsize=FS, ha=ha, va=va, color=INK, fontweight='bold',
                   zorder=6, bbox=dict(fc='white', ec='none', pad=0.5))


def note(ax, x, y, s, ha='center', va='center'):
    return ax.text(x, y, s, fontsize=FS, ha=ha, va=va, color=NOTE, fontstyle='italic',
                   zorder=6, bbox=dict(fc='white', ec='none', pad=0.5))


def legend(ax, x, y, items):
    """Small colour key: a list of (style, text), one per line, top-left at (x, y)."""
    for k, (style, text) in enumerate(items):
        yy = y - k * 0.52
        ax.add_patch(FancyBboxPatch((x, yy - 0.16), 0.42, 0.32,
                                    boxstyle='round,pad=0,rounding_size=0.04',
                                    fc=style['fc'], ec=style['ec'], lw=1.0, zorder=2))
        ax.text(x + 0.6, yy, text, fontsize=FS, ha='left', va='center', color=INK, zorder=4)


KEY = [(PHONE, 'ChildApp (phone)'), (SERVER, 'Backend (server)'), (PARENT, 'ParentApp')]


def check(fig, ax, name):
    """Warn about text outside its shape or colliding with other text."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    for t, shape, (cx, cy, w, h) in _SHAPED:
        bb = t.get_window_extent(r)
        (x0, y0), (x1, y1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        pad = 0.06
        if shape == 'diamond':
            ok = all(abs(x - cx) / (w / 2) + abs(y - cy) / (h / 2) <= 1.0
                     for x in (x0 - pad, x1 + pad) for y in (y0, y1))
        else:
            inset = h / 2 * 0.29 if shape == 'stadium' else 0.0
            ok = (x0 >= cx - w / 2 + inset + pad and x1 <= cx + w / 2 - inset - pad
                  and y0 >= cy - h / 2 and y1 <= cy + h / 2)
        if not ok:
            print(f'  WARN {name}: text leaves its {shape}: {t.get_text()!r}')
    texts = [t for t in ax.texts if t.get_text().strip()]
    boxes = [t.get_window_extent(r).expanded(1.0, 0.92) for t in texts]
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = boxes[i], boxes[j]
            if min(a.x1, b.x1) - max(a.x0, b.x0) > 2 and min(a.y1, b.y1) - max(a.y0, b.y0) > 2:
                print(f'  WARN {name}: text collision: {texts[i].get_text()!r} '
                      f'<> {texts[j].get_text()!r}')
    if min(round(t.get_fontsize(), 2) for t in ax.texts) < FS:
        print(f'  WARN {name}: text below {FS} pt')


def save(fig, ax, name):
    check(fig, ax, name)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f'ch7_flow_{name}.png')
    fig.savefig(path, dpi=200, facecolor='white')
    plt.close(fig)
    print('wrote', os.path.relpath(path, ROOT))


# ===================================================================== workflow
def fig_workflow():
    H = 19.4
    fig, ax = canvas(H)
    A, B, C = 2.75, 7.2, 12.5          # column centres
    EDGE_L, EDGE_R = 0.22, 14.93       # loop-back channels

    tick = terminal(ax, B, 18.75, 6.4, ['PassiveMonitorService tick',
                                          'every 5 s; 30 s when locked and idle'],
                    PHONE, bold_first=True)
    fg = step(ax, B, 17.35, 7.0, ['fg = app with the latest ACTIVITY_RESUMED',
                                  'event, read by ForegroundResolver'], PHONE)
    sess = decision(ax, B, 15.85, 3.7, 1.25, ['Session open?'], PHONE)
    flow(ax, tick.bottom, fg.top)
    flow(ax, fg.bottom, sess.top)

    # left branch: no session yet
    ga = decision(ax, A, 14.1, 4.8, 1.6, ['Unlocked and', 'fg is a game?'], PHONE)
    start = step(ax, A, 12.35, 4.7, ['POST /api/session/start;',
                                     'start GameMonitorService'], PHONE)
    flow(ax, sess.left, (A, sess.cy), ga.top)
    tag(ax, sess.left[0] - 0.42, sess.cy + 0.22, 'No')
    flow(ax, ga.bottom, start.top)
    tag(ax, A + 0.32, ga.bottom[1] - 0.22, 'Yes')

    # spine: a session is open
    tracked = decision(ax, B, 13.75, 4.7, 1.75, ['In the tracked', 'game, unlocked?'], PHONE)
    flow(ax, sess.bottom, tracked.top)
    tag(ax, B + 0.34, sess.bottom[1] - 0.24, 'Yes')

    # right branch: capture while the game is in front
    cap = step(ax, C, 13.75, 4.7, ['While the game is in front:', 'typed line → POST …/chat',
                                   'Vosk phrase → POST …/chat', '10 s of audio → POST …/voice'],
               PHONE, bold_first=True)
    score = step(ax, C, 11.55, 4.7, ['Score each line and clip on',
                                     'arrival; alert at once if a',
                                     'line crosses the alert bar'], SERVER)
    flow(ax, tracked.right, cap.left)
    tag(ax, tracked.right[0] + 0.32, tracked.cy + 0.25, 'Yes')
    flow(ax, cap.bottom, score.top)

    grace = decision(ax, B, 10.2, 5.6, 1.7, ['Another game, or', 'grace time over?'], PHONE)
    flow(ax, tracked.bottom, grace.top)
    tag(ax, B + 0.32, tracked.bottom[1] - 0.24, 'No')
    note(ax, C + 0.15, 9.7, 'grace time: 20 s, or 120 s while a\n'
                            'sign-in, store or browser screen\n'
                            'is in front; a locked screen\n'
                            'counts as away from the game')

    # loop-backs: left channel (no game / session started / still in grace)
    flow(ax, ga.left, (EDGE_L, ga.cy), end=False)
    tag(ax, ga.left[0] + 0.05, ga.cy - 0.42, 'No', ha='left')
    flow(ax, start.bottom, (A, 11.25), (EDGE_L, 11.25), end=False)
    flow(ax, grace.left, (EDGE_L, grace.cy), end=False)
    tag(ax, grace.left[0] - 0.36, grace.cy + 0.22, 'No')
    flow(ax, (EDGE_L, grace.cy), (EDGE_L, tick.cy), tick.left)
    note(ax, EDGE_L + 0.08, (tick.cy + fg.cy) / 2 - 0.05, 'next tick', ha='left')
    # right channel: after scoring, wait for the next tick
    flow(ax, score.right, (EDGE_R, score.cy), (EDGE_R, tick.cy), tick.right)

    # session end and scoring
    end = step(ax, B, 8.15, 4.6, ['POST /api/session/<sid>/end', 'with ended_seconds_ago'],
               PHONE)
    flow(ax, grace.bottom, end.top)
    tag(ax, B + 0.34, grace.bottom[1] - 0.24, 'Yes')
    fin = step(ax, B, 6.2, 6.6, ['_finalize_session_once(sid)',
                                 'store compute_behavioral_features(sid)',
                                 'p = run_prediction(sid)',
                                 'write the alert and healthy-day streak; commit'],
               SERVER, bold_first=True)
    flow(ax, end.bottom, fin.top)
    high = decision(ax, B, 4.2, 3.4, 1.2, ['Band is High?'], SERVER)
    flow(ax, fin.bottom, high.top)
    push = step(ax, C, 4.2, 4.6, ['Push the alert to every', 'guardian device (FCM)'],
                SERVER)
    flow(ax, high.right, push.left)
    tag(ax, high.right[0] + 0.32, high.cy + 0.22, 'Yes')
    parent = step(ax, B, 2.3, 6.6, ['ParentApp', 'polls /api/alerts every 25 s, shows',
                                    'pushes; the parent rates alerts'],
                  PARENT, bold_first=True)
    flow(ax, high.bottom, parent.top)
    tag(ax, B + 0.32, high.bottom[1] - 0.22, 'No')
    flow(ax, push.bottom, (C, parent.cy), parent.right)
    done = terminal(ax, B, 0.62, 3.2, ['Session done'], PARENT)
    flow(ax, parent.bottom, done.top)

    # independent of the tick: the heartbeat; and the colour key
    step(ax, A, 8.75, 4.3, ['Separately, every 3 min and', 'on any status-flag change:',
                            'POST /api/child/heartbeat'], PHONE, dashed=True)
    legend(ax, 0.45, 4.4, KEY)
    save(fig, ax, 'workflow')


# ===================================================================== behaviour
def fig_behaviour():
    H = 17.6
    fig, ax = canvas(H)
    X, R = 6.3, 12.4
    st = terminal(ax, X, 16.95, 6.6, ['run_prediction(sid, explain):', 'behaviour channel'],
                  SERVER, bold_first=True)
    zero = decision(ax, X, 15.25, 5.4, 1.7, ['Session ended', 'after 0 seconds?'], SERVER)
    flow(ax, st.bottom, zero.top)
    absent = terminal(ax, R, 15.25, 4.2, ['Behaviour absent:', 'no evidence, not "healthy"'],
                      SERVER)
    flow(ax, zero.right, absent.left)
    tag(ax, zero.right[0] + 0.3, zero.cy + 0.22, 'Yes')
    snap = step(ax, X, 12.95, 9.6, ['Latest snapshot from compute_behavioral_features(sid)',
                                    'history: up to 200 sessions in the 30 days before sid',
                                    'week: the sessions in history from the last 7 days'],
                SERVER, bold_first=True)
    flow(ax, zero.bottom, snap.top)
    tag(ax, X + 0.32, zero.bottom[1] - 0.24, 'No')
    feats = step(ax, X, 10.1, 9.6, ['The ten objective features',
                                    'daily play hours = earlier play today + this session',
                                    'sessions per day = (sessions in week + 1) / 7',
                                    'late-night ratio = share of starts 22:00–06:00',
                                    'binge sessions = sessions in week of 3 h or more',
                                    'rapid re-login = share of breaks under 15 min',
                                    ('+ weekly hours, days played, longest streak,', 'note'),
                                    ('mean duration and mean break', 'note')],
                 SERVER, bold_first=True)
    flow(ax, snap.bottom, feats.top)
    scale = step(ax, X, 7.4, 9.6, ['Scale the ten features with the fitted StandardScaler: x'], SERVER)
    flow(ax, feats.bottom, scale.top)
    proba = step(ax, X, 6.15, 9.6, ['The calibrated random forest (isotonic layer) gives',
                                    'the class probabilities p_low, p_some and p_high'],
                 SERVER)
    flow(ax, scale.bottom, proba.top)
    b = step(ax, X, 4.8, 9.6, ['b = 0.5 × p_some + 1.0 × p_high,  0 ≤ b ≤ 1'], SERVER)
    flow(ax, proba.bottom, b.top)
    expl = decision(ax, X, 3.4, 3.4, 1.2, ['explain?'], SERVER)
    flow(ax, b.bottom, expl.top)
    shap = step(ax, R, 2.2, 4.6, ['SHAP values φ of the raw', 'forest, as 0.5 × Some',
                                  '+ 1.0 × High; reasons = 4', 'features with largest |φ|,',
                                  'tagged raises or lowers'], SERVER)
    flow(ax, expl.right, (R, expl.cy), shap.top)
    tag(ax, expl.right[0] + 0.32, expl.cy + 0.22, 'Yes')
    ret = terminal(ax, X, 0.75, 6.4, ['Return b and reasons', f'fusion weight {W_BEH}'],
                   SERVER, bold_first=True)
    flow(ax, expl.bottom, ret.top)
    tag(ax, X + 0.32, expl.bottom[1] - 0.22, 'No')
    flow(ax, shap.bottom, (R, ret.cy), ret.right)
    save(fig, ax, 'behaviour')


# ===================================================================== chat
def fig_chat():
    H = 20.0
    fig, ax = canvas(H)
    X, R = 5.35, 11.9
    st = terminal(ax, X, 19.35, 5.4, ['save_chat(sid):', 'one uploaded line'], SERVER,
                  bold_first=True)
    valid = decision(ax, X, 17.75, 3.4, 1.3, ['Line valid?'], SERVER)
    flow(ax, st.bottom, valid.top)
    rej = terminal(ax, R, 17.75, 5.6, ['Reject the line', 'empty, over 2,000 characters,',
                                       'or an unknown source label'], SERVER,
                   bold_first=True)
    flow(ax, valid.right, rej.left)
    tag(ax, valid.right[0] + 0.3, valid.cy + 0.22, 'No')
    kw = step(ax, 2.95, 15.55, 5.5, ['Keyword score kw = min(0.2 × strong',
                                     '+ 0.1 × mild + 0.3 × phrases, 0.9)'], SERVER)
    ml = step(ax, 8.95, 15.55, 5.5, ['Model score ml = calibrated logistic',
                                     'regression on TF-IDF(clean_text)'], SERVER)
    flow(ax, valid.bottom, (X, 16.6), (kw.cx, 16.6), kw.top)
    flow(ax, (X, 16.6), (ml.cx, 16.6), ml.top)
    tag(ax, X + 0.34, valid.bottom[1] - 0.2, 'Yes')
    tox = step(ax, X, 13.85, 5.6, ['tox = 1 − (1 − kw)(1 − ml)   noisy-OR'], SERVER)
    flow(ax, kw.bottom, (kw.cx, 14.55), (X - 0.12, 14.55), (X - 0.12, tox.top[1]))
    flow(ax, ml.bottom, (ml.cx, 14.55), (X + 0.12, 14.55), (X + 0.12, tox.top[1]))
    dup = decision(ax, X, 12.3, 5.0, 1.6, ['Same text in sid', 'within 8 s?'], SERVER)
    flow(ax, tox.bottom, dup.top)
    dret = terminal(ax, R, 12.3, 4.2, ['Return "duplicate"'], SERVER)
    flow(ax, dup.right, dret.left)
    tag(ax, dup.right[0] + 0.3, dup.cy + 0.22, 'Yes')
    store = step(ax, X, 10.75, 6.6, ['Store (text, source, tox) in chat_messages'], SERVER)
    flow(ax, dup.bottom, store.top)
    tag(ax, X + 0.32, dup.bottom[1] - 0.22, 'No')

    a1 = decision(ax, X, 9.3, 6.0, 1.7, ['tox ≥ CHAT_ALERT_T', f'({CHAT_ALERT_T})?'], SERVER)
    flow(ax, store.bottom, a1.top)
    alert = step(ax, R, 9.3, 5.6, ['Toxicity alert: high if tox ≥ ' + CHAT_ALERT_HIGH_T + ',',
                                   'else medium; queue one gentle',
                                   '"language" nudge for the child'], SERVER)
    flow(ax, a1.right, alert.left)
    tag(ax, a1.right[0] + 0.3, a1.cy + 0.22, 'Yes')
    s1 = decision(ax, X, 6.95, 6.8, 1.7, ['tox ≥ CHAT_STREAK_BAR', f'({CHAT_STREAK_BAR})?'],
                  SERVER)
    flow(ax, a1.bottom, s1.top)
    tag(ax, X - 0.34, a1.bottom[1] - 0.2, 'No')
    flow(ax, alert.bottom, (R, 8.1), (X, 8.1))                 # rejoin the spine
    s2 = decision(ax, R, 5.55, 4.6, 1.5, [f'≥ {CHAT_STREAK_N} such lines', 'in sid?'], SERVER)
    flow(ax, s1.right, (R, s1.cy), s2.top)
    tag(ax, s1.right[0] + 0.3, s1.cy + 0.22, 'Yes')
    flow(ax, s2.left, (X, s2.cy))                              # No: rejoin the spine
    tag(ax, s2.left[0] - 0.3, s2.cy + 0.22, 'No')
    streak = step(ax, R, 3.95, 5.6, ['Insert the one toxicity_streak', 'alert of sid'], SERVER)
    flow(ax, s2.bottom, streak.top)
    tag(ax, R + 0.32, s2.bottom[1] - 0.2, 'Yes')
    flow(ax, streak.left, (X, streak.cy))                      # rejoin the spine
    late = decision(ax, X, 2.45, 4.4, 1.3, ['sid already', 'closed?'], SERVER)
    flow(ax, s1.bottom, late.top)
    tag(ax, X + 0.32, s1.bottom[1] - 0.2, 'No')
    rescore = step(ax, 1.75, 0.75, 3.1, ['Mark sid for a', 'late re-score'], SERVER)
    flow(ax, late.left, (rescore.cx, late.cy), rescore.top)
    tag(ax, late.left[0] - 0.3, late.cy + 0.22, 'Yes')
    done = terminal(ax, X, 0.75, 2.6, ['Line done'], SERVER)
    flow(ax, late.bottom, done.top)
    tag(ax, X + 0.32, late.bottom[1] - 0.2, 'No')
    flow(ax, rescore.right, done.left)

    # session chat channel (run_prediction): a separate small flow, bottom right
    sc = step(ax, R, 1.2, 5.8, ['run_prediction: c = max of the stored',
                                'tox of the typed lines of sid (not',
                                f'voice_stt); absent if none; weight {W_CHAT}'],
              SERVER, dashed=True)
    note(ax, R, sc.top[1] + 0.3, 'Session chat score')
    save(fig, ax, 'chat')


# ===================================================================== voice
def fig_voice():
    H = 20.2
    fig, ax = canvas(H)
    X, R = 6.2, 12.55
    st = terminal(ax, X, 19.55, 7.6, ['VoiceRecorderService: 16 kHz mono PCM,',
                                      'only while the tracked game is in front'],
                  PHONE, bold_first=True)
    vosk = step(ax, R, 17.85, 4.4, ['Each phrase Vosk finalises:', 'POST …/chat, voice_stt',
                                    ('scored like a typed line', 'note')], PHONE)
    wav = step(ax, X, 17.85, 6.2, ['Every 10 s: wrap the PCM as a WAV,',
                                   'POST …/voice (one upload at a time)'], PHONE)
    flow(ax, st.bottom, wav.top)
    flow(ax, (st.cx + st.w / 2 - 1.0, st.bottom[1]), (st.cx + st.w / 2 - 1.0, 18.85),
         (R, 18.85), vosk.top)
    big = decision(ax, X, 16.3, 4.0, 1.3, ['Upload over 2 MB?'], SERVER)
    flow(ax, wav.bottom, big.top)
    rej = terminal(ax, R, 16.3, 3.6, ['Reject the upload'], SERVER)
    flow(ax, big.right, rej.left)
    tag(ax, big.right[0] + 0.3, big.cy + 0.22, 'Yes')
    quiet = decision(ax, X, 14.45, 4.6, 1.5, ['RMS below the', 'silence floor?'], SERVER)
    flow(ax, big.bottom, quiet.top)
    tag(ax, X + 0.32, big.bottom[1] - 0.22, 'No')
    vad = step(ax, X, 12.5, 8.6, ['Gain-normalise; r = share of 30 ms frames that',
                                  'webrtcvad marks as speech; speech gate =',
                                  f'VOICE_VAD_MIN_SPEECH ({VAD_CODE}; {VAD_PROD} in production)'],
               SERVER)
    flow(ax, quiet.bottom, vad.top)
    tag(ax, X + 0.32, quiet.bottom[1] - 0.22, 'No')
    gate = decision(ax, X, 10.55, 4.6, 1.5, ['r below the', 'speech gate?'], SERVER)
    flow(ax, vad.bottom, gate.top)
    none = step(ax, R, 12.5, 4.0, ['Rejected clip:', 'capture_valid = 0,',
                                   'left out of the score', '(missing voice, not',
                                   'a neutral tone)'], SERVER)
    flow(ax, quiet.right, (R, quiet.cy), none.top)
    tag(ax, quiet.right[0] + 0.3, quiet.cy + 0.22, 'Yes')
    flow(ax, gate.right, (R - 0.9, gate.cy), (R - 0.9, none.bottom[1]))
    tag(ax, gate.right[0] + 0.3, gate.cy + 0.22, 'Yes')
    feats = step(ax, X, 8.55, 8.6, ['f = 36 acoustic features (MFCC, pitch, energy, spectrum)',
                                    "p = the voice model's probability of each emotion:",
                                    'angry, excited, frustrated and neutral'], SERVER)
    flow(ax, gate.bottom, feats.top)
    tag(ax, X + 0.32, gate.bottom[1] - 0.22, 'No')
    va = step(ax, X, 6.0, 8.6, ['words = up to 5 voice_stt lines of sid from the last 20 s',
                                'arousal = expected arousal under p',
                                'valence = weighted mean of tone valence (0.4),',
                                'word valence and −toxicity of the words',
                                'emotion = class nearest to (valence, arousal);',
                                'intensity = max(p)'], SERVER)
    flow(ax, feats.bottom, va.top)
    store = step(ax, X, 3.75, 8.6, ['Delete the WAV; store the clip: emotion,',
                                    'intensity, p and capture_valid'], SERVER)
    flow(ax, va.bottom, store.top)
    flow(ax, (R + 0.9, none.bottom[1]), (R + 0.9, store.cy), store.right)
    rescore = step(ax, X, 2.35, 8.6, ['Valid clips only: re-score sid, live at most',
                                      'every 8 s; closed sessions via the late re-score'],
                   SERVER)
    flow(ax, store.bottom, rescore.top)
    ret = terminal(ax, X, 0.8, 8.6, ['run_prediction: v = mean over valid',
                                     'clips of VOICE_RISK[emotion] × intensity',
                                     (f'fusion weight {W_VOICE}', 'note')],
                   SERVER, bold_first=True)
    flow(ax, rescore.bottom, ret.top)
    risk = ', '.join(f'{k} {VOICE_RISK[k]}' for k in ('angry', 'frustrated', 'excited',
                                                       'neutral'))
    note(ax, 12.85, 0.95, 'VOICE_RISK:\n' + risk.replace(', excited', ',\nexcited'))
    legend(ax, 11.0, 2.75, KEY[:2])
    save(fig, ax, 'voice')


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except AttributeError:
        pass
    print(f'facts: chat {CHAT_ALERT_T}/{CHAT_ALERT_HIGH_T}/{CHAT_STREAK_BAR}x{CHAT_STREAK_N}, '
          f'VAD {VAD_CODE} (prod {VAD_PROD}), weights {W_BEH}/{W_CHAT}/{W_VOICE}, '
          f'voice risk {VOICE_RISK}')
    fig_workflow()
    fig_behaviour()
    fig_chat()
    fig_voice()


if __name__ == '__main__':
    main()
