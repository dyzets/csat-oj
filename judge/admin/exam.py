from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import ModelForm
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from reversion.admin import VersionAdmin

from judge.models import ExamCategory, ExamTag, ExamTagProblemPoint
from judge.utils.views import NoBatchDeleteMixin
from judge.widgets import AdminSelect2Widget


def _parse_bulk_names(raw_text):
    names = []
    seen = set()
    for line in (raw_text or '').splitlines():
        name = line.strip()
        if not name:
            continue
        normalized = name.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        names.append(name)
    return names


class BulkLookupAdminForm(ModelForm):
    """Shared behaviour for the lookup tables behind the list page filters.

    A lookup row is just a name plus ordering, and they are filled in batches,
    so the add form accepts one name per line and creates the rest behind the
    first one.
    """
    bulk_names = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 8}))

    missing_name_error = _('Please provide a name or fill the bulk box.')

    def clean(self):
        cleaned_data = super(BulkLookupAdminForm, self).clean()
        bulk_lines = _parse_bulk_names(cleaned_data.get('bulk_names'))

        name = (cleaned_data.get('name') or '').strip()
        if not name and bulk_lines:
            name = bulk_lines[0]
            cleaned_data['name'] = name

        if not name:
            raise ValidationError(self.missing_name_error)

        # Allow "add" with an existing first line in bulk mode by mapping to the existing row.
        if not self.instance.pk and bulk_lines:
            existing_primary = self._meta.model.objects.filter(name__iexact=name).only('id').first()
            if existing_primary is not None:
                self.instance.pk = existing_primary.pk
                self.instance._state.adding = False

        cleaned_data['bulk_lines'] = bulk_lines
        return cleaned_data


class BulkLookupAdmin(NoBatchDeleteMixin, VersionAdmin):
    list_display = ('name', 'sort_order', 'is_active')
    search_fields = ('name',)
    ordering = ('sort_order', 'name')
    list_filter = ('is_active',)

    fieldsets = (
        (None, {'fields': ('name', 'sort_order', 'is_active')}),
        (_('Bulk add'), {'fields': ('bulk_names',)}),
    )

    def save_model(self, request, obj, form, change):
        bulk_lines = form.cleaned_data.get('bulk_lines') or []
        if change or not bulk_lines:
            return super(BulkLookupAdmin, self).save_model(request, obj, form, change)

        model = type(obj)
        primary_name = (form.cleaned_data.get('name') or obj.name or '').strip()
        base_sort_order = int(form.cleaned_data.get('sort_order') or 0)
        base_is_active = bool(form.cleaned_data.get('is_active'))
        existing_primary = model.objects.filter(name__iexact=primary_name).first()
        if existing_primary is not None:
            obj.pk = existing_primary.pk
            obj.name = existing_primary.name
            obj._state.adding = False
        else:
            super(BulkLookupAdmin, self).save_model(request, obj, form, change)

        created_count = 0
        extra_index = 0
        for name in bulk_lines:
            if name.casefold() == primary_name.casefold():
                continue
            _row, created = model.objects.get_or_create(
                name=name,
                defaults={
                    'sort_order': base_sort_order + extra_index + 1,
                    'is_active': base_is_active,
                },
            )
            extra_index += 1
            if created:
                created_count += 1

        if created_count:
            self.message_user(request, _('Added %(count)d extra item(s).') % {'count': created_count})


class ExamCategoryAdminForm(BulkLookupAdminForm):
    name = forms.CharField(required=False, max_length=64, label=_('category name'))
    bulk_names = forms.CharField(
        required=False,
        label=_('Bulk category names'),
        widget=forms.Textarea(attrs={
            'rows': 8,
            'placeholder': 'HSG THCS\nHSG cap tinh\nTuyen sinh 10 Chuyen',
        }),
        help_text=_('One name per line. The first non-empty line is used for this form; '
                    'the remaining lines are created automatically.'),
    )

    missing_name_error = _('Please provide a category name or fill the bulk box.')

    class Meta:
        model = ExamCategory
        fields = ('name', 'sort_order', 'is_active')


class ExamCategoryAdmin(BulkLookupAdmin):
    form = ExamCategoryAdminForm


class ExamTagAdminForm(ModelForm):
    year = forms.TypedChoiceField(
        required=False,
        choices=(),
        coerce=int,
        empty_value=None,
        label=_('year'),
        widget=AdminSelect2Widget(attrs={'style': 'width: 100%;'}),
    )
    category = forms.ModelChoiceField(
        required=False,
        queryset=ExamCategory.objects.none(),
        label=_('category'),
        widget=AdminSelect2Widget(attrs={'style': 'width: 100%;'}),
    )
    new_category = forms.CharField(
        required=False,
        label=_('new category'),
        widget=forms.TextInput(attrs={'placeholder': _('Type a category name and save to create it')}),
        help_text=_('Optional. If filled, this category will be created automatically and selected.'),
    )

    class Meta:
        model = ExamTag
        fields = (
            'slug', 'name', 'expected_count', 'year', 'exam_date', 'exam_type',
            'category', 'status_note', 'is_public', 'sort_order',
        )

    def __init__(self, *args, **kwargs):
        super(ExamTagAdminForm, self).__init__(*args, **kwargs)

        current_year = timezone.now().year
        existing_years = list(ExamTag.objects.exclude(year__isnull=True).values_list('year', flat=True))
        floor_year = min(existing_years) if existing_years else current_year - 20
        floor_year = min(floor_year, current_year - 20)
        year_values = list(range(current_year, floor_year - 1, -1))
        current_value = getattr(self.instance, 'year', None)
        if current_value and current_value not in year_values:
            year_values.append(current_value)
            year_values.sort(reverse=True)
        self.fields['year'].choices = [('', '---------')] + [(year, str(year)) for year in year_values]

        category_filter = Q(is_active=True)
        current_category_id = getattr(self.instance, 'category_id', None)
        if current_category_id:
            category_filter |= Q(pk=current_category_id)
        self.fields['category'].queryset = ExamCategory.objects.filter(category_filter).order_by('sort_order', 'name')
        self.fields['category'].help_text = _('Manage this dropdown at Admin > Judge > Exam categories.')

    def clean_new_category(self):
        return (self.cleaned_data.get('new_category') or '').strip()

    def clean(self):
        cleaned_data = super(ExamTagAdminForm, self).clean()
        new_category = cleaned_data.get('new_category')
        if new_category:
            max_sort = ExamCategory.objects.order_by('-sort_order').values_list('sort_order', flat=True).first() or 0
            category, _created = ExamCategory.objects.get_or_create(
                name=new_category,
                defaults={'sort_order': max_sort + 1, 'is_active': True},
            )
            cleaned_data['category'] = category
        return cleaned_data


class ExamTagProblemPointInline(admin.TabularInline):
    model = ExamTagProblemPoint
    extra = 0
    autocomplete_fields = ('problem',)
    fields = ('problem', 'points', 'sort_order')
    ordering = ('sort_order', 'problem__code')


class ProblemExamTagInline(admin.TabularInline):
    """The same link seen from the problem side, so a problem can be filed into
    several exams without opening each exam page."""
    model = ExamTagProblemPoint
    extra = 0
    autocomplete_fields = ('exam_tag',)
    fields = ('exam_tag', 'points', 'sort_order')
    ordering = ('sort_order', 'exam_tag__name')
    verbose_name = _('exam')
    verbose_name_plural = _('exams containing this problem')


class ExamTagAdmin(NoBatchDeleteMixin, VersionAdmin):
    form = ExamTagAdminForm
    inlines = (ExamTagProblemPointInline,)

    fieldsets = (
        (None, {
            'fields': (
                'slug', 'name', 'expected_count', 'year', 'exam_date', 'exam_type',
                'category', 'new_category', 'status_note', 'is_public', 'sort_order',
            ),
        }),
    )
    list_display = (
        'slug', 'name', 'expected_count', 'year', 'exam_date', 'exam_type',
        'category', 'is_public', 'sort_order',
    )
    search_fields = ('slug', 'name', 'exam_type', 'category__name', 'status_note')
    ordering = ('-year', 'sort_order', 'name', 'slug')
    list_filter = ('is_public', 'year', 'exam_date', 'exam_type', 'category')
