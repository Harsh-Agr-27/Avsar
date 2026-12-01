"""Proxy models that give the admin one section per catalogue type.

These are state-only migrations: proxy models reuse the existing
``avsar_opportunity`` table, so applying this file does not touch the
database schema.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0003_seed_opportunity_catalogue'),
    ]

    operations = [
        migrations.CreateModel(
            name='Internship',
            fields=[
            ],
            options={
                'verbose_name': 'Internship',
                'verbose_name_plural': 'Internships',
                'proxy': True,
                'indexes': [],
                'constraints': [],
            },
            bases=('pages.opportunity',),
        ),
        migrations.CreateModel(
            name='Scheme',
            fields=[
            ],
            options={
                'verbose_name': 'Government scheme',
                'verbose_name_plural': 'Government schemes',
                'proxy': True,
                'indexes': [],
                'constraints': [],
            },
            bases=('pages.opportunity',),
        ),
        migrations.CreateModel(
            name='Scholarship',
            fields=[
            ],
            options={
                'verbose_name': 'Scholarship',
                'verbose_name_plural': 'Scholarships',
                'proxy': True,
                'indexes': [],
                'constraints': [],
            },
            bases=('pages.opportunity',),
        ),
    ]
