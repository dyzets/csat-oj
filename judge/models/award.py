from django.db import models
from django.utils.translation import gettext_lazy as _

__all__ = ['AwardCategory', 'StudentAward']


class AwardCategory(models.Model):
    name = models.CharField(max_length=100, verbose_name=_('name'),
                            help_text=_('Heading shown above the photos, e.g. "Giải HSG quốc gia".'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))
    is_visible = models.BooleanField(default=True, verbose_name=_('publicly visible'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('award category')
        verbose_name_plural = _('award categories')

    def __str__(self):
        return self.name


class StudentAward(models.Model):
    category = models.ForeignKey(AwardCategory, verbose_name=_('category'), related_name='awards',
                                 on_delete=models.SET_NULL, null=True, blank=True,
                                 help_text=_('The section this photo is shown under.'))
    photo = models.ImageField(upload_to='awards', verbose_name=_('photo'),
                              help_text=_('The honor graphic — it should already contain the student name, '
                                          'school and achievement.'))
    caption = models.CharField(max_length=200, verbose_name=_('caption'), blank=True,
                               help_text=_('Optional, used in the admin list and as the image alt text.'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))
    is_visible = models.BooleanField(default=True, verbose_name=_('publicly visible'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('student award')
        verbose_name_plural = _('student awards')

    def __str__(self):
        return self.caption or 'Ảnh vinh danh #%d' % self.pk
