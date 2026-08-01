from django.db import migrations

# (name, full_name) — `name` is the stable ID, `full_name` is what the UI shows.
PROBLEM_TYPES = [
    ('batch', 'Batch'),
    ('interactive', 'Interactive'),
    ('output_only', 'Output only'),
]

PROBLEM_TAGS = [
    ('math', 'Math'),
    ('tree', 'Tree'),
    ('heavy_light_decomposition', 'Heavy light decomposition'),
]

JUDGING_TYPES = frozenset(name for name, _full_name in PROBLEM_TYPES)


def slugify_name(full_name):
    return '_'.join(full_name.lower().split())[:50]


def create_taxonomy(apps, schema_editor):
    ProblemGroup = apps.get_model('judge', 'ProblemGroup')
    ProblemType = apps.get_model('judge', 'ProblemType')
    ProblemTag = apps.get_model('judge', 'ProblemTag')

    # Older installs seeded the default group as `Uncategorized`; settle on the lowercase ID
    # so `default_problem_group()` finds it instead of creating a second, identical-looking group.
    ProblemGroup.objects.filter(name='Uncategorized').update(name='uncategorized')
    ProblemGroup.objects.get_or_create(name='uncategorized', defaults={'full_name': 'Uncategorized'})

    for name, full_name in PROBLEM_TYPES:
        ProblemType.objects.get_or_create(name=name, defaults={'full_name': full_name})
    for name, full_name in PROBLEM_TAGS:
        ProblemTag.objects.get_or_create(name=name, defaults={'full_name': full_name})


def convert_topic_types_to_tags(apps, schema_editor):
    """Problem types are now judging modes only, so pre-existing topical types become tags."""
    Problem = apps.get_model('judge', 'Problem')
    ProblemType = apps.get_model('judge', 'ProblemType')
    ProblemTag = apps.get_model('judge', 'ProblemTag')

    batch = ProblemType.objects.get(name='batch')
    topic_types = list(ProblemType.objects.exclude(name__in=JUDGING_TYPES))

    tag_of_type = {}
    for problem_type in topic_types:
        tag, _created = ProblemTag.objects.get_or_create(
            name=slugify_name(problem_type.full_name), defaults={'full_name': problem_type.full_name},
        )
        tag_of_type[problem_type.id] = tag

    for problem in Problem.objects.prefetch_related('types'):
        topical = [t for t in problem.types.all() if t.id in tag_of_type]
        if topical:
            problem.tags.add(*[tag_of_type[t.id] for t in topical])
            problem.types.remove(*topical)
        if not problem.types.exists():
            problem.types.add(batch)

    ProblemType.objects.filter(id__in=tag_of_type).delete()


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('judge', '0239_csat_problem_tags'),
    ]

    operations = [
        migrations.RunPython(create_taxonomy, noop, atomic=True),
        migrations.RunPython(convert_topic_types_to_tags, noop, atomic=True),
    ]
