from django.db.models import Prefetch
from django.views.generic import ListView

from judge.models import AwardCategory, StudentAward


class AwardList(ListView):
    model = AwardCategory
    context_object_name = 'categories'
    template_name = 'awards.html'

    def get_queryset(self):
        return AwardCategory.objects.filter(is_visible=True).prefetch_related(
            Prefetch('awards', queryset=StudentAward.objects.filter(is_visible=True)),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Thành tích học viên'

        sections = [{'name': category.name, 'awards': awards}
                    for category in context['categories']
                    for awards in [list(category.awards.all())] if awards]
        # Photos not filed under a category still show up, in a trailing untitled section.
        uncategorized = list(StudentAward.objects.filter(is_visible=True, category__isnull=True))
        if uncategorized:
            sections.append({'name': None, 'awards': uncategorized})
        context['sections'] = sections
        return context
