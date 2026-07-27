from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from judge.models import MentorAchievement, MentorArticle


class MentorAchievementInline(admin.TabularInline):
    model = MentorAchievement
    extra = 1
    fields = ('text', 'icon', 'order')


class MentorArticleInline(admin.TabularInline):
    model = MentorArticle
    extra = 1
    fields = ('title', 'url', 'image', 'order')


class MentorAdmin(admin.ModelAdmin):
    list_display = ('name', 'education', 'order', 'is_visible', 'photo_preview')
    list_editable = ('order', 'is_visible')
    search_fields = ('name',)
    fields = ('name', 'photo', 'photo_preview', 'education', 'badges', 'quote', 'order', 'is_visible')
    readonly_fields = ('photo_preview',)
    inlines = (MentorAchievementInline, MentorArticleInline)

    @admin.display(description=_('photo'))
    def photo_preview(self, obj):
        if obj and obj.photo:
            return format_html('<img src="{}" style="height: 60px; border-radius: 8px;">', obj.photo.url)
        return _('(none)')
