import django.db.models.deletion
from django.db import migrations, models

TONE_CHOICES = [('gold', 'gold — first prize'), ('silver', 'silver — second prize'),
                ('bronze', 'bronze — third prize'), ('cobalt', 'blue — consolation / qualifier'),
                ('purple', 'purple — special award'), ('green', 'green — entrance exam')]


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0237_csat_student_tone'),
    ]

    operations = [
        migrations.CreateModel(
            name='AwardCategory',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(help_text='Heading shown above the students, e.g. "Giải HSG quốc gia".',
                                          max_length=100, verbose_name='name')),
                ('tone', models.CharField(choices=TONE_CHOICES, default='gold',
                                          help_text='Frames the photos and stripes the cards of this section.',
                                          max_length=10, verbose_name='colour')),
                ('order', models.PositiveIntegerField(db_index=True, default=0, verbose_name='order')),
                ('is_visible', models.BooleanField(default=True, verbose_name='publicly visible')),
            ],
            options={
                'verbose_name': 'award category',
                'verbose_name_plural': 'award categories',
                'ordering': ['order', 'id'],
            },
        ),
        migrations.AddField(
            model_name='honoredstudent',
            name='category',
            field=models.ForeignKey(blank=True, help_text='The section this student is shown under, which also '
                                                          'sets the card colour.',
                                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='students', to='judge.awardcategory', verbose_name='category'),
        ),
        # The card colour is a property of the section again, so the per-student one goes.
        migrations.RemoveField(model_name='honoredstudent', name='tone'),
        migrations.AlterField(
            model_name='honoredstudent',
            name='photo',
            field=models.ImageField(help_text='The student photo, shown in the frame on the left of the card. '
                                              'A square crop looks best.',
                                    upload_to='awards', verbose_name='photo'),
        ),
    ]
