from django.db import migrations, models


def connect_existing(apps, schema_editor):
    turns = apps.get_model("chats", "Turn").objects.using(schema_editor.connection.alias)
    previous = owner = None
    batch = []
    for turn in turns.only("id", "thread_id").order_by("thread_id", "pk").iterator():
        if owner == turn.thread_id:
            turn.previous = previous
            batch.append(turn)
        owner, previous = turn.thread_id, turn.pk
        if len(batch) >= 500:
            turns.bulk_update(batch, ["previous"])
            batch.clear()
    if batch:
        turns.bulk_update(batch, ["previous"])


class Migration(migrations.Migration):
    dependencies = [("chats", "0002_turn_profile")]
    operations = [
        migrations.AddField(model_name="thread", name="tip", field=models.PositiveBigIntegerField(null=True, editable=False)),
        migrations.AddField(model_name="turn", name="previous", field=models.PositiveBigIntegerField(null=True, editable=False)),
        migrations.RunPython(connect_existing, migrations.RunPython.noop),
    ]
