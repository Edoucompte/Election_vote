import django.db.models.deletion
import vote.models.invitation
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    # Skips the birth_date AlterField makemigrations proposes: pre-existing,
    # unrelated drift.
    dependencies = [
        ('vote', '0006_fix_vote_candidate_foreignkey'),
    ]

    operations = [
        migrations.CreateModel(
            name='Invitation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254)),
                ('token', models.CharField(default=vote.models.invitation.generate_invitation_token, max_length=64, unique=True)),
                ('status', models.CharField(choices=[('pending', 'En attente'), ('accepted', 'Acceptée'), ('expired', 'Expirée'), ('revoked', 'Révoquée')], default='pending', max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('expires_at', models.DateTimeField(default=vote.models.invitation.default_invitation_expiration)),
                ('invited_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sent_invitations', to=settings.AUTH_USER_MODEL)),
                ('organisation', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='invitations', to='vote.organisation')),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
    ]
