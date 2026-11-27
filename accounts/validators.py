"""パスワードの長さ条件（要件定義書 11・15章）。

本人が初回変更・通常変更で設定するパスワードは 8〜16 文字（両端を含む）とする。
範囲外の値は切り捨てずに拒否する。ログイン時は既存パスワードの長さだけで拒否しない
（ログインフォームではこの検証を使わない）。
"""

from django.core.exceptions import ValidationError

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 16


class PasswordLengthRangeValidator:
    """新しいパスワードが 8〜16 文字の範囲にあることを確認する。"""

    def __init__(self, min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH):
        self.min_length = min_length
        self.max_length = max_length

    def validate(self, password, user=None):
        length = len(password)
        if length < self.min_length or length > self.max_length:
            raise ValidationError(
                "パスワードは%(min)d〜%(max)d文字の範囲で入力してください（現在 %(length)d 文字）。",
                code="password_length_out_of_range",
                params={"min": self.min_length, "max": self.max_length, "length": length},
            )

    def get_help_text(self):
        return f"パスワードは{self.min_length}〜{self.max_length}文字の範囲で、好きな長さを選べます。"
