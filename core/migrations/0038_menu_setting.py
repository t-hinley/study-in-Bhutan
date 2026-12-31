from django.db import migrations, models


def make_row(apps, schema_editor):
    apps.get_model("core", "MenuSetting").objects.get_or_create(pk=1, defaults={"show_partner": True})


class Migration(migrations.Migration):

    dependencies = [("core", "0037_news_header_photo")]

    operations = [
        migrations.CreateModel(
            name="MenuSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("show_partner", models.BooleanField(default=True, verbose_name="Partner with us in the menu")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name": "top menu", "verbose_name_plural": "top menu"},
        ),
        migrations.RunPython(make_row, migrations.RunPython.noop),
    ]
