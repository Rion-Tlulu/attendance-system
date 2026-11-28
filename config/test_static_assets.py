"""静的ファイル（CSS）とテンプレートの取り決めのテスト。

- スタイルシートは static/css/app.css の1ファイル（旧 theme.css・refresh.css を統合）。
- CSS では !important を使わない。優先させる指定は詳細度と記述順で調整する（app.css 冒頭の説明）。
- 動き（transition・animation）は「動きを減らす」設定の利用者に付けない（要件定義書 10章）。
"""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

CSS_DIR = Path(settings.BASE_DIR) / "static" / "css"
TEMPLATES_DIR = Path(settings.BASE_DIR) / "templates"


def _without_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


class StaticCssRulesTests(SimpleTestCase):
    def test_no_important_declarations(self):
        for path in CSS_DIR.glob("*.css"):
            with self.subTest(file=path.name):
                css = _without_comments(path.read_text(encoding="utf-8"))
                self.assertNotRegex(css, r"!\s*important", f"{path.name} に !important があります")

    def test_base_template_loads_single_stylesheet_that_exists(self):
        base = (TEMPLATES_DIR / "base.html").read_text(encoding="utf-8")
        referenced = re.findall(r"""\{%\s*static\s+['"](css/[^'"]+)['"]\s*%\}""", base)
        self.assertEqual(referenced, ["css/app.css"])
        self.assertTrue((CSS_DIR / "app.css").is_file())

    def test_every_template_stylesheet_reference_exists(self):
        for template in TEMPLATES_DIR.rglob("*.html"):
            for path in re.findall(r"""\{%\s*static\s+['"](css/[^'"]+)['"]\s*%\}""",
                                   template.read_text(encoding="utf-8")):
                with self.subTest(template=str(template.relative_to(TEMPLATES_DIR)), css=path):
                    self.assertTrue((Path(settings.BASE_DIR) / "static" / path).is_file())

    def test_template_comments_close_on_the_same_line(self):
        """{# #} は1行用のコメント。複数行にすると、中の文が画面にそのまま表示される。

        複数行のコメントは {% comment %}〜{% endcomment %} を使うか、1行ずつ {# #} で書く。
        """
        for template in TEMPLATES_DIR.rglob("*.html"):
            for number, line in enumerate(template.read_text(encoding="utf-8").splitlines(), start=1):
                if "{#" in line:
                    with self.subTest(template=str(template.relative_to(TEMPLATES_DIR)), line=number):
                        self.assertIn("#}", line[line.index("{#"):])

    def test_motion_is_declared_only_for_users_without_reduced_motion_preference(self):
        css = _without_comments((CSS_DIR / "app.css").read_text(encoding="utf-8"))
        for match in re.finditer(r"(?<![\w-])(transition|animation)\s*:\s*([^;}]+)", css):
            value = match.group(2).strip()
            if value == "none":
                continue  # 動きを止める指定（画面遷移の View Transitions など）は対象外
            opened = css.rfind("@media", 0, match.start())
            with self.subTest(declaration=match.group(0)[:60]):
                self.assertIn("prefers-reduced-motion: no-preference",
                              css[opened:css.find("{", opened)])
