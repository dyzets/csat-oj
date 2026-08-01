from django.db import migrations, models


def label_to_name(apps, schema_editor):
    """`full_name` was the displayed label, so it becomes the tag's only field."""
    ProblemTag = apps.get_model('judge', 'ProblemTag')

    seen = {}
    for tag in ProblemTag.objects.order_by('id'):
        label = (tag.full_name or tag.name).strip()
        keeper = seen.get(label)
        if keeper is None:
            seen[label] = tag
            tag.name = label
            tag.save(update_fields=['name'])
        else:
            # Two tags displayed the same label; keep one and move its problems over.
            keeper.problems.add(*tag.problems.all())
            tag.delete()


def name_to_label(apps, schema_editor):
    ProblemTag = apps.get_model('judge', 'ProblemTag')
    for tag in ProblemTag.objects.all():
        tag.full_name = tag.name
        tag.save(update_fields=['full_name'])


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0240_csat_taxonomy_defaults'),
    ]

    operations = [
        # Widen first: `name` held short slugs, `full_name` holds up to 100 chars.
        migrations.AlterField(
            model_name='problemtag',
            name='name',
            field=models.CharField(max_length=100, unique=True, verbose_name='problem tag'),
        ),
        migrations.RunPython(label_to_name, name_to_label, atomic=True),
        migrations.RemoveField(
            model_name='problemtag',
            name='full_name',
        ),
        migrations.AlterModelOptions(
            name='problemtag',
            options={'ordering': ['name'], 'verbose_name': 'problem tag',
                     'verbose_name_plural': 'problem tags'},
        ),
    ]
