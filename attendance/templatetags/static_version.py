"""
CSS・JavaScript の URL に版番号（ファイルの更新日時）を付けるテンプレートタグ。

ファイル名が変わらないため、ブラウザーが以前のファイルを使い続け、
修正が画面に反映されないことがある。更新日時を ?v= に付け、更新したら必ず読み直させる。

    {% load static_version %}
    <link rel="stylesheet" href="{% static_v 'css/app.css' %}">
"""
import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    url = static(path)
    found = finders.find(path)
    if not found:
        return url
    try:
        version = int(os.path.getmtime(found))
    except OSError:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}v={version}"
