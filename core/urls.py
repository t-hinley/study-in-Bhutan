from django.urls import path, register_converter

from . import content, views


class SectionConverter:
    """Only the gateway sections' addresses (content.SECTION_SLUGS), so other addresses are never caught."""
    regex = "|".join(content.SECTION_SLUGS)

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(SectionConverter, "section")

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("programs/", views.programs, name="programs"),
    path("programs/<slug:slug>/", views.area, name="area"),
    path("programs/<slug:slug>/photo/", views.area_photo, name="area_photo"),  # a study area; old program addresses redirect
    path("colleges/<slug:slug>/", views.institution, name="institution"),
    path("video/", views.home_video_file, name="home_video_file"),
    path("colleges/<slug:slug>/logo/", views.institution_logo, name="institution_logo"),
    path("colleges/<slug:slug>/photo/", views.institution_photo, name="institution_photo"),
    path("slides/<int:pk>/photo/", views.slide_photo, name="slide_photo"),
    path("home-photo/", views.home_photo, name="home_photo"),
    path("international-students/photo/", views.intl_photo, name="intl_photo"),
    path("promotion/photo/", views.home_promo_photo, name="home_promo_photo"),
    path("slides/<int:pk>/video/", views.slide_video, name="slide_video"),
    path("international-students/", views.international, name="international"),
    path("contact/", views.contact, name="contact"),
    path("apply/", views.old_form_page),  # the old enquiry form (removed December 2026)
    path("thank-you/", views.old_form_page),
    path("faq/", views.faq, name="faq"),
    path("privacy/", views.privacy, name="privacy"),
    path("news-and-events/", views.news, name="news"),
    path("news-and-events/header-photo/", views.news_header_photo, name="news_header_photo"),
    path("news-and-events/<slug:slug>/", views.news_item, name="news_item"),
    path("news-and-events/<slug:slug>/photo/", views.news_photo, name="news_photo"),
    path("student-stories/", views.stories, name="stories"),
    path("student-stories/<slug:slug>/", views.story, name="story"),
    path("student-stories/<slug:slug>/photo/", views.story_photo, name="story_photo"),
    # Gateway sections and their information pages (design option A, December 2026).
    path("<section:slug>/", views.section, name="section"),
    path("<section:section>/<slug:slug>/", views.info_page, name="info_page"),
]
