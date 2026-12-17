#!/usr/bin/env python3
# coding=utf-8
"""
Generate the AutoPyTranslator brand assets: icon, README banner and social preview.
    pip install uharfbuzz fonttools cairosvg pillow
    python assets/make_assets.py
Developer tool (Python 3 only, not part of the installed package). It writes SVG files (all text is converted
to outlines with HarfBuzz, so they look identical everywhere without any font installed) plus PNG / ICO exports.
Fonts (SIL Open Font License) are downloaded once from the Google Fonts repository into
``~/.cache/autopytranslator-assets``: Inter, JetBrains Mono, Noto Sans Arabic, Cairo.
"""
from os.path import join, relpath, dirname, expanduser, abspath, exists
from uharfbuzz import Buffer, shape, Face, Blob, Font as HbFont
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.svgPathPen import SVGPathPen
from os import makedirs
from sys import exit

try:
    from urllib.request import urlretrieve
except:
    from urllib import urlretrieve

HERE = dirname(abspath(__file__))
CACHE = join(expanduser('~'), '.cache', 'autopytranslator-assets')
RAW = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
FONT_FILES = {
    'Inter': 'inter/Inter%5Bopsz%2Cwght%5D.ttf',
    'JetBrainsMono': 'jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf',
    'NotoSansArabic': 'notosansarabic/NotoSansArabic%5Bwdth%2Cwght%5D.ttf',
    'Cairo': 'cairo/Cairo%5Bslnt%2Cwght%5D.ttf',
}
# ----- palette ---------------------------------------------------------------------------------------------
NAVY = '#1B2559'
YELLOW = '#FFD43B'
AMBER = '#FFB000'
INK = '#E8ECFF'
MUTED = '#8F98C4'
GREEN = '#34D399'


def font_path(name):
    path = join(CACHE, name + '.ttf')
    if not exists(path):
        makedirs(CACHE, exist_ok=True)
        print('downloading font', name)
        urlretrieve(RAW + FONT_FILES[name], path)
    return path


class Font(object):
    """
    A (variable) font that turns text into SVG outline paths.
    """

    def __init__(self, name, **variations):
        self.face = Face(Blob.from_file_path(font_path(name)))
        self.font = HbFont(self.face)
        if variations:
            self.font.set_variations(variations)
        self.upem = self.face.upem

    def layout(self, text, size, tracking=0.0):
        buf = Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        shape(self.font, buf, {'kern': True, 'liga': True})
        scale, x, items = size / float(self.upem), 0.0, []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            items.append((info.codepoint, x + pos.x_offset * scale, pos.y_offset * scale))
            x += pos.x_advance * scale + tracking
        return items, x - tracking, scale

    def width(self, text, size, tracking=0.0):
        return self.layout(text, size, tracking)[1]

    def _draw(self, items, scale, x, y):
        pen = SVGPathPen(None, ntos=lambda v: ('%.2f' % v).rstrip('0').rstrip('.'))
        for gid, gx, gy in items:
            self.font.draw_glyph_with_pen(gid, TransformPen(pen, (scale, 0, 0, -scale, x + gx, y - gy)))
        return pen.getCommands()

    def path(self, text, size, x, y, anchor='start', tracking=0.0):
        """
        Outline of text with its baseline at y; anchor is start, middle or end.
        """
        items, width, scale = self.layout(text, size, tracking)
        x -= {'start': 0, 'middle': width / 2.0, 'end': width}[anchor]
        return self._draw(items, scale, x, y)

    def centered(self, text, size, cx, cy):
        """
        Outline of text whose *ink* is centred on (cx, cy).
        """
        items, _width, scale = self.layout(text, size)
        xs, ys = [], []
        for gid, gx, gy in items:
            ext = self.font.get_glyph_extents(gid)
            if ext is None or (ext.width == 0 and ext.height == 0):
                continue
            xs += [gx + ext.x_bearing * scale, gx + (ext.x_bearing + ext.width) * scale]
            ys += [gy + ext.y_bearing * scale, gy + (ext.y_bearing + ext.height) * scale]
        x0 = cx - (min(xs) + max(xs)) / 2.0
        baseline = cy + (min(ys) + max(ys)) / 2.0
        return self._draw(items, scale, x0, baseline)


INTER = lambda w, o=14: Font('Inter', wght=w, opsz=o)  # noqa: E731
DISPLAY = lambda w: Font('Inter', wght=w, opsz=32)  # noqa: E731
MONO = lambda w=500: Font('JetBrainsMono', wght=w)  # noqa: E731
ARABIC = lambda w=700: Font('NotoSansArabic', wght=w, wdth=100)  # noqa: E731


# ----- shapes ----------------------------------------------------------------------------------------------
def bubble(x, y, w, h, r, tail):
    """
    Speech bubble: a rounded rectangle with a tail at the bottom-left ('bl') or bottom-right ('br').
    """
    tw, th = 46, 56  # tail width and height
    d = 'M%g %g H%g A%g %g 0 0 1 %g %g V%g A%g %g 0 0 1 %g %g' % (
        x + r, y, x + w - r, r, r, x + w, y + r, y + h - r, r, r, x + w - r, y + h)
    if tail == 'br':  # the bottom edge runs right to left: tail first, then the rest of the edge
        d += ' L%g %g L%g %g H%g' % (x + w - r * 0.3, y + h + th, x + w - r - tw, y + h, x + r)
    else:
        d += ' H%g L%g %g L%g %g' % (x + r + tw, x + r * 0.3, y + h + th, x + r, y + h)
    return d + ' A%g %g 0 0 1 %g %g V%g A%g %g 0 0 1 %g %g Z' % (r, r, x, y + h - r, y + r, r, r, x + r, y)


def icon_group(prefix, with_background=True):
    """
    The 512 x 512 icon as SVG markup (defs included); ids are prefixed so several icons can share a file.
    """
    p = prefix
    arabic = ARABIC(800)
    latin = DISPLAY(800)
    back = bubble(70, 78, 252, 176, 56, 'bl')
    front = bubble(190, 196, 252, 176, 56, 'br')
    glyph_a = latin.centered('A', 150, 70 + 126, 78 + 88)
    glyph_ain = Font('Cairo', wght=900).centered('\u0639', 168, 190 + 126, 196 + 88)
    bg = ''
    if with_background:
        bg = ('<rect width="512" height="512" rx="116" fill="url(#%(p)sbg)"/>'
              '<rect width="512" height="512" rx="116" fill="url(#%(p)sglow)"/>'
              '<rect width="512" height="512" rx="116" fill="url(#%(p)sshade)"/>'
              '<rect x="1.5" y="1.5" width="509" height="509" rx="114.5" fill="none" stroke="#fff" '
              'stroke-opacity=".22" stroke-width="3"/>') % {'p': p}
    return '''
  <defs>
    <linearGradient id="%(p)sbg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#3B82F6"/><stop offset=".55" stop-color="#6366F1"/>
      <stop offset="1" stop-color="#7C3AED"/>
    </linearGradient>
    <radialGradient id="%(p)sglow" cx=".22" cy=".12" r=".75">
      <stop offset="0" stop-color="#fff" stop-opacity=".34"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="%(p)sshade" cx=".85" cy=".95" r=".7">
      <stop offset="0" stop-color="#1E1B4B" stop-opacity=".5"/><stop offset="1" stop-color="#1E1B4B" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="%(p)syellow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFE066"/><stop offset="1" stop-color="%(amber)s"/>
    </linearGradient>
    <linearGradient id="%(p)swhite" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#DCE6FF"/>
    </linearGradient>
  </defs>
  %(bg)s
  <g stroke-linejoin="round">
    <path d="%(back)s" fill="#0B1030" fill-opacity=".16" transform="translate(0 12)"/>
    <path d="%(back)s" fill="url(#%(p)swhite)" stroke="url(#%(p)swhite)" stroke-width="6"/>
    <path d="%(front)s" fill="#0B1030" fill-opacity=".22" transform="translate(0 12)"/>
    <path d="%(front)s" fill="url(#%(p)syellow)" stroke="url(#%(p)syellow)" stroke-width="6"/>
  </g>
  <path d="%(a)s" fill="%(navy)s"/>
  <path d="%(ain)s" fill="%(navy)s"/>
''' % {'p': p, 'bg': bg, 'back': back, 'front': front, 'a': glyph_a, 'ain': glyph_ain, 'navy': NAVY,
       'amber': AMBER}


def icon_svg(with_background=True):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" '
            'aria-label="AutoPyTranslator icon">%s</svg>\n' % icon_group('i', with_background))


# ----- banner ----------------------------------------------------------------------------------------------
def backdrop(w, h):
    """
    Dark gradient background with glows, a dot grid and faint multilingual glyphs.
    """
    glyphs = [('A', 'Inter', 640, 1180, 70, 140, .07), ('\u0639', 'Cairo', 900, 880, 420, 190, .06),
              ('\u0416', 'Inter', 700, 420, 440, 120, .05), ('\u03a9', 'Inter', 700, 1480, 150, 130, .06),
              ('\u00df', 'Inter', 700, 640, 120, 100, .05), ('\u0628', 'Cairo', 900, 1330, 430, 150, .05),
              ('\u00f1', 'Inter', 700, 150, 450, 110, .05), ('\u00e9', 'Inter', 700, 1010, 80, 90, .05)]
    marks = []
    for char, name, weight, x, y, size, alpha in glyphs:
        if x > w or y > h:
            continue
        font = Font(name, wght=weight, opsz=32) if name == 'Inter' else Font(name, wght=weight)
        marks.append('<path d="%s" fill="#9DB4FF" fill-opacity="%s"/>' % (font.centered(char, size, x, y), alpha))
    return '''
  <defs>
    <linearGradient id="bgmain" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#070B1A"/><stop offset="1" stop-color="#121A3F"/>
    </linearGradient>
    <radialGradient id="glowA" cx="%(ax)s" cy="%(ay)s" r="%(ar)s" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#3B82F6" stop-opacity=".42"/><stop offset="1" stop-color="#3B82F6" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowB" cx="%(bx)s" cy="%(by)s" r="%(br)s" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#7C3AED" stop-opacity=".40"/><stop offset="1" stop-color="#7C3AED" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dots" width="34" height="34" patternUnits="userSpaceOnUse">
      <circle cx="3" cy="3" r="1.5" fill="#9DB4FF" fill-opacity=".16"/>
    </pattern>
  </defs>
  <rect width="%(w)s" height="%(h)s" fill="url(#bgmain)"/>
  <rect width="%(w)s" height="%(h)s" fill="url(#glowA)"/>
  <rect width="%(w)s" height="%(h)s" fill="url(#glowB)"/>
  <rect width="%(w)s" height="%(h)s" fill="url(#dots)"/>
  %(marks)s
''' % {'w': w, 'h': h, 'marks': '\n  '.join(marks), 'ax': w * .16, 'ay': h * .35, 'ar': h * 1.25,
       'bx': w * .92, 'by': h * .95, 'br': h * 1.2}


def title_paths(x, y, size, anchor='start'):
    """
    'AutoPyTranslator' with the 'Py' highlighted. Returns (markup, width).
    """
    font = DISPLAY(800)
    parts = [('Auto', 'url(#white)'), ('Py', 'url(#gold)'), ('Translator', 'url(#white)')]
    tracking = -size * 0.02
    widths = [font.width(t, size, tracking) for t, _ in parts]
    gap = tracking
    total = sum(widths) + gap * 2
    cursor = x - {'start': 0, 'middle': total / 2.0, 'end': total}[anchor]
    out = []
    for (text, fill), width in zip(parts, widths):
        out.append('<path d="%s" fill="%s"/>' % (font.path(text, size, cursor, y, tracking=tracking), fill))
        cursor += width + gap
    return '\n  '.join(out), total


TEXT_DEFS = '''
  <defs>
    <linearGradient id="white" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#C9D6FF"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFE45C"/><stop offset="1" stop-color="#FFB000"/>
    </linearGradient>
  </defs>'''


def chips(x, y, labels, anchor='start', size=17, gap=12, pad=18):
    """
    A row of pill badges; returns (markup, total width).
    """
    font = INTER(600)
    dot = 20
    boxes = []
    for label, color in labels:
        width = font.width(label, size) + pad * 2 + dot - 6
        boxes.append((label, color, width))
    total = sum(b[2] for b in boxes) + gap * (len(boxes) - 1)
    cursor = x - {'start': 0, 'middle': total / 2.0, 'end': total}[anchor]
    out = []
    for label, color, width in boxes:
        out.append('<rect x="%g" y="%g" width="%g" height="40" rx="20" fill="#fff" fill-opacity=".07" '
                   'stroke="#fff" stroke-opacity=".18"/>' % (cursor, y, width))
        out.append('<circle cx="%g" cy="%g" r="5" fill="%s"/>' % (cursor + pad, y + 20, color))
        out.append('<path d="%s" fill="%s"/>' % (font.path(label, size, cursor + pad + dot - 6, y + 26), INK))
        cursor += width + gap
    return '\n  '.join(out), total


PROVIDERS = [('deep_translator', '#34D399'), ('AgentRouter', '#FFD43B'), ('OpenRouter', '#60A5FA'),
             ('Gemini', '#A78BFA'), ('Ollama', '#F472B6')]


def terminal(x, y, w, h):
    """
    A terminal window showing a command and the resulting catalog.
    """
    mono, mono_b, small = MONO(500), MONO(700), INTER(500)
    arabic = ARABIC(600)
    s = []
    s.append('<g transform="translate(%g %g)">' % (x, y))
    s.append('<rect width="%g" height="%g" rx="18" fill="#080D26" fill-opacity=".92" stroke="#fff" '
             'stroke-opacity=".14"/>' % (w, h))
    s.append('<path d="M18 0 H%g A18 18 0 0 1 %g 18 V44 H0 V18 A18 18 0 0 1 18 0 Z" fill="#fff" fill-opacity=".05"/>'
             % (w - 18, w))
    for i, c in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        s.append('<circle cx="%g" cy="22" r="6.5" fill="%s"/>' % (26 + i * 22, c))
    s.append('<path d="%s" fill="%s"/>' % (small.path('autopytranslator', 14, w / 2.0, 27, 'middle'), MUTED))
    px, size = 26, 15.5
    s.append('<path d="%s" fill="%s"/>' % (mono_b.path('$', size, px, 84), GREEN))
    s.append('<path d="%s" fill="#fff"/>' % mono.path('autopytranslator translate app/ --to ar,fr', size, px + 19, 84))
    s.append('<path d="%s" fill="#fff"/>' % mono.path('-p agentrouter -m gpt-5', size, px + 19, 110))
    for i, name in enumerate(('ar', 'fr')):
        yy = 150 + i * 28
        s.append('<path d="M%g %g l5.5 5.5 l11 -12" fill="none" stroke="%s" stroke-width="2.6" stroke-linecap="round" '
                 'stroke-linejoin="round"/>' % (px, yy - 3, GREEN))
        s.append('<path d="%s" fill="#B8F5DD"/>' % mono.path('languages/%s.json' % name, 14.5, px + 28, yy + 2))
        s.append('<path d="%s" fill="%s"/>' % (small.path('12 strings', 13.5, w - 26, yy + 2, 'end'), MUTED))
    s.append('<rect x="%g" y="206" width="%g" height="1" fill="#fff" fill-opacity=".1"/>' % (px, w - 2 * px))
    s.append('<path d="%s" fill="%s"/>' % (small.path('languages/ar.json', 13, px, 236), MUTED))
    rows = (('"Welcome back"', '\u0645\u0631\u062d\u0628\u0627 \u0628\u0639\u0648\u062f\u062a\u0643'),
            ('"Save the file"', '\u0627\u062d\u0641\u0638 \u0627\u0644\u0645\u0644\u0641'),
            ('"Settings"', '\u0627\u0644\u0625\u0639\u062f\u0627\u062f\u0627\u062a'))
    for i, (english, translated) in enumerate(rows):
        yy = 276 + i * 36
        s.append('<path d="%s" fill="#9DC1FF"/>' % mono.path(english, 15, px, yy))
        s.append('<path d="%s" fill="%s"/>' % (INTER(500).path('\u2192', 15, px + 196, yy), MUTED))
        s.append('<path d="%s" fill="%s"/>' % (arabic.path(translated, 21, w - px, yy + 1, 'end'), YELLOW))
    s.append('</g>')
    return '\n  '.join(s)


def banner_svg(w=1600, h=500):
    title, title_w = title_paths(330, 215, 84)
    tag1 = INTER(500, 20).path('Translate Python apps and projects automatically,', 27, 332, 270)
    tag2 = INTER(500, 20).path('with the provider and model of your choice.', 27, 332, 308)
    chip_markup, chip_width = chips(332, 350, PROVIDERS, size=15.5, gap=9, pad=14)
    assert 332 + chip_width < 1030, 'provider chips would run under the terminal window'
    badge_font = INTER(700)
    badge_text = 'Python 2.7 \u2192 3.14'
    bw = badge_font.width(badge_text, 17) + 36
    badge = ('<rect x="332" y="410" width="%g" height="38" rx="19" fill="none" stroke="%s" stroke-width="1.6"/>'
             '<path d="%s" fill="%s"/>' % (bw, YELLOW, badge_font.path(badge_text, 17, 332 + 18, 435), YELLOW))
    lic = INTER(600).path('MIT \u00b7 open source', 17, 332 + bw + 20, 435)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %(w)d %(h)d" width="%(w)d" height="%(h)d" role="img" '
            'aria-label="AutoPyTranslator - translate Python apps automatically, with the provider of your choice">'
            '%(bg)s%(defs)s\n  <g transform="translate(70 %(iy)g) scale(.5)">%(icon)s</g>\n  %(title)s\n'
            '  <path d="%(t1)s" fill="#C7D2FE"/>\n  <path d="%(t2)s" fill="#C7D2FE"/>\n  %(chips)s\n  %(badge)s\n'
            '  <path d="%(lic)s" fill="%(muted)s"/>\n  %(term)s\n</svg>\n') % {
        'w': w, 'h': h, 'bg': backdrop(w, h), 'defs': TEXT_DEFS, 'iy': (h - 256) / 2.0, 'icon': icon_group('b'),
        'title': title, 't1': tag1, 't2': tag2, 'chips': chip_markup, 'badge': badge, 'lic': lic, 'muted': MUTED,
        'term': terminal(1050, 58, 490, 384)}


def social_svg(w=1280, h=640):
    cx = w / 2.0
    title, _ = title_paths(cx, 392, 104, 'middle')
    tag1 = INTER(500, 20).path('Translate Python apps and projects automatically,', 30, cx, 460, 'middle')
    tag2 = INTER(500, 20).path('with the provider and model of your choice.', 30, cx, 502, 'middle')
    chip_markup, _ = chips(cx, 540, PROVIDERS, 'middle', 17)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %(w)d %(h)d" width="%(w)d" height="%(h)d" role="img" '
            'aria-label="AutoPyTranslator">%(bg)s%(defs)s\n  <g transform="translate(%(ix)g 40) scale(.44)">%(icon)s</g>\n'
            '  %(title)s\n  <path d="%(t1)s" fill="#C7D2FE"/>\n  <path d="%(t2)s" fill="#C7D2FE"/>\n  %(chips)s\n'
            '</svg>\n') % {'w': w, 'h': h, 'bg': backdrop(w, h), 'defs': TEXT_DEFS, 'ix': cx - 256 * .44,
                           'icon': icon_group('s'), 'title': title, 't1': tag1, 't2': tag2, 'chips': chip_markup}


def write(name, text):
    path = join(HERE, name)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)
    print('wrote', relpath(path, dirname(HERE)))
    return path


def main():
    from cairosvg import svg2png
    from PIL.Image import open

    icon = write('icon.svg', icon_svg())
    write('icon-transparent.svg', icon_svg(with_background=False))
    banner = write('banner.svg', banner_svg())
    social = write('social-preview.svg', social_svg())
    for size in (16, 24, 32, 48, 64, 128, 180, 192, 256, 512, 1024):
        svg2png(url=icon, write_to=join(HERE, 'icon-%d.png' % size), output_width=size, output_height=size)
    open(join(HERE, 'icon-256.png')).save(
        join(HERE, 'icon.ico'), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    svg2png(url=banner, write_to=join(HERE, 'banner.png'), output_width=1600, output_height=500)
    svg2png(url=banner, write_to=join(HERE, 'banner@2x.png'), output_width=3200, output_height=1000)
    svg2png(url=social, write_to=join(HERE, 'social-preview.png'), output_width=1280, output_height=640)
    print('done')


if __name__ == '__main__':
    exit(main())
