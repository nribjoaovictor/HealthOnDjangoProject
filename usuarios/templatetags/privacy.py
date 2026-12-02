from django import template
register = template.Library()


@register.filter
def mask_document(value):
    digits = ''.join(c for c in str(value or '') if c.isdigit())
    if len(digits) == 11:
        return '***.***.***-' + digits[-2:]
    if len(digits) == 14:
        return '**.***.***/****-' + digits[-2:]
    return '***' if value else '—'
