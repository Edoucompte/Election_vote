from django.db import migrations


def backfill_organisations(apps, schema_editor):
    Organisation = apps.get_model('vote', 'Organisation')
    CustomUser = apps.get_model('vote', 'CustomUser')
    Election = apps.get_model('vote', 'Election')

    # 1. Une organisation pour chaque superviseur qui n'en a pas encore.
    for supervisor in CustomUser.objects.filter(is_supervisor=True, organisation__isnull=True):
        full_name = f"{supervisor.first_name} {supervisor.last_name}".strip()
        org = Organisation.objects.create(
            name=f"Organisation de {full_name}" if full_name else f"Organisation de {supervisor.email}",
            owner=supervisor,
        )
        supervisor.organisation_id = org.id
        supervisor.save(update_fields=['organisation'])

    # 2. Rattacher chaque élection orpheline à l'organisation de son superviseur
    # (ou en créer une dédiée si, cas limite, le superviseur n'en a toujours pas).
    for election in Election.objects.filter(organisation__isnull=True).select_related('supervisor'):
        supervisor = election.supervisor
        if supervisor is not None and supervisor.organisation_id:
            election.organisation_id = supervisor.organisation_id
        else:
            org = Organisation.objects.create(name=f"Organisation #{election.id}")
            election.organisation_id = org.id
        election.save(update_fields=['organisation'])

    # 3. Utilisateurs restants (électeurs/candidats) sans organisation. L'application
    # était mono-organisation jusqu'ici : s'il n'existe qu'une seule organisation à ce
    # stade, on y rattache tout le monde. En cas d'organisations multiples déjà
    # présentes, on préfère laisser organisation=null (à assigner manuellement)
    # plutôt que de deviner arbitrairement à qui appartient chaque électeur.
    remaining = CustomUser.objects.filter(organisation__isnull=True)
    if remaining.exists():
        existing_orgs = list(Organisation.objects.all())
        if len(existing_orgs) == 1:
            remaining.update(organisation_id=existing_orgs[0].id)
        elif len(existing_orgs) == 0:
            default_org = Organisation.objects.create(name="Organisation par défaut")
            remaining.update(organisation_id=default_org.id)


def noop_reverse(apps, schema_editor):
    # Migration de données volontairement irréversible : on ne "dé-rattache"
    # pas les comptes/élections d'une organisation en cas de rollback.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('vote', '0003_organisation'),
    ]

    operations = [
        migrations.RunPython(backfill_organisations, noop_reverse),
    ]
