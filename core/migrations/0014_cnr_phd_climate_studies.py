"""Adds CNR's Doctor of Philosophy in Climate Studies (listed on RUB's programme pages, rub.edu.bt, December 2026), so
the PhD level shows on the website. Only where CNR is in the database and the program isn't there yet. Duration,
intakes and fees aren't given by RUB: left empty, "checked with the college" off."""
from django.db import migrations
from django.db.models import Q

NAME = "Doctor of Philosophy in Climate Studies"


def add(apps, schema_editor):
    Institution = apps.get_model("core", "Institution")
    Program = apps.get_model("core", "Program")
    cnr = Institution.objects.filter(Q(slug="cnr") | Q(name="College of Natural Resources")).first()
    if cnr is None or Program.objects.filter(institution=cnr, name=NAME).exists():
        return
    base, slug, n = "cnr-doctor-of-philosophy-in-climate-studies", "cnr-doctor-of-philosophy-in-climate-studies", 2
    while Program.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    Program.objects.create(institution=cnr, name=NAME, level="PhD", field="Environment & agriculture",
                           is_active=True, details_confirmed=False, slug=slug)


def remove(apps, schema_editor):
    apps.get_model("core", "Program").objects.filter(name=NAME, institution__slug="cnr").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0013_living_costs_in_nu")]
    operations = [migrations.RunPython(add, remove)]
