from django.db import models
from django.utils.translation import gettext_lazy as _

__all__ = ['Mentor', 'MentorAchievement', 'MentorArticle']


class Mentor(models.Model):
    name = models.CharField(max_length=100, verbose_name=_('name'))
    photo = models.ImageField(upload_to='mentors', verbose_name=_('photo'), blank=True,
                              help_text=_('Portrait, ideally square or 3:4.'))
    education = models.CharField(max_length=200, verbose_name=_('education'), blank=True,
                                 help_text=_('Shown in blue under the name, e.g. school / university.'))
    badges = models.CharField(max_length=300, verbose_name=_('badges'), blank=True,
                              help_text=_('Comma-separated chips, e.g. "VOI, APIO, 30/4, ICPC".'))
    quote = models.CharField(max_length=200, verbose_name=_('quote'), blank=True,
                             help_text=_('Short line shown in quotes, e.g. teaching experience.'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))
    is_visible = models.BooleanField(default=True, verbose_name=_('publicly visible'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('mentor')
        verbose_name_plural = _('mentors')

    def __str__(self):
        return self.name

    @property
    def badge_list(self):
        return [chip.strip() for chip in self.badges.split(',') if chip.strip()]


class MentorAchievement(models.Model):
    ICON_CHOICES = (
        ('trophy', _('gold trophy')),
        ('medal', _('orange medal')),
        ('badge', _('blue badge')),
    )

    mentor = models.ForeignKey(Mentor, related_name='achievements', on_delete=models.CASCADE,
                               verbose_name=_('mentor'))
    text = models.CharField(max_length=200, verbose_name=_('achievement'))
    icon = models.CharField(max_length=10, choices=ICON_CHOICES, default='badge', verbose_name=_('icon'))
    order = models.PositiveIntegerField(default=0, verbose_name=_('order'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('mentor achievement')
        verbose_name_plural = _('mentor achievements')

    def __str__(self):
        return self.text


class MentorArticle(models.Model):
    mentor = models.ForeignKey(Mentor, related_name='articles', on_delete=models.CASCADE,
                               verbose_name=_('mentor'))
    title = models.CharField(max_length=200, verbose_name=_('title'))
    url = models.URLField(verbose_name=_('link'), blank=True)
    image = models.ImageField(upload_to='mentors/articles', verbose_name=_('thumbnail'), blank=True)
    order = models.PositiveIntegerField(default=0, verbose_name=_('order'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('mentor press article')
        verbose_name_plural = _('mentor press articles')

    def __str__(self):
        return self.title
