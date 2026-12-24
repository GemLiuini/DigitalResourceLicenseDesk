from django import template
from django.utils import timezone
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(name, size=18, css=""):
    return format_html(
        '<svg width="{}" height="{}" class="ico {}" aria-hidden="true"><use href="/static/ui/icons.svg#{}"></use></svg>',
        size,
        size,
        css,
        name,
    )


@register.filter
def stamp(value):
    return int(value.timestamp()) if value else 0


@register.simple_tag
def current_stamp():
    return int(timezone.now().timestamp())


@register.filter
def person(user):
    return user.first_name or user.username


@register.filter
def mask(name):
    return name[:2] + "•••" + (name[-2:] if len(name) > 5 else "")


@register.filter
def ratio(value, denominator):
    return round(value * 100 / denominator) if denominator else 0


# Translated jacket captions for the built-in editions. Newly catalogued items use their own titles.
COVER_TITLES = {
    "算法设计与分析": "Algorithm\nDesign",
    "建筑与城市": "City &\nArchitecture",
    "全球气候数据集": "Climate\nAtlas",
    "设计心理学": "Design\nPsychology",
    "天文学导论": "Astronomy\n101",
    "自然科学前沿": "Nature\nScience",
    "深度学习基础": "Deep\nLearning",
    "山川地理图志": "Earth &\nLandscape",
    "工程材料数据库": "Materials\nLab",
    "古典艺术与文明": "Classical\nArt",
    "流体力学研究": "Fluid\nMechanics",
    "星空观测档案": "Stellar\nArchive",
}


@register.filter
def cover_title(title):
    return COVER_TITLES.get(title, title)
