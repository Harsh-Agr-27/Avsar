from datetime import date, datetime

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.urls import reverse
from django.utils import timezone


class ScholarshipProfile(models.Model):
    class Gender(models.TextChoices):
        MALE = 'male', 'Male'
        FEMALE = 'female', 'Female'
        TRANSGENDER = 'transgender', 'Transgender'

    class CommunityCategory(models.TextChoices):
        GENERAL = 'general', 'General'
        EWS = 'ews', 'EWS'
        OBC = 'obc', 'OBC'
        SC = 'sc', 'SC'
        ST = 'st', 'ST'

    class EducationLevel(models.TextChoices):
        TENTH = '10th', 'Class 10'
        ELEVENTH = '11th', 'Class 11'
        TWELFTH = '12th', 'Class 12'
        DIPLOMA = 'Diploma', 'Diploma'
        UNDERGRADUATE = 'UG', 'Undergraduate (UG)'
        POSTGRADUATE = 'PG', 'Postgraduate (PG)'

    class OpportunityType(models.TextChoices):
        SCHOLARSHIP = 'scholarship', 'Scholarship'
        SCHEME = 'scheme', 'Scheme'
        INTERNSHIP = 'internship', 'Internship'

    SKILL_CHOICES = (
        ('Communication', 'Communication'),
        ('Excel', 'Excel'),
        ('Figma', 'Figma'),
        ('HTML/CSS', 'HTML/CSS'),
        ('JavaScript', 'JavaScript'),
        ('Operations', 'Operations'),
        ('Python', 'Python'),
        ('Research', 'Research'),
        ('SQL', 'SQL'),
        ('Statistics', 'Statistics'),
        ('Writing', 'Writing'),
    )

    INDIAN_STATES_AND_UTS = (
        ('andhra_pradesh', 'Andhra Pradesh'),
        ('arunachal_pradesh', 'Arunachal Pradesh'),
        ('assam', 'Assam'),
        ('bihar', 'Bihar'),
        ('chhattisgarh', 'Chhattisgarh'),
        ('goa', 'Goa'),
        ('gujarat', 'Gujarat'),
        ('haryana', 'Haryana'),
        ('himachal_pradesh', 'Himachal Pradesh'),
        ('jharkhand', 'Jharkhand'),
        ('karnataka', 'Karnataka'),
        ('kerala', 'Kerala'),
        ('madhya_pradesh', 'Madhya Pradesh'),
        ('maharashtra', 'Maharashtra'),
        ('manipur', 'Manipur'),
        ('meghalaya', 'Meghalaya'),
        ('mizoram', 'Mizoram'),
        ('nagaland', 'Nagaland'),
        ('odisha', 'Odisha'),
        ('punjab', 'Punjab'),
        ('rajasthan', 'Rajasthan'),
        ('sikkim', 'Sikkim'),
        ('tamil_nadu', 'Tamil Nadu'),
        ('telangana', 'Telangana'),
        ('tripura', 'Tripura'),
        ('uttar_pradesh', 'Uttar Pradesh'),
        ('uttarakhand', 'Uttarakhand'),
        ('west_bengal', 'West Bengal'),
        ('andaman_nicobar', 'Andaman and Nicobar Islands'),
        ('chandigarh', 'Chandigarh'),
        ('dadra_nagar_haveli_daman_diu', 'Dadra and Nagar Haveli and Daman and Diu'),
        ('delhi', 'Delhi'),
        ('jammu_kashmir', 'Jammu and Kashmir'),
        ('ladakh', 'Ladakh'),
        ('lakshadweep', 'Lakshadweep'),
        ('puducherry', 'Puducherry'),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='scholarship_profile',
    )

    domicile_state = models.CharField(max_length=40, choices=INDIAN_STATES_AND_UTS, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, blank=True)
    community_category = models.CharField(max_length=20, choices=CommunityCategory.choices, blank=True)
    has_disability = models.BooleanField(null=True, blank=True)
    parent_family_annual_income = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    preferred_opportunity_types = models.JSONField(default=list, blank=True)
    education_level = models.CharField(max_length=20, choices=EducationLevel.choices, blank=True)
    current_course_name = models.CharField(max_length=200, blank=True)
    previous_marks = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    skills = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f'Scholarship profile for {self.user}'

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = date.today()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )


class OpportunityQuerySet(models.QuerySet):
    """Queries for the public site, which only shows live records."""

    def public(self):
        """Published records whose application window has not closed."""
        today = timezone.localdate()
        return self.filter(status=Opportunity.Status.PUBLISHED).filter(
            models.Q(deadline_date__isnull=True) | models.Q(deadline_date__gte=today)
        )


class Opportunity(models.Model):
    class OpportunityType(models.TextChoices):
        SCHEME = 'scheme', 'Government scheme'
        SCHOLARSHIP = 'scholarship', 'Scholarship'
        INTERNSHIP = 'internship', 'Internship'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        ARCHIVED = 'archived', 'Archived'

    id = models.CharField(primary_key=True, max_length=32)
    opportunity_type = models.CharField(
        db_column='type',
        max_length=20,
        choices=OpportunityType.choices,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PUBLISHED,
        help_text='Drafts and archived records are never shown on the public site.',
    )
    title = models.CharField(max_length=255)
    provider = models.CharField(max_length=255)
    image = models.CharField(max_length=500, blank=True, default='')
    image_file = models.ImageField(
        upload_to='opportunities/',
        max_length=255,
        blank=True,
        null=True,
        help_text='Optional upload. Takes precedence over the image URL above.',
    )
    benefit = models.CharField(max_length=255)
    deadline = models.CharField(max_length=100)
    deadline_date = models.DateField(
        blank=True,
        null=True,
        help_text=(
            'Machine-readable closing date. Published records are hidden from '
            'the site after this date.'
        ),
    )
    verified = models.CharField(max_length=100, blank=True, default='')
    mode = models.CharField(max_length=100, blank=True, default='')
    min_education = models.CharField(max_length=40, blank=True, default='')
    min_marks = models.FloatField(null=True, blank=True)
    max_income = models.PositiveBigIntegerField(null=True, blank=True)
    category = models.CharField(max_length=40, blank=True, default='')
    gender = models.CharField(max_length=20, blank=True, default='')
    state = models.CharField(max_length=100, blank=True, default='')
    min_age = models.PositiveSmallIntegerField(null=True, blank=True)
    max_age = models.PositiveSmallIntegerField(null=True, blank=True)
    pwd_only = models.BooleanField(default=False)
    skills = models.TextField(blank=True, default='[]')
    description = models.TextField()
    eligibility = models.TextField(blank=True, default='')
    documents = models.TextField(blank=True, default='')
    official_link = models.CharField(max_length=500)

    # Catalogue IDs follow the existing fixture (int-01, sch-07, schm-03) and
    # are generated when an administrator adds a record through the admin.
    ID_PREFIXES = {
        OpportunityType.SCHEME: 'schm',
        OpportunityType.SCHOLARSHIP: 'sch',
        OpportunityType.INTERNSHIP: 'int',
    }

    objects = OpportunityQuerySet.as_manager()

    class Meta:
        managed = False
        db_table = 'avsar_opportunity'
        ordering = ['title']

    # Accepted formats when an editor types a date into the free-text field.
    DEADLINE_FORMATS = (
        '%d %b %Y',
        '%d %B %Y',
        '%d %b, %Y',
        '%d %B, %Y',
        '%d/%m/%Y',
        '%d-%m-%Y',
        '%Y-%m-%d',
    )

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('pages:opportunity_detail', args=[self.pk])

    @classmethod
    def parse_deadline(cls, value):
        """Turn display text such as "15 Nov 2026" into a date, or None."""
        text = ' '.join(str(value or '').split())
        if not text:
            return None
        for date_format in cls.DEADLINE_FORMATS:
            try:
                return datetime.strptime(text, date_format).date()
            except ValueError:
                continue
        return None

    def sync_deadline(self):
        """Keep the display text and the machine-readable date in step."""
        if self.deadline_date and not self.deadline:
            self.deadline = f'{self.deadline_date.day} {self.deadline_date:%b %Y}'
        elif self.deadline and not self.deadline_date:
            self.deadline_date = self.parse_deadline(self.deadline)

    @property
    def is_closed(self):
        """True when a published record is past its application date."""
        return bool(
            self.status == self.Status.PUBLISHED
            and self.deadline_date
            and self.deadline_date < timezone.localdate()
        )

    @property
    def is_public(self):
        return self.status == self.Status.PUBLISHED and not self.is_closed

    @property
    def display_image(self):
        """Uploaded image when present, otherwise the external URL."""
        if self.image_file:
            try:
                return self.image_file.url
            except ValueError:
                return ''
        return self.image

    def generate_id(self):
        """Return the next free ID for this type, e.g. ``schm-07``."""
        prefix = self.ID_PREFIXES.get(self.opportunity_type, 'opp')
        existing_ids = Opportunity.objects.filter(
            id__startswith=f'{prefix}-',
        ).values_list('id', flat=True)
        highest = 0
        for existing_id in existing_ids:
            suffix = existing_id[len(prefix) + 1:]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
        return f'{prefix}-{highest + 1:02d}'

    def save(self, *args, **kwargs):
        self.sync_deadline()
        if self.pk:
            return super().save(*args, **kwargs)

        # The catalogue uses readable primary keys, so allocate one here. The
        # retry loop covers two administrators (or requests) saving at once.
        last_error = None
        for _ in range(5):
            self.id = self.generate_id()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError as error:
                last_error = error
                self.id = ''
        raise last_error
