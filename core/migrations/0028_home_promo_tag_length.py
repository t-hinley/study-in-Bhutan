from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0027_home_promo_text")]

    operations = [
        migrations.AlterField(model_name="homepromo", name="tag",
                              field=models.CharField(blank=True, default="Summer programme", max_length=80, verbose_name="Small label")),
    ]
