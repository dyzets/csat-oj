from django.db import migrations, models

TONE_CHOICES = [('gold', 'gold — first prize'), ('silver', 'silver — second prize'),
                ('bronze', 'bronze — third prize'), ('cobalt', 'blue — consolation / qualifier'),
                ('purple', 'purple — special award'), ('green', 'green — entrance exam')]


def tone_from_first_achievement(apps, schema_editor):
    # The card accent used to be read off the first achievement; keep every existing
    # card looking exactly as it does now by copying that colour onto the student.
    HonoredStudent = apps.get_model('judge', 'HonoredStudent')
    for student in HonoredStudent.objects.prefetch_related('achievements'):
        first = student.achievements.first()
        if first is not None and first.tone != student.tone:
            student.tone = first.tone
            student.save(update_fields=['tone'])


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0236_csat_award_redesign'),
    ]

    operations = [
        migrations.AddField(
            model_name='honoredstudent',
            name='tone',
            field=models.CharField(choices=TONE_CHOICES, default='gold',
                                   help_text='Frames the photo and stripes the card.',
                                   max_length=10, verbose_name='colour'),
        ),
        migrations.AlterField(
            model_name='honoredstudent',
            name='photo',
            field=models.ImageField(help_text='The student photo, shown in the frame on the left of the card. '
                                              'A portrait crop looks best.',
                                    upload_to='awards', verbose_name='photo'),
        ),
        migrations.RunPython(tone_from_first_achievement, migrations.RunPython.noop, elidable=True),
    ]
