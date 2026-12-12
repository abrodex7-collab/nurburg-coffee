import re
from urllib.request import urlopen
from xml.etree import ElementTree


def fetch_nickname(steam_id):
    if not re.fullmatch(r'[0-9]{17}', steam_id):
        return ''
    try:
        with urlopen(f'https://steamcommunity.com/profiles/{steam_id}/?xml=1', timeout=5) as response:
            data = response.read(131073)
        if len(data) > 131072:
            return ''
        profile = ElementTree.fromstring(data)
    except (OSError, ElementTree.ParseError):
        return ''
    if profile.tag == 'profile' and profile.findtext('steamID64') == steam_id:
        return (profile.findtext('steamID') or '').strip()[:128]
    return ''
