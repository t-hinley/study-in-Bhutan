from django.db import migrations, models

GUESS = {"Do I need to speak Dzongkha?": "studying", "When are the intakes?": "applying",
         "Can I work while studying?": "visa", "Does it cost anything to apply through you?": "applying",
         "Are there scholarships?": "costs"}


def guess(apps, schema_editor):
    Faq = apps.get_model("core", "Faq")
    for f in Faq.objects.all():
        if f.question in GUESS:
            f.category = GUESS[f.question]
            f.save(update_fields=["category"])


class Migration(migrations.Migration):
    dependencies = [("core", "0035_news_and_stories")]
    operations = [
        migrations.AddField(model_name="faq", name="category", field=models.CharField(
            choices=[("studying", "Studying in Bhutan"), ("applying", "Applying"), ("costs", "Costs and scholarships"),
                     ("visa", "Visa and arrival"), ("life", "Student life")], default="studying", max_length=20)),
        migrations.RunPython(guess, migrations.RunPython.noop),
    ]
