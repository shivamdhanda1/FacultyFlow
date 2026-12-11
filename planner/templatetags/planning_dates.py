from django import template
from django.utils import timezone

register = template.Library()


@register.simple_tag
def academic_year():
    today = timezone.localdate()
    start = today.year if today.month >= 7 else today.year - 1
    return f"{start}–{start + 1}"
