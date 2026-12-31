from django.db import migrations

# The first information pages, as empty drafts (switched off): staff write them in the admin. Copied here so the
# migration doesn't change if core.content.DRAFT_PAGES does later.
DRAFTS = [
    ("study", "education-system", "Education system in Bhutan", "How schooling, colleges and universities are organised in Bhutan."),
    ("study", "scholarships", "Scholarships", "Scholarships and fee support open to international students."),
    ("plan-and-apply", "admission-requirements", "Admission requirements", "What you need to apply: qualifications, English and documents."),
    ("plan-and-apply", "visa-and-immigration", "Visa and immigration", "Student visas, permits and the steps to follow."),
    ("plan-and-apply", "before-you-arrive", "Before you arrive", "A checklist for the weeks before you travel to Bhutan."),
    ("plan-and-apply", "after-you-arrive", "After you arrive", "Your first weeks: registration, settling in and support."),
    ("student-life", "accommodation", "Accommodation", "Hostels on campus and renting nearby."),
    ("student-life", "transport", "Transport", "Getting to Bhutan and getting around."),
    ("student-life", "insurance", "Insurance", "The health and travel cover you need."),
    ("educational-tours", "study-visits", "Study visits", "Short visits to Bhutanese colleges for school and university groups."),
    ("educational-tours", "student-exchange", "Student exchange", "Exchange programmes between Bhutanese and overseas institutions."),
    ("educational-tours", "cultural-immersion", "Cultural immersion", "Learning programmes built around Bhutan's culture and way of life."),
    ("educational-tours", "research-visits", "Research visits", "Research stays and fieldwork in Bhutan."),
    ("partner-with-us", "for-institutions", "For Bhutanese institutions", "Reach international students and partners through Study in Bhutan."),
    ("partner-with-us", "for-education-agents", "For education agents", "Work with us to bring students to Bhutan's colleges."),
    ("partner-with-us", "for-global-partners", "For global partners", "Exchanges, tours and research collaboration with Bhutan."),
]


def add(apps, schema_editor):
    InfoPage = apps.get_model("core", "InfoPage")
    for i, (section, slug, title, summary) in enumerate(DRAFTS):
        InfoPage.objects.get_or_create(section=section, slug=slug, defaults={
            "title": title, "summary": summary, "sort_order": 10 * (i + 1), "is_active": False})


def remove(apps, schema_editor):
    InfoPage = apps.get_model("core", "InfoPage")
    for section, slug, _, _ in DRAFTS:
        InfoPage.objects.filter(section=section, slug=slug, body="").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0033_infopage")]
    operations = [migrations.RunPython(add, remove)]
