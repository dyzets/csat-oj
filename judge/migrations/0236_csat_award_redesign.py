from django.db import migrations, models
import django.db.models.deletion


def contest_prize_to_achievements(apps, schema_editor):
    # The old design carried one achievement per student, split over `contest` and `prize`;
    # both collapse into the single description line of the new StudentAchievement row.
    HonoredStudent = apps.get_model('judge', 'HonoredStudent')
    StudentAchievement = apps.get_model('judge', 'StudentAchievement')

    StudentAchievement.objects.bulk_create([
        StudentAchievement(student=student, tone=student.tone, order=0,
                           description=' — '.join(filter(None, (student.contest, student.prize)))[:200])
        for student in HonoredStudent.objects.exclude(contest='', prize='')
    ])


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0235_csat_problem_points_scale'),
    ]

    operations = [
        migrations.RenameModel(old_name='StudentAward', new_name='HonoredStudent'),
        migrations.AlterModelOptions(
            name='honoredstudent',
            options={'ordering': ['order', 'id'], 'verbose_name': 'honored student',
                     'verbose_name_plural': 'honored students'},
        ),
        migrations.CreateModel(
            name='StudentAchievement',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(help_text='One line, e.g. "Giải nhất HSG quốc gia môn Tin học '
                                                           '2025".', max_length=200, verbose_name='achievement')),
                ('tone', models.CharField(choices=[('gold', 'gold — first prize'), ('silver', 'silver — second prize'),
                                                   ('bronze', 'bronze — third prize'),
                                                   ('cobalt', 'blue — consolation / qualifier'),
                                                   ('purple', 'purple — special award'),
                                                   ('green', 'green — entrance exam')],
                                          default='gold', max_length=10, verbose_name='colour')),
                ('order', models.PositiveIntegerField(db_index=True, default=0, verbose_name='order')),
                ('student', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                              related_name='achievements', to='judge.honoredstudent',
                                              verbose_name='student')),
            ],
            options={
                'verbose_name': 'achievement',
                'verbose_name_plural': 'achievements',
                'ordering': ['order', 'id'],
            },
        ),
        migrations.RunPython(contest_prize_to_achievements, migrations.RunPython.noop, elidable=True),
        migrations.RemoveField(model_name='honoredstudent', name='category'),
        migrations.RemoveField(model_name='honoredstudent', name='contest'),
        migrations.RemoveField(model_name='honoredstudent', name='prize'),
        migrations.RemoveField(model_name='honoredstudent', name='tone'),
        migrations.DeleteModel(name='AwardCategory'),
    ]
