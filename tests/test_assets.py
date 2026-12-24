from xml.etree import ElementTree

from django.conf import settings

from desk.models import Cover


def test_every_cover_and_icon_file_is_valid_svg():
    root = settings.BASE_DIR / "static"
    for cover in Cover.values:
        assert (root / "art" / f"{cover}.svg").is_file()
    for path in root.rglob("*.svg"):
        assert ElementTree.parse(path).getroot().tag == "{http://www.w3.org/2000/svg}svg", path
