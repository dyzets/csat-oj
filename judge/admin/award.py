from django.contrib import admin
from django.db.models import Count, Q
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from judge.models import StudentAchievement


def photo_thumbnail(obj):
    if obj and obj.photo:
        return format_html('<img src="{}" style="height: 90px; width: 90px; object-fit: cover; '
                           'border-radius: 12px;">', obj.photo.url)
    return _('(none)')


class AwardCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'tone', 'achievement_count', 'order', 'is_visible')
    list_display_links = ('name',)
    list_editable = ('order', 'is_visible')
    list_filter = ('tone',)
    search_fields = ('name',)
    fields = ('name', 'tone', 'order', 'is_visible')

    def get_queryset(self, request):
        # Matches what the page tallies: achievements of students that are actually shown.
        return super().get_queryset(request).annotate(
            shown_achievements=Count('achievements', filter=Q(achievements__student__is_visible=True)),
        )

    @admin.display(description=_('achievements on the board'), ordering='shown_achievements')
    def achievement_count(self, obj):
        return obj.shown_achievements


class StudentAchievementInline(admin.TabularInline):
    model = StudentAchievement
    fields = ('description', 'category', 'tone', 'order')
    extra = 1


class HonoredStudentAdmin(admin.ModelAdmin):
    list_display = ('photo_preview', '__str__', 'school', 'achievement_list', 'order', 'is_visible')
    list_display_links = ('photo_preview', '__str__')
    list_editable = ('order', 'is_visible')
    list_filter = ('achievements__category', 'is_visible')
    search_fields = ('student_name', 'school', 'caption', 'achievements__description')
    fieldsets = (
        (None, {'fields': ('photo', 'photo_preview')}),
        (_('Student'), {'fields': ('student_name', 'school')}),
        (_('Display'), {'fields': ('caption', 'order', 'is_visible')}),
    )
    readonly_fields = ('photo_preview',)
    inlines = [StudentAchievementInline]

    def get_queryset(self, request):
        # distinct(): filtering on achievements__category joins one row per achievement.
        return super().get_queryset(request).prefetch_related('achievements__category').distinct()

    @admin.display(description=_('photo'))
    def photo_preview(self, obj):
        return photo_thumbnail(obj)

    @admin.display(description=_('achievements'))
    def achievement_list(self, obj):
        achievements = list(obj.achievements.all())
        return format_html('<br>'.join(['{}'] * len(achievements)),
                           *['%s — %s' % (achievement.category.name, achievement.description)
                             if achievement.category else achievement.description
                             for achievement in achievements])
