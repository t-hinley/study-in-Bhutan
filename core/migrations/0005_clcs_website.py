"""CLCS's website moved: point its "Programs on the CLCS website" link to the new address.
Only a college still on the old address is changed (an address set by hand in the admin stays)."""
from django.db import migrations

OLD = ("https://www.clcs.edu.bt", "https://www.clcs.edu.bt/", "http://www.clcs.edu.bt", "https://clcs.edu.bt")
NEW = "https://www.tchs.edu.bt/academics"


def forwards(apps, schema_editor):
    apps.get_model("core", "Institution").objects.filter(website_url__in=OLD).update(website_url=NEW)


def backwards(apps, schema_editor):
    apps.get_model("core", "Institution").objects.filter(website_url=NEW).update(website_url=OLD[0])


class Migration(migrations.Migration):
    dependencies = [("core", "0004_institution_logo")]
    operations = [migrations.RunPython(forwards, backwards)]
