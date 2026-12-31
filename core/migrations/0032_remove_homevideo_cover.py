from django.db import migrations


def delete_cover_files(apps, schema_editor):
    """The cover picture was removed (December 2026: the home page shows the real player); its file goes too."""
    HomeVideo = apps.get_model("core", "HomeVideo")
    for v in HomeVideo.objects.exclude(cover=""):
        try:
            v.cover.storage.delete(v.cover.name)
        except OSError:
            pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0031_home_video_channel_link"),
    ]

    operations = [
        migrations.RunPython(delete_cover_files, migrations.RunPython.noop),
        migrations.RemoveField(model_name="homevideo", name="cover"),
    ]
