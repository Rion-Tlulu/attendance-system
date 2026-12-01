from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models, transaction

# Employee の属性名と EmploymentInfo の列名の対応。
EMPLOYMENT_ATTRIBUTES = {
    "department": "department",
    "hire_date": "hire_date",
    "retirement_date": "leave_date",
}


class EmployeeManager(BaseUserManager):
    """社員番号を使ってユーザーを作成する。"""

    use_in_migrations = True

    def create_user(self, employee_number, password=None, **extra_fields):
        if not employee_number:
            raise ValueError("社員番号は必須です。")
        if not password:
            raise ValueError("パスワードは必須です。")

        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_business_admin", False)

        user = self.model(employee_number=employee_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, employee_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_business_admin", False)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("is_staff=True が必要です。")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("is_superuser=True が必要です。")

        return self.create_user(employee_number, password, **extra_fields)


class Employee(AbstractUser):
    """勤怠管理システムの社員アカウント。"""

    username = None

    employee_number = models.CharField("社員番号", max_length=20, unique=True)
    # 雇用情報を正本とし、従来の列にも同じ値を照合用に保持する。
    retained_department = models.CharField(
        "部署（照合用）", max_length=100, blank=True, editable=False, db_column="department",
    )
    retained_hire_date = models.DateField(
        "入社日（照合用）", null=True, blank=True, editable=False, db_column="hire_date",
    )
    retained_retirement_date = models.DateField(
        "退職日（照合用）", null=True, blank=True, editable=False, db_column="retirement_date",
    )
    is_business_admin = models.BooleanField("業務管理者権限", default=False)
    must_change_password = models.BooleanField(
        "次回ログイン時にパスワード変更", default=False
    )
    # 旧社員の初期認証期限は移行時点では不明のため null を許容。
    initial_password_issued_at = models.DateTimeField(
        "初期パスワード発行日時", null=True, blank=True
    )
    initial_password_expires_at = models.DateTimeField(
        "初期パスワード有効期限", null=True, blank=True
    )

    USERNAME_FIELD = "employee_number"
    REQUIRED_FIELDS = []
    objects = EmployeeManager()

    class Meta:
        verbose_name = "社員"
        verbose_name_plural = "社員"
        ordering = ["employee_number"]

    @property
    def display_name(self):
        return f"{self.last_name} {self.first_name}".strip()

    # ------------------------------------------------------------------
    # 所属・在籍日（正本は management.EmploymentInfo）
    #
    # employee.department / hire_date / retirement_date から正本を読み書きする。
    # EmploymentInfo.save() が同じトランザクションで社員側の保持値を同期する。
    #
    # - 読む：EmploymentInfo の値を返す（雇用情報がない社員は "" / None）。
    # - 書く：代入した値は save() のときに、同じトランザクションで EmploymentInfo へ保存する
    #   （雇用情報がなければ作成する）。save(update_fields=[...]) にこれらの名前を含めてもよい。
    # - DB の検索（filter など）には使えない。employment_info__department のように書く。
    # ------------------------------------------------------------------

    def _current_employment_info(self):
        if self.pk is None:
            return None
        try:
            return self.employment_info
        except ObjectDoesNotExist:
            return None

    def _employment_value(self, attribute):
        pending = self.__dict__.get("_pending_employment", {})
        if attribute in pending:
            return pending[attribute]
        info = self._current_employment_info()
        if info is None:
            return "" if attribute == "department" else None
        return getattr(info, EMPLOYMENT_ATTRIBUTES[attribute])

    def _set_employment_value(self, attribute, value):
        if attribute == "department" and value is None:
            value = ""
        self.__dict__.setdefault("_pending_employment", {})[attribute] = value

    @property
    def department(self):
        """所属部署名（EmploymentInfo.department）。"""
        return self._employment_value("department")

    @department.setter
    def department(self, value):
        self._set_employment_value("department", value)

    @property
    def hire_date(self):
        """入社日（EmploymentInfo.hire_date）。"""
        return self._employment_value("hire_date")

    @hire_date.setter
    def hire_date(self, value):
        self._set_employment_value("hire_date", value)

    @property
    def retirement_date(self):
        """退職日（EmploymentInfo.leave_date）。"""
        return self._employment_value("retirement_date")

    @retirement_date.setter
    def retirement_date(self, value):
        self._set_employment_value("retirement_date", value)

    def _save_pending_employment(self, using):
        """代入された所属・在籍日を EmploymentInfo へ保存する（save() の中から呼ぶ）。"""
        pending = self.__dict__.get("_pending_employment")
        if not pending:
            return
        from management.models import EmploymentInfo

        values = {EMPLOYMENT_ATTRIBUTES[name]: value for name, value in pending.items()}
        info = EmploymentInfo.objects.using(using).select_for_update().filter(employee=self).first()
        if info is None:
            info = EmploymentInfo(employee=self, department="")
            for column, value in values.items():
                setattr(info, column, value)
            info.save(using=using)
        else:
            changed = [column for column, value in values.items() if getattr(info, column) != value]
            for column in changed:
                setattr(info, column, values[column])
            if changed:
                info.save(using=using, update_fields=changed)
        self.__dict__.pop("_pending_employment", None)
        # 以後の読み取りで最新の雇用情報を使う
        self.employment_info = info

    def clean(self):
        super().clean()
        if (
            self.hire_date
            and self.retirement_date
            and self.retirement_date < self.hire_date
        ):
            # 在籍日の組み合わせはフォーム全体のエラーとして返す。
            raise ValidationError("退職日は入社日以降にしてください。")

    def refresh_from_db(self, *args, **kwargs):
        """DB から読み直すときは、未保存の所属・在籍日の代入と雇用情報のキャッシュも捨てる。"""
        self.__dict__.pop("_pending_employment", None)
        super().refresh_from_db(*args, **kwargs)
        descriptor = type(self).employment_info
        if descriptor.is_cached(self):
            descriptor.related.delete_cached_value(self)

    def save(self, *args, **kwargs):
        """保存する。業務管理者の人数条件を確認し、所属・在籍日は EmploymentInfo へ保存する。"""
        using = kwargs.get("using") or self._state.db or "default"
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            # 所属・在籍日は Employee の列ではないため、update_fields から外して別に保存する。
            kwargs["update_fields"] = [
                name for name in update_fields if name not in EMPLOYMENT_ATTRIBUTES
            ]
        with transaction.atomic(using=using):
            self._save_employee_row(*args, **kwargs)
            self._save_pending_employment(using)

    def _save_employee_row(self, *args, **kwargs):
        """有効な業務管理者が2人未満になる権限取消・利用停止を拒否して保存する（03章）。"""
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and not update_fields:
            # 所属・在籍日だけを保存する場合は、Employee の行は更新しない。
            return None
        checks_role = update_fields is None or bool(
            {"is_active", "is_business_admin"} & set(update_fields)
        )
        if self.pk and checks_role:
            using = kwargs.get("using") or self._state.db or "default"
            with transaction.atomic(using=using):
                previous = type(self).objects.using(using).select_for_update().get(pk=self.pk)
                if update_fields is None:
                    # 古いインスタンスの全体保存で、在籍日変更の保持値を戻さない。
                    for attribute in EMPLOYMENT_ATTRIBUTES:
                        field = f"retained_{attribute}"
                        setattr(self, field, getattr(previous, field))
                new_active = self.is_active if update_fields is None or "is_active" in update_fields else previous.is_active
                new_admin = (self.is_business_admin if update_fields is None or
                             "is_business_admin" in update_fields else previous.is_business_admin)
                # 技術管理用アカウントは対象にも人数にも含めない（03章）。
                counted = not (previous.is_staff or previous.is_superuser)
                if counted and previous.is_active and previous.is_business_admin and not (
                    new_active and new_admin
                ):
                    active_ids = list(
                        type(self).objects.using(using).select_for_update()
                        .filter(is_active=True, is_business_admin=True,
                                is_staff=False, is_superuser=False)
                        .order_by("pk").values_list("pk", flat=True)
                    )
                    if len(active_ids) <= 2:
                        raise ValidationError("有効な業務管理者は2人以上必要です。")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.employee_number} - {self.display_name}"


class SavedLogin(models.Model):
    """「ログイン情報を保存する」で保存した社員番号とパスワード（ブラウザーごとに1件）。

    読み書きは accounts/saved_login.py で行う。
    """

    # ブラウザーの Cookie にある識別用の値のハッシュ。値そのものは保存しない。
    token_hash = models.CharField("識別値のハッシュ", max_length=64, unique=True)
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="saved_logins", verbose_name="社員",
    )
    employee_number = models.CharField("社員番号", max_length=20)
    # 暗号化した値だけを保存する（平文で保存しない）。
    password_encrypted = models.TextField("パスワード（暗号化）")
    expires_at = models.DateTimeField("有効期限")
    created_at = models.DateTimeField("保存日時", auto_now_add=True)

    class Meta:
        verbose_name = "保存したログイン情報"
        verbose_name_plural = "保存したログイン情報"
