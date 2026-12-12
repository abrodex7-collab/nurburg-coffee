from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def rub(value):
    """
    Формат цены как number_format($price, 0, ',', ' ') в PHP:
    1234.5 -> «1 235». Используется как {{ product.price|rub }} ₽
    """
    try:
        number = Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return value
    return f'{number:,}'.replace(',', ' ')
