from pathlib import Path

from django.conf import settings


def site(request):
    """
    Общие переменные для всех шаблонов:
    - local_fonts: есть ли static_dev/css/fonts.local.css (см. manage.py install_fonts);
      если нет — шрифты грузятся с Google Fonts, как в Laravel-версии;
    - current_url_name: имя текущего маршрута для подсветки пункта меню.
    """
    local_fonts = any(
        (Path(d) / "css" / "fonts.local.css").exists()
        for d in settings.STATICFILES_DIRS
        if not isinstance(d, (tuple, list))
    )
    match = getattr(request, "resolver_match", None)
    return {
        "local_fonts": local_fonts,
        "current_url_name": match.url_name if match else "",
    }
