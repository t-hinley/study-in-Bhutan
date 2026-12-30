import core.models
from django.db import migrations, models


def make_row(apps, schema_editor):
    apps.get_model("core", "HomePromo").objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("core", "0025_intl_photo")]

    operations = [
        migrations.CreateModel(
            name="HomePromo",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("show_on_website", models.BooleanField(default=False, verbose_name="Show on website")),
                ("tag", models.CharField(blank=True, default="Summer programme", max_length=30, verbose_name="Small label")),
                ("title", models.CharField(blank=True, max_length=80)),
                ("text", models.CharField(blank=True, max_length=140, verbose_name="Short line")),
                ("button", models.CharField(default="Find out more", max_length=30, verbose_name="Button text")),
                ("link", models.URLField(default="https://summerprogramme.dgi.edu.bt/", max_length=500, verbose_name="Link")),
                ("photo", models.ImageField(blank=True, upload_to=core.models.promo_photo_path, validators=[core.models.validate_photo])),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name": "home page promotion", "verbose_name_plural": "home page promotion"},
        ),
        migrations.RunPython(make_row, migrations.RunPython.noop),
    ]
