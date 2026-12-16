from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models
from django.utils import timezone

DEFAULT_TRIAL_DAYS = 14

# Example starter plans, illustrative pricing (business decision, not final).
DEFAULT_PLANS = [
    {
        "name": "Starter",
        "price_cents": 0,
        "currency": "XOF",
        "max_elections": 2,
        "max_electors": 100,
        "max_candidatures_per_election": 10,
    },
    {
        "name": "Pro",
        "price_cents": 1500000,
        "currency": "XOF",
        "max_elections": 20,
        "max_electors": 2000,
        "max_candidatures_per_election": 50,
    },
    {
        "name": "Enterprise",
        "price_cents": 5000000,
        "currency": "XOF",
        "max_elections": 500,
        "max_electors": 50000,
        "max_candidatures_per_election": 200,
    },
]


def seed_plans(apps, schema_editor):
    Plan = apps.get_model('vote', 'Plan')
    for plan in DEFAULT_PLANS:
        Plan.objects.get_or_create(name=plan["name"], defaults=plan)


def unseed_plans(apps, schema_editor):
    Plan = apps.get_model('vote', 'Plan')
    Plan.objects.filter(name__in=[p["name"] for p in DEFAULT_PLANS]).delete()


def backfill_subscriptions(apps, schema_editor):
    # The post_save signal only fires for newly created orgs; orgs that
    # existed before this migration need a subscription too.
    # NB: filtering via the reverse `subscription` accessor on the historical
    # Organisation model is unreliable within the same migration that just
    # created it (returns no matches even though rows are missing one) -
    # excluding by id from Subscription directly avoids that.
    Organisation = apps.get_model('vote', 'Organisation')
    Subscription = apps.get_model('vote', 'Subscription')
    Plan = apps.get_model('vote', 'Plan')

    starter = Plan.objects.filter(name='Starter').first()
    if starter is None:
        return
    now = timezone.now()
    covered_ids = Subscription.objects.values_list('organisation_id', flat=True)
    for org in Organisation.objects.exclude(id__in=covered_ids):
        Subscription.objects.create(
            organisation=org,
            plan=starter,
            status='trialing',
            current_period_start=now,
            current_period_end=now + timedelta(days=DEFAULT_TRIAL_DAYS),
        )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    # Skips the birth_date AlterField makemigrations proposes: pre-existing,
    # unrelated drift.
    dependencies = [
        ('vote', '0007_invitation'),
    ]

    operations = [
        migrations.CreateModel(
            name='Plan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('price_cents', models.PositiveIntegerField(default=0)),
                ('currency', models.CharField(default='XOF', max_length=3)),
                ('max_elections', models.PositiveIntegerField()),
                ('max_electors', models.PositiveIntegerField()),
                ('max_candidatures_per_election', models.PositiveIntegerField()),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['price_cents', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Subscription',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('status', models.CharField(choices=[('trialing', 'Essai'), ('active', 'Actif'), ('past_due', 'Impayé'), ('canceled', 'Annulé')], default='trialing', max_length=20)),
                ('current_period_start', models.DateTimeField(blank=True, null=True)),
                ('current_period_end', models.DateTimeField(blank=True, null=True)),
                ('stripe_customer_id', models.CharField(blank=True, max_length=255, null=True)),
                ('stripe_subscription_id', models.CharField(blank=True, max_length=255, null=True)),
                ('mobile_money_reference', models.CharField(blank=True, max_length=255, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('organisation', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='subscription', to='vote.organisation')),
                ('plan', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='subscriptions', to='vote.plan')),
            ],
        ),
        migrations.RunPython(seed_plans, unseed_plans),
        migrations.RunPython(backfill_subscriptions, noop_reverse),
    ]
