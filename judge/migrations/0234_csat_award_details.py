from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0233_csat_profile_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='studentaward',
            name='student_name',
            field=models.CharField(blank=True, help_text='Leave empty only for a legacy honor graphic that '
                                                         'already carries the name — such a photo is then '
                                                         'shown on its own.', max_length=100,
                                   verbose_name='student name'),
        ),
        migrations.AddField(
            model_name='studentaward',
            name='school',
            field=models.CharField(blank=True, help_text='e.g. "THPT Chuyên Nguyễn Du - Đắk Lắk".',
                                   max_length=150, verbose_name='school'),
        ),
        migrations.AddField(
            model_name='studentaward',
            name='contest',
            field=models.CharField(blank=True, help_text='Shown above the name, e.g. "Học sinh giỏi quốc gia".',
                                   max_length=100, verbose_name='contest'),
        ),
        migrations.AddField(
            model_name='studentaward',
            name='prize',
            field=models.CharField(blank=True, help_text='The badge at the bottom of the card, e.g. "Giải nhất".',
                                   max_length=100, verbose_name='prize'),
        ),
        migrations.AddField(
            model_name='studentaward',
            name='tone',
            field=models.CharField(choices=[('gold', 'gold — first prize'), ('silver', 'silver — second prize'),
                                            ('bronze', 'bronze — third prize'),
                                            ('cobalt', 'blue — consolation / qualifier'),
                                            ('purple', 'purple — special award'),
                                            ('green', 'green — entrance exam')],
                                   default='gold', max_length=10, verbose_name='badge colour'),
        ),
        migrations.AlterField(
            model_name='studentaward',
            name='photo',
            field=models.ImageField(help_text='The student photo, shown as the avatar on the left of the card. '
                                              'A square crop looks best.',
                                    upload_to='awards', verbose_name='photo'),
        ),
        migrations.AlterField(
            model_name='studentaward',
            name='caption',
            field=models.CharField(blank=True, help_text='Optional, used as the image alt text.',
                                   max_length=200, verbose_name='caption'),
        ),
        migrations.AlterField(
            model_name='studentaward',
            name='category',
            field=models.ForeignKey(blank=True, help_text='The section this award is shown under.', null=True,
                                    on_delete=models.SET_NULL, related_name='awards',
                                    to='judge.awardcategory', verbose_name='category'),
        ),
    ]
