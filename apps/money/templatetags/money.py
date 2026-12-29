from django import template

from apps.money import MoneyError, format_aud, parse_money

register = template.Library()


@register.filter
def aud(value):
    """Show an amount as $1,234.50. Blank for None; unreadable values pass through."""
    if value is None:
        return ""
    try:
        return format_aud(parse_money(value))
    except MoneyError:
        return value
