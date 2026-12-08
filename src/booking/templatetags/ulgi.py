"""Шаш үлгісінің сызбасы: сурет жоқ болса, ұзындық деңгейлерінен қарапайым SVG салынады."""
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from ..i18n import get_lang

register = template.Library()

HAIR = '#221d18'


def sketch_svg(top, side, beard):
    """Алдынан қараған адам: шапан (шебердің жамылғысы), мойын, бас, шаш, сақал."""
    h = 1 + top * 4.5                    # үстіндегі шаш қалыңдығы
    c = 21.6 - 1.33 * h                  # Безье бақылау нүктесі: шың ≈ 30 - h
    hair_line = 46 - top * 1.2 if top <= 2 else 44
    parts = ['<svg viewBox="0 0 120 120" class="sketch" aria-hidden="true">',
             '<circle cx="60" cy="60" r="56" fill="#f1e4cb"/>',
             '<clipPath id="cc"><circle cx="60" cy="60" r="56"/></clipPath>',
             '<g clip-path="url(#cc)">',
             '<path d="M14 124 Q18 98 46 93 L74 93 Q102 98 106 124 Z" fill="#8a2c1d"/>',
             '<path d="M50 93 L60 104 L70 93 Z" fill="#fffdf8" opacity=".9"/>',
             '<rect x="52" y="78" width="16" height="17" fill="#d9bfa3"/>']
    if side:
        rx, ry = 25 + side * 2.6, 30 + side * 1.2
        parts.append('<clipPath id="cs"><rect x="0" y="40" width="120" height="36"/></clipPath>')
        parts.append(f'<ellipse cx="60" cy="60" rx="{rx}" ry="{ry}" fill="{HAIR}" clip-path="url(#cs)"/>')
    parts.append('<ellipse cx="34.5" cy="63" rx="4" ry="7" fill="#d9bfa3"/>'
                 '<ellipse cx="85.5" cy="63" rx="4" ry="7" fill="#d9bfa3"/>'
                 '<ellipse cx="60" cy="60" rx="25" ry="30" fill="#e9d4bd"/>')
    parts.append(f'<path d="M34 56 C33 {c:.1f} 87 {c:.1f} 86 56 L82 50 Q60 {hair_line - 8:.0f} 38 50 Z" '
                 f'fill="{HAIR}"/>')
    if beard:
        b = beard * 2.4
        parts.append(f'<path d="M36 62 Q37 {84 + b:.1f} 60 {88 + b:.1f} Q83 {84 + b:.1f} 84 62 L80 64 '
                     f'Q78 80 60 80 Q42 80 40 64 Z" fill="{HAIR}"/>'
                     '<path d="M53 79 Q60 76 67 79" stroke="#e9d4bd" stroke-width="2.4" fill="none" '
                     'stroke-linecap="round"/>')
    parts.append('</g></svg>')
    return ''.join(parts)


@register.simple_tag
def sketch(style):
    return mark_safe(sketch_svg(style.top_level, style.side_level, style.beard_level))


@register.simple_tag(takes_context=True)
def style_text(context, style, field):
    """Атауы не сипаттамасы ағымдағы тілде; орысшасы бос болса, қазақшасы."""
    lang = get_lang(context.get('request'))
    value = getattr(style, f'{field}_ru', '') if lang == 'ru' else ''
    return format_html('{}', value or getattr(style, field))
