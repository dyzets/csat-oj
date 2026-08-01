# Mentor achievements stop being icon-tagged one-liners and become award lines
# like the student board's: each one points at an AwardCategory, which colours
# it. The decorative `badges` chips under the portrait go with them.

from django.db import migrations, models
import django.db.models.deletion

# What the three old icons stood for, as a category tone.
ICON_TONES = {'trophy': 'gold', 'medal': 'bronze', 'badge': 'cobalt'}


def carry_icons_over(apps, schema_editor):
    """Point each achievement at the visible category whose tone its icon meant."""
    AwardCategory = apps.get_model('judge', 'AwardCategory')
    MentorAchievement = apps.get_model('judge', 'MentorAchievement')

    by_tone = {}
    for category in AwardCategory.objects.filter(is_visible=True).order_by('order', 'id'):
        by_tone.setdefault(category.tone, category)
    if not by_tone:
        return

    for achievement in MentorAchievement.objects.all():
        category = by_tone.get(ICON_TONES.get(achievement.icon))
        if category is not None:
            MentorAchievement.objects.filter(pk=achievement.pk).update(category=category)


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0242_csat_award_by_achievement'),
    ]

    operations = [
        migrations.AddField(
            model_name='mentorachievement',
            name='category',
            field=models.ForeignKey(blank=True, help_text='Which prize this is — the same categories the student board uses. It sets the colour of the line.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='mentor_achievements', to='judge.awardcategory', verbose_name='category'),
        ),
        migrations.RunPython(carry_icons_over, migrations.RunPython.noop, elidable=True),
        migrations.RemoveField(
            model_name='mentorachievement',
            name='icon',
        ),
        migrations.RemoveField(
            model_name='mentor',
            name='badges',
        ),
    ]
