from django.db import migrations, models

# Tones dropped by this migration, and what a row holding one becomes. Spelled out
# here rather than imported: a migration has to keep working after the model moves on.
RETIRED_TONES = {'cobalt': 'sky', 'teal': 'sky', 'green': 'lime', 'purple': 'orange'}


def carry_tones_over(apps, schema_editor):
    """Give every existing line the colour it is showing right now.

    Until this migration the colour came from the category, so reading it back off
    the category is what keeps the two boards looking unchanged. Rows whose category
    was NULL — prod's two mentor lines — keep the gold default. Categories on a tone
    that no longer exists move to its replacement in the same pass, and the lines are
    filled BEFORE that so they inherit the old colour's replacement too.
    """
    StudentAchievement = apps.get_model('judge', 'StudentAchievement')
    MentorAchievement = apps.get_model('judge', 'MentorAchievement')
    AwardCategory = apps.get_model('judge', 'AwardCategory')

    for model in (StudentAchievement, MentorAchievement):
        for achievement in model.objects.select_related('category').iterator():
            tone = achievement.category.tone if achievement.category_id else 'gold'
            achievement.tone = RETIRED_TONES.get(tone, tone)
            achievement.save(update_fields=['tone'])

    for old, new in RETIRED_TONES.items():
        AwardCategory.objects.filter(tone=old).update(tone=new)


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0243_csat_mentor_award_lines'),
    ]

    operations = [
        migrations.AddField(
            model_name='studentachievement',
            name='tone',
            field=models.CharField(choices=[('gold', 'gold'), ('silver', 'silver'), ('bronze', 'bronze'),
                                            ('lime', 'lime'), ('orange', 'orange'), ('sky', 'sky blue')],
                                   default='gold', max_length=10, verbose_name='colour',
                                   help_text='The colour of this line, chosen per achievement — it does not '
                                             'have to follow the category. The first line also colours the '
                                             "card's left edge."),
        ),
        migrations.AddField(
            model_name='mentorachievement',
            name='tone',
            field=models.CharField(choices=[('gold', 'gold'), ('silver', 'silver'), ('bronze', 'bronze'),
                                            ('lime', 'lime'), ('orange', 'orange'), ('sky', 'sky blue')],
                                   default='gold', max_length=10, verbose_name='colour',
                                   help_text='The colour of this line, the same six the student board uses.'),
        ),
        migrations.RunPython(carry_tones_over, migrations.RunPython.noop, elidable=True),
        migrations.AlterField(
            model_name='awardcategory',
            name='tone',
            field=models.CharField(choices=[('gold', 'gold'), ('silver', 'silver'), ('bronze', 'bronze'),
                                            ('lime', 'lime'), ('orange', 'orange'), ('sky', 'sky blue')],
                                   default='gold', max_length=10, verbose_name='colour',
                                   help_text="Colours this category's number in the tally strip above the "
                                             'board. The achievement lines are not affected — each one picks '
                                             'its own colour.'),
        ),
        migrations.AlterField(
            model_name='studentachievement',
            name='category',
            field=models.ForeignKey(blank=True, null=True, on_delete=models.SET_NULL,
                                    related_name='achievements', to='judge.awardcategory',
                                    verbose_name='category',
                                    help_text="Which prize this is. It adds one to that category's number in "
                                              'the strip above the board; it does not set the colour.'),
        ),
        migrations.RemoveField(
            model_name='mentorachievement',
            name='category',
        ),
    ]
