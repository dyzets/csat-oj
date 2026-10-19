from django.db import models
from django.utils.translation import gettext_lazy as _

from judge.models.award import TONES, TONE_GOLD, frame_tone_for

__all__ = ['Mentor', 'MentorAchievement', 'MentorArticle']


class Mentor(models.Model):
    name = models.CharField(max_length=100, verbose_name=_('name'))
    photo = models.ImageField(upload_to='mentors', verbose_name=_('photo'), blank=True,
                              help_text=_('Portrait, ideally square or 3:4.'))
    education = models.CharField(max_length=200, verbose_name=_('education'), blank=True,
                                 help_text=_('Shown in blue under the name, e.g. school / university.'))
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
    def frame_tone(self):
        """The card frame, same rule as a student card: a brand hue, stable per row."""
        return frame_tone_for(self.pk)


class MentorAchievement(models.Model):
    mentor = models.ForeignKey(Mentor, related_name='achievements', on_delete=models.CASCADE,
                               verbose_name=_('mentor'))
    text = models.CharField(max_length=200, verbose_name=_('achievement'))
    # Mentor lines were never counted in the board tally, so the category they used
    # to point at existed only to carry this colour: the field replaces it outright.
    tone = models.CharField(max_length=10, verbose_name=_('colour'), choices=TONES, default=TONE_GOLD,
                            help_text=_('The colour of this line, the same six the student board uses.'))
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
