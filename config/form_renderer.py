"""フォームの入力欄に Bootstrap のクラスを付ける（全フォーム共通）。

settings.FORM_RENDERER で指定する。各フォームのウィジェットに class を書く必要はない。
- 文字・日付などの入力欄：form-control
- 選択欄（select）：form-select
- チェックボックス・ラジオボタン：form-check-input
テンプレートに直接書いた入力欄には、同じクラスをテンプレート側で付ける。
"""

from django.forms.renderers import DjangoTemplates

_CHECKS = {"checkbox", "radio"}


def _add_class(widget, name):
    attrs = widget["attrs"]
    classes = attrs.get("class", "").split()
    if name not in classes:
        attrs["class"] = " ".join([*classes, name])


def _style(widget):
    if "optgroups" in widget:
        # ラジオボタン・チェックボックスの一覧は、外側ではなく1つずつの選択肢に付ける。
        options = [option for _, group, _ in widget["optgroups"] for option in group]
        if options and options[0].get("type") in _CHECKS:
            for option in options:
                _add_class(option, "form-check-input")
        else:
            _add_class(widget, "form-select")
    elif widget.get("type") in _CHECKS:
        _add_class(widget, "form-check-input")
    elif widget.get("type") != "hidden":
        _add_class(widget, "form-control")


class BootstrapRenderer(DjangoTemplates):
    def render(self, template_name, context, request=None):
        if "widget" in context:
            _style(context["widget"])
        return super().render(template_name, context, request)
