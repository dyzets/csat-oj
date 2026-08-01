from django.db.models import Count, Q
from django.views.generic import ListView

from judge.models import AwardCategory, HonoredStudent


class AwardList(ListView):
    model = HonoredStudent
    context_object_name = 'students'
    template_name = 'awards.html'

    def get_queryset(self):
        # The card no longer reads the category — the colour is on the line itself —
        # so the achievements alone are enough; the tally below fetches its own rows.
        return HonoredStudent.objects.filter(is_visible=True).prefetch_related('achievements')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Thành tích học viên'

        # The tally counts achievements, not students: one student can hold several
        # prizes, and each of them belongs to exactly one category.
        context['tally'] = AwardCategory.objects.filter(is_visible=True).annotate(
            achievement_count=Count('achievements', filter=Q(achievements__student__is_visible=True)),
        ).filter(achievement_count__gt=0)
        return context
