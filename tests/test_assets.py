import re
from xml.etree import ElementTree

from django.conf import settings

from desk.models import Cover


def test_every_cover_and_icon_file_is_valid_svg():
    root = settings.BASE_DIR / "static"
    for cover in Cover.values:
        assert (root / "art" / f"{cover}.svg").is_file()
    for path in root.rglob("*.svg"):
        assert ElementTree.parse(path).getroot().tag == "{http://www.w3.org/2000/svg}svg", path


def test_all_template_icons_are_in_the_local_sprite():
    sprite = ElementTree.parse(settings.BASE_DIR / "static/ui/icons.svg").getroot()
    available = {node.get("id") for node in sprite}
    for path in (settings.BASE_DIR / "templates").rglob("*.html"):
        names = re.findall(r"""\{% icon ['"]([^'"]+)['"]""", path.read_text(encoding="utf-8"))
        assert not set(names) - available, path
