"""「ログイン情報を保存する」：社員番号とパスワードの保存・読み出し・削除。

- 保存先は DB の SavedLogin。ブラウザーには識別用のランダムな値（Cookie）だけを渡す。
- 1つのブラウザーに保存するのは1件だけ。保存し直すと、以前の内容は削除する。
- パスワードは暗号化する。鍵は SECRET_KEY と Cookie の値の両方から作るため、
  DB と SECRET_KEY だけでは復号できない。
- 保存した内容はログイン画面の入力欄に表示するだけに使う。認証は通常のログイン処理で
  行うため、失敗回数の制限（django-axes）などはそのまま適用される。
- 有効期限は、保存（チェックを入れたログイン）から30日。
"""

import base64
import hashlib
import secrets
from datetime import timedelta
from typing import NamedTuple

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.db import DatabaseError, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables

from config.db_errors import log_save_failure

from .models import SavedLogin

COOKIE_NAME = "saved_login"
LIFETIME = timedelta(days=30)
KEY_SALT = "accounts.saved_login"


class SavedCredential(NamedTuple):
    employee_number: str
    password: str

    def __repr__(self):
        # ログやエラー画面にパスワードを出さない。
        return "SavedCredential(********)"


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


@sensitive_variables()
def _cipher(token):
    # SECRET_KEY を交換した直後も読めるように、SECRET_KEY_FALLBACKS の鍵も使う。
    # 暗号化には先頭（現在の SECRET_KEY）の鍵を使う。
    return MultiFernet([
        Fernet(base64.urlsafe_b64encode(
            salted_hmac(KEY_SALT, token, secret=secret, algorithm="sha256").digest()
        ))
        for secret in (settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS)
    ])


def _record_for(request):
    token = request.COOKIES.get(COOKIE_NAME)
    if not token:
        return None
    return SavedLogin.objects.filter(token_hash=_token_hash(token))


@sensitive_variables()
def _read(record, token):
    """今もログインに使える内容なら返す。使えない場合は None。"""
    employee = record.employee
    if (
        record.expires_at <= timezone.now()
        or not employee.is_active
        or employee.must_change_password
        or employee.employee_number != record.employee_number
    ):
        return None
    try:
        password = _cipher(token).decrypt(record.password_encrypted.encode()).decode()
    except InvalidToken:
        return None
    # パスワードが変更されていた場合は使わない。
    if not check_password(password, employee.password):
        return None
    return SavedCredential(record.employee_number, password)


@sensitive_variables()
def load(request):
    """このブラウザーに保存した内容を返す。

    戻り値は (内容または None, Cookie を削除するか)。使えなくなった内容は DB からも削除する。
    """
    token = request.COOKIES.get(COOKIE_NAME)
    if not token:
        return None, False
    try:
        record = _record_for(request).select_related("employee").first()
        if record is None:
            return None, True
        credential = _read(record, token)
        if credential is None:
            record.delete()
            return None, True
    except DatabaseError:
        # 読み出せなくても、手入力でログインできるようにする。
        log_save_failure("saved_login_load")
        return None, False
    return credential, False


def discard_cookie(response):
    response.delete_cookie(
        COOKIE_NAME, path=reverse("accounts:login"), samesite="Strict",
    )


@sensitive_variables()
def remember(request, response, employee, password):
    """このブラウザーの保存内容を、ログインした社員の内容で上書きする。"""
    token = secrets.token_urlsafe(32)
    try:
        with transaction.atomic():
            previous = _record_for(request)
            if previous is not None:
                previous.delete()
            SavedLogin.objects.filter(expires_at__lte=timezone.now()).delete()
            SavedLogin.objects.create(
                token_hash=_token_hash(token),
                employee=employee,
                employee_number=employee.employee_number,
                password_encrypted=_cipher(token).encrypt(password.encode()).decode(),
                expires_at=timezone.now() + LIFETIME,
            )
    except DatabaseError:
        # 保存に失敗しても、ログインは続ける。
        log_save_failure("saved_login_remember", employee_id=employee.pk)
        return
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(LIFETIME.total_seconds()),
        path=reverse("accounts:login"),  # ログイン画面にだけ送る。
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=True,
        samesite="Strict",
    )


def forget(request, response):
    """このブラウザーの保存内容を削除する。"""
    if not request.COOKIES.get(COOKIE_NAME):
        return
    try:
        _record_for(request).delete()
    except DatabaseError:
        log_save_failure("saved_login_forget")
    discard_cookie(response)
