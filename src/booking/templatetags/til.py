from django import template

from ..i18n import get_lang, tr

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, text):
    """Қолданылуы: {% t 'Қызмет' %} не {% t s.name %}."""
    return tr(text, get_lang(context.get('request')))


@register.simple_tag(takes_context=True)
def lang_code(context):
    """Ағымдағы тіл: {% lang_code as lang %}."""
    return get_lang(context.get('request'))

