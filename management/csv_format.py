"""CSV の文字列列（社員番号・氏名・部署）の数式化防止（要件定義書 08章・T15）。

表計算ソフトで開いたときに数式として解釈されないよう、先頭が タブ・改行・復帰、
または先頭の空白（半角・全角）を除いた最初の文字が = + - @（全角を含む）の値と、
元から TXT_ で始まる値に TXT_ を1回だけ付ける（OWASP CSV Injection 対策）。
復元側は先頭の TXT_ を1回だけ除けば元の文字列に戻る（08章「CSV 文字列の扱い」）。
"""

# 先頭（先頭の空白を除いた最初の文字）がこれらのとき、表計算ソフトが数式・制御として扱う。
FORMULA_TRIGGER_CHARACTERS = "\t\r\n=+-@＝＋－＠"


def csv_safe(value):
    """CSV の文字列列へ書く値を返す。None は空欄にする。

    例：'0007' → '0007'、'=1+2' → 'TXT_=1+2'、'TXT_営業' → 'TXT_TXT_営業'。
    """
    if value is None:
        return ""
    text = str(value)
    if not text:
        return text
    stripped = text.lstrip(" \u3000")
    first = stripped[:1]
    if text.startswith("TXT_"):
        return "TXT_" + text
    # 空白だけの値（例：'   '）は数式にならないため付けない。
    # first が空文字のときは「'' in 文字列」が常に True になるので、先に除外する。
    if first and first in FORMULA_TRIGGER_CHARACTERS:
        return "TXT_" + text
    return text
