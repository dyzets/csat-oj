from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from judge.models import StudentAward


def photo_thumbnail(obj):
    if obj and obj.photo:
        return format_html('<img src="{}" style="height: 90px; border-radius: 8px;">', obj.photo.url)
    return _('(none)')


class StudentAwardInline(admin.TabularInline):
    model = StudentAward
    fields = ('photo', 'photo_preview', 'caption', 'order', 'is_visible')
    readonly_fields = ('photo_preview',)
    extra = 1

    @admin.display(description=_('photo'))
    def photo_preview(self, obj):
        return photo_thumbnail(obj)


class AwardCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'award_count', 'order', 'is_visible')
    list_display_links = ('name',)
    list_editable = ('order', 'is_visible')
    search_fields = ('name',)
    fields = ('name', 'order', 'is_visible')
    inlines = [StudentAwardInline]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('awards')

    @admin.display(description=_('photos'))
    def award_count(self, obj):
        return obj.awards.count()


class StudentAwardAdmin(admin.ModelAdmin):
    list_display = ('photo_preview', '__str__', 'category', 'order', 'is_visible')
    list_display_links = ('photo_preview', '__str__')
    list_editable = ('category', 'order', 'is_visible')
    list_filter = ('category',)
    search_fields = ('caption',)
    fields = ('category', 'photo', 'photo_preview', 'caption', 'order', 'is_visible')
    readonly_fields = ('photo_preview',)

    @admin.display(description=_('photo'))
    def photo_preview(self, obj):
        return photo_thumbnail(obj)
