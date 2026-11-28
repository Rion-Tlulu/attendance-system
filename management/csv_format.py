"""CSV の文字列列（社員番号・氏名・部署）の数式化防止（要件定義書 08章・T15）。

表計算ソフトで開いたときに数式として解釈されないよう、先頭が タブ・改行・復帰、
または先頭の空白（半角・全角）を除いた最初の文字が = + - @（全角を含む）の値と、
元から TXT_ で始まる値に TXT_ を1回だけ付ける（OWASP CSV Injection 対策）。
復元側は先頭の TXT_ を1回だけ除けば元の文字列に戻る（08章「CSV 文字列の扱い」）。
"""


def csv_safe(value):
    if value is None:
        return ""
    text = str(value)
    if not text:
        return text
    stripped = text.lstrip(" \u3000")
    first = stripped[:1]
    if (text.startswith("TXT_") or first in "\t\r\n=+-@＝＋－＠"):
        return "TXT_" + text
    return text
