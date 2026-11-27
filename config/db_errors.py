"""DB の保存失敗時の共通案内（要件定義書 11章）。

SQLite のロック待ちの上限超過（OperationalError）や一意制約違反（IntegrityError）で
更新が反映されなかった場合は、部分保存せず、成功とも表示しない。
呼び出し側は atomic の外で捕捉し、結果の確認と再操作を案内する。
"""

import logging

from django.db import IntegrityError, OperationalError

SAVE_FAILURE_ERRORS = (IntegrityError, OperationalError)

UNCONFIRMED_SAVE_MESSAGE = (
    "保存結果を確認できませんでした。"
    "最新の状態を確認してから、必要な場合は操作をやり直してください。"
)

MIGRATION_PENDING_MESSAGE = (
    "データベースの更新（マイグレーション）が適用されていないため、保存できませんでした。"
    "システム管理者は python manage.py migrate を実行してください。"
)

logger = logging.getLogger("attendance.db")


def pending_migrations(using="default"):
    """未適用のマイグレーションがあれば True を返す。

    コードだけ新しくして migrate を忘れると、列の追加・削除が DB に反映されず、
    保存が制約違反（例：NOT NULL constraint failed）で失敗する。その場合に原因を示すため、
    保存失敗時にだけ呼ぶ（通常の処理では呼ばない）。確認できない場合は False。
    """
    from django.db import connections
    from django.db.migrations.executor import MigrationExecutor

    try:
        executor = MigrationExecutor(connections[using])
        return bool(executor.migration_plan(executor.loader.graph.leaf_nodes()))
    except Exception:  # 原因調査の補助なので、ここでの失敗は無視する
        return False


def log_save_failure(operation, **context):
    """失敗した操作を記録する。認証情報や平文パスワードは渡さない。

    呼び出し側の except の中で呼ぶ（例外の内容・トレースバックをログに残すため）。
    未適用のマイグレーションがある場合は、その旨も記録する。
    """

    logger.exception("DBの保存に失敗しました: %s %s", operation, context)
    if pending_migrations():
        logger.error(
            "未適用のマイグレーションがあります。python manage.py migrate を実行してください: %s",
            operation,
        )


def save_failure_message(default):
    """保存失敗時に画面へ出す案内。未適用のマイグレーションが原因ならそれを示す。"""

    return MIGRATION_PENDING_MESSAGE if pending_migrations() else default
