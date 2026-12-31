from django.db import migrations, models


def add_summer(apps, schema_editor):
    MenuLink = apps.get_model("core", "MenuLink")
    if not MenuLink.objects.exists():
        MenuLink.objects.create(title="DGI Summer Programme", url="https://summerprogramme.dgi.edu.bt/", sort_order=10)


class Migration(migrations.Migration):

    dependencies = [("core", "0028_home_promo_tag_length")]

    operations = [
        migrations.CreateModel(
            name="MenuLink",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=60, verbose_name="Link text")),
                ("url", models.CharField(help_text="A full address (https://...) or a page on this site starting with /.", max_length=500, verbose_name="Link address")),
                ("sort_order", models.PositiveIntegerField(default=100, verbose_name="Order in lists")),
                ("is_active", models.BooleanField(default=True, verbose_name="Show on website")),
            ],
            options={"verbose_name": "Programme menu link", "verbose_name_plural": "Programme menu", "ordering": ["sort_order", "id"]},
        ),
        migrations.RunPython(add_summer, migrations.RunPython.noop),
    ]
