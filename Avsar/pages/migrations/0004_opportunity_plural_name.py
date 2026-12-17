from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0003_seed_opportunity_catalogue'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='opportunity',
            options={
                'managed': False,
                'ordering': ['title'],
                'verbose_name_plural': 'opportunities',
            },
        ),
    ]
