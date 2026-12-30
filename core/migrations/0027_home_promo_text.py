from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0026_home_promo")]

    operations = [
        migrations.AlterField(model_name="homepromo", name="text",
                              field=models.TextField(blank=True, max_length=300, verbose_name="Text")),
    ]
