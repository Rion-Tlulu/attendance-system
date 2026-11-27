"""画面HTMLの機械的なアクセシビリティ検査（要件定義書 10章・T07・T19 の一部）。

アプリ内の全画面（Django admin を除く）を、一般社員・業務管理者・未ログインで表示し、
HTML から機械的に判定できる次の項目を確認する。

- <html lang="ja"> と <main> があること
- id が重複していないこと（ラベルとの関連付けや aria 属性が壊れるため）
- aria-labelledby / aria-describedby / aria-controls / label[for] の参照先 id が存在すること
- <img> に alt 属性があること（装飾画像は alt=""）
- 入力欄（hidden・submit などを除く）にラベルがあること
- ボタン・リンクに読み上げ可能な名前があること
- aria-label を付けたボタン・リンクは、見えている文字を名前に含むこと（WCAG 2.5.3 Label in Name）
- 横スクロールする表の領域（.table-wrap）は、キーボードで到達できること（tabindex か操作部品を含む）

これは自動検査であり、WCAG 2.2 AA の適合を保証するものではない。
キーボード操作・スクリーンリーダー・拡大表示などの手動確認は docs/testing.md を参照。
"""

import re
import uuid
from html.parser import HTMLParser

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver, reverse

_SKIP_INPUT_TYPES = {"hidden", "submit", "button", "reset", "image"}
_VOID_ELEMENTS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
                  "source", "track", "wbr"}


class _Element:
    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []
        self.text = []

    def visible_text(self):
        """画面に見えている文字（aria-hidden と visually-hidden の要素を除く）。"""
        if self.attrs.get("aria-hidden") == "true" or "visually-hidden" in (self.attrs.get("class") or "").split():
            return ""
        parts = list(self.text) + [child.visible_text() for child in self.children]
        return " ".join(part for part in parts if part).strip()

    def all_text(self):
        parts = list(self.text)
        for child in self.children:
            # aria-hidden の子要素の文字は読み上げ名に含めない
            if child.attrs.get("aria-hidden") == "true":
                continue
            parts.append(child.all_text())
            if child.tag == "img":
                parts.append(child.attrs.get("alt") or "")
        return " ".join(part for part in parts if part).strip()

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Element("#root", [], None)
        self.current = self.root
        self.elements = []

    def handle_starttag(self, tag, attrs):
        element = _Element(tag, attrs, self.current)
        self.current.children.append(element)
        self.elements.append(element)
        if tag not in _VOID_ELEMENTS:
            self.current = element

    def handle_startendtag(self, tag, attrs):
        element = _Element(tag, attrs, self.current)
        self.current.children.append(element)
        self.elements.append(element)

    def handle_endtag(self, tag):
        node = self.current
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self.current = node.parent

    def handle_data(self, data):
        if data.strip():
            self.current.text.append(data.strip())


def _descendants(element):
    for child in element.children:
        yield child
        yield from _descendants(child)


def accessibility_problems(html):
    """HTML 文字列から機械的に判定できる問題の一覧を返す。"""

    builder = _TreeBuilder()
    builder.feed(html)
    elements = builder.elements
    problems = []

    if not re.search(r'<html[^>]*\blang="ja"', html):
        problems.append('<html lang="ja"> がありません')
    if not any(item.tag == "main" for item in elements):
        problems.append("<main> がありません")

    ids = [item.attrs["id"] for item in elements if item.attrs.get("id")]
    duplicated = sorted({value for value in ids if ids.count(value) > 1})
    if duplicated:
        problems.append(f"id が重複しています: {duplicated}")
    id_set = set(ids)

    for item in elements:
        for attribute in ("aria-labelledby", "aria-describedby", "aria-controls"):
            for reference in (item.attrs.get(attribute) or "").split():
                if reference not in id_set:
                    problems.append(f"<{item.tag}> の {attribute}={reference!r} の参照先がありません")
        if item.tag == "label" and item.attrs.get("for") and item.attrs["for"] not in id_set:
            problems.append(f"<label for={item.attrs['for']!r}> の参照先がありません")

    labelled_ids = {item.attrs.get("for") for item in elements if item.tag == "label"}
    for item in elements:
        if item.tag == "img" and "alt" not in item.attrs:
            problems.append(f"<img src={item.attrs.get('src')!r}> に alt がありません")

        if item.tag in {"input", "select", "textarea"}:
            if item.tag == "input" and (item.attrs.get("type") or "text") in _SKIP_INPUT_TYPES:
                continue
            has_label = (
                item.attrs.get("id") in labelled_ids
                or item.attrs.get("aria-label")
                or item.attrs.get("aria-labelledby")
                or item.attrs.get("title")
                or any(parent.tag == "label" for parent in item.ancestors())
            )
            if not has_label:
                problems.append(f"<{item.tag} name={item.attrs.get('name')!r}> にラベルがありません")

        if item.tag == "button" or (item.tag == "a" and "href" in item.attrs):
            name = item.attrs.get("aria-label") or item.attrs.get("title") or item.all_text()
            if not name and not item.attrs.get("aria-labelledby"):
                problems.append(f"<{item.tag}> に読み上げ可能な名前がありません: {item.attrs}")
            label = item.attrs.get("aria-label")
            visible = re.sub(r"\s+", "", item.visible_text())
            if label and visible and visible not in re.sub(r"\s+", "", label):
                problems.append(
                    f"<{item.tag}> の aria-label {label!r} が見えている文字 {visible!r} を含みません"
                )

        if "table-wrap" in (item.attrs.get("class") or "").split():
            focusable_inside = any(
                child.tag in {"input", "select", "textarea", "button"}
                or (child.tag == "a" and "href" in child.attrs)
                for child in _descendants(item)
            )
            if item.attrs.get("tabindex") != "0" and not focusable_inside:
                problems.append("横スクロールする表の領域（.table-wrap）に tabindex=\"0\" がありません")

    return problems


def _iter_named_patterns(patterns, namespace=None):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            current = pattern.namespace or namespace
            if current == "admin":
                continue
            yield from _iter_named_patterns(pattern.url_patterns, current)
        elif isinstance(pattern, URLPattern) and pattern.name:
            yield namespace, pattern


def _dummy_kwargs(pattern):
    kwargs = {}
    for key, converter in pattern.pattern.converters.items():
        converter_name = type(converter).__name__
        if key == "year":
            kwargs[key] = 2026
        elif key == "month":
            kwargs[key] = 10
        elif key == "day":
            kwargs[key] = 1
        elif converter_name == "UUIDConverter":
            kwargs[key] = uuid.UUID("00000000-0000-4000-8000-000000000000")
        elif converter_name == "IntConverter":
            kwargs[key] = 1
        else:
            kwargs[key] = "daily"
    return kwargs


@override_settings(AXES_ENABLED=False)
class HtmlAccessibilityTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        Employee = get_user_model()
        cls.admin = Employee.objects.create_user(
            employee_number="96201", password="A11y_2026!xyz",
            first_name="管理", last_name="確認", is_business_admin=True,
        )
        cls.employee = Employee.objects.create_user(
            employee_number="96202", password="A11y_2026!xyz",
            first_name="社員", last_name="確認",
        )

    def _check_all_pages(self):
        checked = 0
        for namespace, pattern in _iter_named_patterns(get_resolver().url_patterns):
            name = f"{namespace}:{pattern.name}" if namespace else pattern.name
            url = reverse(name, kwargs=_dummy_kwargs(pattern))
            response = self.client.get(url)
            if response.status_code != 200 or "text/html" not in response.get("Content-Type", ""):
                continue
            checked += 1
            with self.subTest(name=name):
                self.assertEqual(accessibility_problems(response.content.decode()), [], url)
        return checked

    def test_admin_pages(self):
        self.client.force_login(self.admin)
        self.assertGreaterEqual(self._check_all_pages(), 10)

    def test_employee_pages(self):
        self.client.force_login(self.employee)
        self.assertGreaterEqual(self._check_all_pages(), 5)

    def test_login_page(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(accessibility_problems(response.content.decode()), [])

    def test_checker_detects_problems(self):
        """検査関数そのものが問題を見逃さないことを確認する。"""
        html = (
            '<html lang="ja"><main><img src="a.png"><input name="q" id="x">'
            '<span id="x"></span><button></button><a href="/"></a>'
            '<p aria-describedby="missing">t</p>'
            '<button aria-label="閉じる">通知</button>'
            '<div class="table-wrap"><table><tr><td>1</td></tr></table></div></main></html>'
        )
        problems = accessibility_problems(html)
        self.assertTrue(any("alt" in item for item in problems))
        self.assertTrue(any("重複" in item for item in problems))
        self.assertTrue(any("ラベル" in item for item in problems))
        self.assertTrue(any("<button>" in item for item in problems))
        self.assertTrue(any("<a>" in item for item in problems))
        self.assertTrue(any("missing" in item for item in problems))
        self.assertTrue(any("見えている文字" in item for item in problems))
        self.assertTrue(any("table-wrap" in item for item in problems))
