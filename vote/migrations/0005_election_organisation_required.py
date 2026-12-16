import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('vote', '0004_backfill_organisations'),
    ]

    operations = [
        migrations.AlterField(
            model_name='election',
            name='organisation',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='elections', to='vote.organisation'),
        ),
    ]
