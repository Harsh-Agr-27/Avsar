"""Publishing status, real deadlines and uploaded images.

``Opportunity`` is unmanaged (its table is created by hand in ``0002``), so the
columns are added explicitly and only when they are missing. That keeps the
migration safe to re-run, on SQLite and Postgres alike, and leaves existing
records published by default.

``deadline_date`` is backfilled from the free-text ``deadline`` column
("15 Nov 2026") where it can be parsed, so auto-hiding starts working with the
catalogue that already exists. Unparseable text ("Rolling Cycle") stays empty
and is never hidden automatically.
"""

from datetime import datetime

from django.db import migrations, models

STATUS_FIELD = models.CharField(
    max_length=20,
    choices=[('draft', 'Draft'), ('published', 'Published'), ('archived', 'Archived')],
    default='published',
    help_text='Drafts and archived records are never shown on the public site.',
)

DEADLINE_DATE_FIELD = models.DateField(
    blank=True,
    null=True,
    help_text=(
        'Machine-readable closing date. Published records are hidden from '
        'the site after this date.'
    ),
)

IMAGE_FILE_FIELD = models.ImageField(
    upload_to='opportunities/',
    max_length=255,
    blank=True,
    null=True,
    help_text='Optional upload. Takes precedence over the image URL above.',
)

NEW_COLUMNS = (
    ('status', STATUS_FIELD),
    ('deadline_date', DEADLINE_DATE_FIELD),
    ('image_file', IMAGE_FILE_FIELD),
)

DEADLINE_FORMATS = (
    '%d %b %Y',
    '%d %B %Y',
    '%d %b, %Y',
    '%d %B, %Y',
    '%d/%m/%Y',
    '%d-%m-%Y',
    '%Y-%m-%d',
)


def _table_columns(connection, table_name):
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, table_name)
    return {column.name for column in description}


def add_columns(apps, schema_editor):
    opportunity = apps.get_model('pages', 'Opportunity')
    table_name = opportunity._meta.db_table
    columns = _table_columns(schema_editor.connection, table_name)

    for name, field in NEW_COLUMNS:
        if name in columns:
            continue
        column = field.clone()
        column.set_attributes_from_name(name)
        column.model = opportunity
        schema_editor.add_field(opportunity, column)


def backfill_deadline_dates(apps, schema_editor):
    opportunity = apps.get_model('pages', 'Opportunity')
    table_name = schema_editor.quote_name(opportunity._meta.db_table)
    connection = schema_editor.connection

    with connection.cursor() as cursor:
        cursor.execute(
            f'SELECT id, deadline FROM {table_name} '
            'WHERE deadline_date IS NULL AND deadline IS NOT NULL'
        )
        rows = cursor.fetchall()
        for record_id, display_deadline in rows:
            text = ' '.join(str(display_deadline or '').split())
            parsed = None
            for date_format in DEADLINE_FORMATS:
                try:
                    parsed = datetime.strptime(text, date_format).date()
                    break
                except ValueError:
                    continue
            if parsed is None:
                continue
            cursor.execute(
                f'UPDATE {table_name} SET deadline_date = %s WHERE id = %s',
                [parsed, record_id],
            )


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0004_internship_scheme_scholarship'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='opportunity',
                    name='status',
                    field=STATUS_FIELD,
                ),
                migrations.AddField(
                    model_name='opportunity',
                    name='deadline_date',
                    field=DEADLINE_DATE_FIELD,
                ),
                migrations.AddField(
                    model_name='opportunity',
                    name='image_file',
                    field=IMAGE_FILE_FIELD,
                ),
            ],
            database_operations=[
                migrations.RunPython(
                    add_columns,
                    reverse_code=migrations.RunPython.noop,
                ),
                migrations.RunPython(
                    backfill_deadline_dates,
                    reverse_code=migrations.RunPython.noop,
                ),
            ],
        ),
    ]
