"""Ensure the PostgreSQL DatabaseCache table exists automatically on migrate."""
from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    existing = schema_editor.connection.introspection.table_names()
    if "django_cache" not in existing:
        call_command("createcachetable", "django_cache", verbosity=0)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_cache_table, migrations.RunPython.noop),
    ]
