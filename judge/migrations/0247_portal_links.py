import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('judge', '0246_remove_exam_province')]
    operations = [
        migrations.CreateModel(name='PortalLink', fields=[
            ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(max_length=8, choices=[('student', 'Student'), ('class', 'Class'), ('session', 'Session')])),
            ('portal_id', models.UUIDField()), ('revision', models.PositiveIntegerField(default=1)),
            ('active', models.BooleanField(default=True)), ('payload', models.JSONField(default=dict)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('active_profile', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='judge.profile')),
            ('active_organization', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='judge.organization')),
        ]),
        migrations.AddConstraint(model_name='portallink', constraint=models.UniqueConstraint(fields=('kind', 'portal_id'), name='portal_link_identity')),
        migrations.CreateModel(name='PortalLinkEvent', fields=[
            ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('revision', models.PositiveIntegerField()), ('request_id', models.UUIDField(unique=True)),
            ('request_hash', models.CharField(max_length=64)), ('actor_id', models.UUIDField()),
            ('reason', models.CharField(max_length=500)), ('payload', models.JSONField()),
            ('active', models.BooleanField()), ('created_at', models.DateTimeField(auto_now_add=True)),
            ('link', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='events', to='judge.portallink')),
        ]),
        migrations.AddConstraint(model_name='portallinkevent', constraint=models.UniqueConstraint(fields=('link', 'revision'), name='portal_link_event_revision')),
    ]
