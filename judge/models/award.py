from django.db import models
from django.utils.translation import gettext_lazy as _

__all__ = ['AwardCategory', 'HonoredStudent', 'StudentAchievement']

# The six line colours. Every achievement picks its own and a category picks one
# for its cell in the tally strip; the two are independent, so one student can show
# a gold line and a lime one under the very same category.
TONE_GOLD = 'gold'
TONE_SILVER = 'silver'
TONE_BRONZE = 'bronze'
TONE_LIME = 'lime'
TONE_ORANGE = 'orange'
TONE_SKY = 'sky'
TONES = (
    (TONE_GOLD, _('gold')),
    (TONE_SILVER, _('silver')),
    (TONE_BRONZE, _('bronze')),
    (TONE_LIME, _('lime')),
    (TONE_ORANGE, _('orange')),
    (TONE_SKY, _('sky blue')),
)

# The card frame — its left stripe and the hairline around it — is deliberately NOT
# a prize colour: every card gets one of the eight brand hues so a wall of gold
# awards still reads as a varied board. Picked from the row id, so a card keeps the
# same frame on every page load; a fresh random each request would make the grid
# flicker between visits. Mentor cards run off the same list.
FRAME_TONES = ('sky', 'cobalt', 'teal', 'green', 'lime', 'gold', 'orange', 'purple')


def frame_tone_for(pk):
    """The frame colour of row `pk`.

    7 is coprime with the 8 colours, so consecutive ids never land on the same hue
    and the whole palette is used before any of it repeats.
    """
    return FRAME_TONES[(pk or 0) * 7 % len(FRAME_TONES)]


class AwardCategory(models.Model):
    """A kind of prize. Achievements point at one; the board tallies them by it."""

    name = models.CharField(max_length=100, verbose_name=_('name'),
                            help_text=_('The kind of prize, e.g. "Giải HSG quốc gia". Shown in the tally '
                                        'strip above the board with the number of achievements in it.'))
    tone = models.CharField(max_length=10, verbose_name=_('colour'), choices=TONES, default=TONE_GOLD,
                            help_text=_('Colours this category\'s number in the tally strip above the board. '
                                        'The achievement lines are not affected — each one picks its own '
                                        'colour.'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))
    is_visible = models.BooleanField(default=True, verbose_name=_('publicly visible'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('award category')
        verbose_name_plural = _('award categories')

    def __str__(self):
        return self.name


class HonoredStudent(models.Model):
    photo = models.ImageField(upload_to='awards', verbose_name=_('photo'),
                              help_text=_('The student photo, shown in the frame on the left of the card. '
                                          'A square crop looks best.'))
    student_name = models.CharField(max_length=100, verbose_name=_('student name'), blank=True,
                                    help_text=_('Leave empty only for a legacy honor graphic that already '
                                                'carries the name — such a photo is then shown on its own.'))
    school = models.CharField(max_length=150, verbose_name=_('school'), blank=True,
                              help_text=_('e.g. "THPT Chuyên Nguyễn Du - Đắk Lắk".'))
    caption = models.CharField(max_length=200, verbose_name=_('caption'), blank=True,
                               help_text=_('Optional, used as the image alt text.'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))
    is_visible = models.BooleanField(default=True, verbose_name=_('publicly visible'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('honored student')
        verbose_name_plural = _('honored students')

    def __str__(self):
        return self.student_name or self.caption or 'Ảnh vinh danh #%d' % self.pk

    @property
    def tone(self):
        """The card accent: the colour of the first achievement line."""
        for achievement in self.achievements.all():
            return achievement.tone
        return TONE_GOLD

    @property
    def frame_tone(self):
        """The card frame: one of the brand hues, stable per student."""
        return frame_tone_for(self.pk)


class StudentAchievement(models.Model):
    student = models.ForeignKey(HonoredStudent, verbose_name=_('student'), related_name='achievements',
                                on_delete=models.CASCADE)
    category = models.ForeignKey(AwardCategory, verbose_name=_('category'), related_name='achievements',
                                 on_delete=models.SET_NULL, null=True, blank=True,
                                 help_text=_('Which prize this is. It adds one to that category\'s number in '
                                             'the strip above the board; it does not set the colour.'))
    description = models.CharField(max_length=200, verbose_name=_('achievement'),
                                   help_text=_('One line, e.g. "Giải nhất HSG quốc gia môn Tin học 2025".'))
    tone = models.CharField(max_length=10, verbose_name=_('colour'), choices=TONES, default=TONE_GOLD,
                            help_text=_('The colour of this line, chosen per achievement — it does not have '
                                        'to follow the category. The first line also colours the card\'s '
                                        'left edge.'))
    order = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_('order'))

    class Meta:
        ordering = ['order', 'id']
        verbose_name = _('achievement')
        verbose_name_plural = _('achievements')

    def __str__(self):
        return self.description
