"""Admin lists in SD Education's design: quick tabs + a filter bar above the list instead of Django's filter
column, the orange Add button top right, "Show [10/20/40/50] per page" remembered per list
(core/list_filters.py, templates/admin/filterbar_change_list.html, admin_ui.js `data-nav` / `data-live-search`)."""

from django.http import HttpResponseRedirect


class FilterBarMixin:
    change_list_template = "admin/filterbar_change_list.html"
    primary_filters = ()
    filter_titles = {}
    list_tabs = (("All", {}, ""),)
    list_title = ""
    list_subtitle = ""
    search_placeholder = "Search…"
    add_label = ""
    date_hierarchy = None
    per_page_choices = (10, 20, 40, 50)
    list_per_page = 10

    def get_list_tabs(self, request):
        return self.list_tabs

    def _per_page_key(self):
        return f"sd_per_page:{self.opts.label_lower}"

    def per_page(self, request):
        n = request.session.get(self._per_page_key())
        return n if n in self.per_page_choices else self.list_per_page

    def changelist_view(self, request, extra_context=None):
        from . import list_filters
        extra = dict(extra_context or {})
        if "per" in request.GET:  # save the choice, then come back without ?per= (Django would read it as a filter)
            try:
                n = int(request.GET["per"])
            except ValueError:
                n = None
            if n in self.per_page_choices:
                request.session[self._per_page_key()] = n
            rest = request.GET.copy()
            rest.pop("per")
            rest.pop("p", None)
            return HttpResponseRedirect(request.path + (f"?{rest.urlencode()}" if rest else ""))
        current, rest = self.per_page(request), request.GET.copy()
        rest.pop("p", None)
        options = []
        for n in self.per_page_choices:
            rest["per"] = n
            options.append({"n": n, "url": f"?{rest.urlencode()}", "on": n == current})
        extra["fb_per_page"] = options
        response = super().changelist_view(request, extra)
        cl = response.context_data.get("cl") if hasattr(response, "context_data") else None
        if cl is not None:
            response.context_data.update(list_filters.build(request, self, cl))
        return response

    def get_changelist(self, request, **kwargs):
        base = super().get_changelist(request, **kwargs)
        per = self.per_page(request)

        class PerPageChangeList(base):
            def get_results(self, request):
                self.list_per_page = per
                super().get_results(request)

        return PerPageChangeList
