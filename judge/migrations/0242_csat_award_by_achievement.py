# The board stops being a list of sections: the category moves off the student
# and onto each achievement, so one student can hold prizes of several kinds.
# Order matters here — the new column is filled from the old ones BEFORE they go.

import django.db.models.deletion
from django.db import migrations, models


def carry_categories_over(apps, schema_editor):
    """Each achievement inherits its student's old category.

    An achievement that used to carry a tone of its own keeps that colour when a
    visible category with the same tone exists — that is what the tone meant.
    """
    AwardCategory = apps.get_model('judge', 'AwardCategory')
    StudentAchievement = apps.get_model('judge', 'StudentAchievement')

    by_tone = {}
    for category in AwardCategory.objects.filter(is_visible=True).order_by('order', 'id'):
        by_tone.setdefault(category.tone, category)

    for achievement in StudentAchievement.objects.select_related('student').all():
        category = by_tone.get(achievement.tone) or achievement.student.category
        if category is not None:
            StudentAchievement.objects.filter(pk=achievement.pk).update(category=category)


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0241_csat_problem_tag_single_field'),
    ]

    operations = [
        migrations.AddField(
            model_name='studentachievement',
            name='category',
            field=models.ForeignKey(blank=True, help_text="Which prize this is. It sets the colour of the line and adds one to that category's number in the strip above the board.", null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='achievements', to='judge.awardcategory', verbose_name='category'),
        ),
        migrations.RunPython(carry_categories_over, migrations.RunPython.noop, elidable=True),
        migrations.RemoveField(
            model_name='honoredstudent',
            name='category',
        ),
        migrations.RemoveField(
            model_name='studentachievement',
            name='tone',
        ),
        migrations.AlterField(
            model_name='awardcategory',
            name='name',
            field=models.CharField(help_text='The kind of prize, e.g. "Giải HSG quốc gia". Shown in the tally strip above the board with the number of achievements in it.', max_length=100, verbose_name='name'),
        ),
        migrations.AlterField(
            model_name='awardcategory',
            name='tone',
            field=models.CharField(choices=[('gold', 'gold — first prize'), ('silver', 'silver — second prize'), ('bronze', 'bronze — third prize'), ('cobalt', 'blue — consolation / qualifier'), ('purple', 'purple — special award'), ('green', 'green — entrance exam')], default='gold', help_text='Colours every achievement line filed under this category, and the card of a student whose first achievement is one of them.', max_length=10, verbose_name='colour'),
        ),
    ]
