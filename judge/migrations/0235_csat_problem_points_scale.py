from django.db import migrations, models

import judge.models.problem


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0234_csat_award_details'),
    ]

    operations = [
        migrations.AlterField(
            model_name='problem',
            name='points',
            field=models.FloatField(
                help_text="Points awarded for problem completion, on the Codeforces difficulty scale: a whole "
                          "number from 800 to 3500, divisible by 100. Points are displayed with a 'p' suffix "
                          "if partial.",
                validators=[judge.models.problem.problem_points_validator],
                verbose_name='points',
            ),
        ),
    ]
