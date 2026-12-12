from django import template

register = template.Library()


@register.filter
def lap_time(milliseconds):
    minutes, remaining = divmod(milliseconds, 60000)
    seconds, fraction = divmod(remaining, 1000)
    return f'{minutes}:{seconds:02d}.{fraction:03d}'
