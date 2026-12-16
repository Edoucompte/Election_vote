import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Vote.candidate was OneToOneField, capping a candidate at one vote
    total platform-wide. Switched to a regular ForeignKey."""

    dependencies = [
        ('vote', '0005_election_organisation_required'),
    ]

    operations = [
        migrations.AlterField(
            model_name='vote',
            name='candidate',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='vote_candidate', to=settings.AUTH_USER_MODEL),
        ),
    ]
