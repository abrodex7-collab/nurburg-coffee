"""SVG-капча для отзывов (перенос ReviewController::captchaSvg из Laravel)."""
import secrets
from html import escape

ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
SESSION_KEY = 'reviews_captcha'


def _rand(low, high):
    """Случайное целое в диапазоне [low, high] (аналог random_int в PHP)."""
    return low + secrets.randbelow(high - low + 1)


def make_code(length=6):
    return ''.join(secrets.choice(ALPHABET) for _ in range(length))


def render_svg(code):
    """Простая SVG-капча с шумом и небольшими поворотами символов."""
    w, h = 190, 52
    bg, fg, noise = '#121212', '#fdb913', '#e10600'

    chars = []
    x = 18
    for ch in code:
        rot = _rand(-18, 18)
        y = _rand(32, 40)
        chars.append(
            f'<text x="{x}" y="{y}" fill="{fg}" font-size="28" font-family="Arial" '
            f'font-weight="700" transform="rotate({rot} {x} {y})">{escape(ch)}</text>'
        )
        x += 26

    lines = []
    for _ in range(6):
        x1, y1, x2, y2 = _rand(0, w), _rand(0, h), _rand(0, w), _rand(0, h)
        lines.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{noise}" '
            f'stroke-width="2" opacity="0.55"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<rect width="100%" height="100%" rx="6" fill="{bg}"/>'
        f'<g>{"".join(lines)}</g><g>{"".join(chars)}</g></svg>'
    )


def new_captcha(session):
    """Генерирует новый код, кладёт его в сессию и возвращает SVG-картинку."""
    code = make_code()
    session[SESSION_KEY] = code
    return render_svg(code)


def check(session, given):
    """Сверяет введённый код с кодом из сессии (без учёта регистра)."""
    expected = session.get(SESSION_KEY)
    return bool(expected) and (given or '').strip().upper() == expected
