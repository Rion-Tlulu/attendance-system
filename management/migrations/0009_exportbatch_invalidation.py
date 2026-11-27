from django.db import migrations, models
from django.utils import timezone


def mark_stale_batches(apps, schema_editor):
    batch = apps.get_model("management", "ExportBatch")
    closing = apps.get_model("attendance", "MonthlyClosing")
    database = schema_editor.connection.alias
    for row in batch.objects.using(database).iterator():
        versions = {item["closing_id"]: item["version"] for item in row.manifest}
        closings = closing.objects.using(database).in_bulk(versions)
        stale = [
            item for item in closings.values()
            if item.version != versions[item.pk] or item.status != "finalized"
        ]
        if not versions or stale or len(closings) != len(versions):
            known_dates = [item.unlocked_at for item in stale if item.unlocked_at]
            batch.objects.using(database).filter(pk=row.pk).update(
                invalidated_at=min(known_dates) if known_dates else timezone.now(),
                invalidation_reason="出力IDの確定版が変更されました。新しい出力IDで両方を取得してください。",
            )


class Migration(migrations.Migration):
    dependencies = [
        ("management", "0008_employment_department_ref"),
        ("attendance", "0006_monthlyclosing_integrity_check_result"),
    ]

    operations = [
        migrations.AddField(
            model_name="exportbatch", name="invalidated_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="exportbatch", name="invalidation_reason",
            field=models.TextField(blank=True),
        ),
        migrations.RunPython(mark_stale_batches, migrations.RunPython.noop),
    ]
