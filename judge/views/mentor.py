from django.views.generic import ListView

from judge.models import Mentor


class MentorList(ListView):
    model = Mentor
    context_object_name = 'mentors'
    template_name = 'mentors.html'

    def get_queryset(self):
        return Mentor.objects.filter(is_visible=True) \
                             .prefetch_related('achievements', 'articles')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Đội ngũ Gia sư'
        context['head_nav'] = [{'href': '#mentor-%d' % mentor.id, 'label': mentor.name}
                               for mentor in context['mentors']]
        return context
