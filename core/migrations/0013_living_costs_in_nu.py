"""Living costs are entered in ngultrum (Nu.) and converted on the website. Existing US$ guides ("60 to 120") are
converted at about Nu. 85 to the dollar and rounded to 100, to be checked in the admin."""
import re

from django.db import migrations, models

NU_PER_USD = 85


def to_nu(apps, schema_editor):
    CostItem = apps.get_model("core", "CostItem")
    for c in CostItem.objects.all():
        nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", c.per_month or "")]
        nu = [int(round(n * NU_PER_USD / 100.0) * 100) or 100 for n in nums[:2]]
        c.nu_from = nu[0] if nu else 0
        c.nu_to = nu[1] if len(nu) > 1 else None
        c.save(update_fields=["nu_from", "nu_to"])


class Migration(migrations.Migration):
    dependencies = [("core", "0012_home_video_upload")]

    operations = [
        migrations.AddField("costitem", "nu_from", models.PositiveIntegerField(default=0, verbose_name="From (Nu.)"),
                            preserve_default=False),
        migrations.AddField("costitem", "nu_to", models.PositiveIntegerField(blank=True, null=True, verbose_name="To (Nu.)")),
        migrations.RunPython(to_nu, migrations.RunPython.noop),
        migrations.RemoveField("costitem", "per_month"),
        migrations.CreateModel(
            name="CurrencyRates",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rates", models.JSONField(default=dict)),
                ("rates_date", models.DateTimeField(blank=True, null=True)),
                ("fetched_at", models.DateTimeField(blank=True, null=True)),
                ("tried_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"verbose_name": "currency rates", "verbose_name_plural": "currency rates"},
        ),
    ]
