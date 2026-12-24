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
