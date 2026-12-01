"""Numbers for the admin dashboard.

A template tag keeps the dashboard template readable and the queries in one
place. Everything is computed from the catalogue itself, so the figures always
match what the public site is showing.
"""

from datetime import timedelta

from django import template
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from pages.models import Opportunity, ScholarshipProfile

register = template.Library()

TYPE_SECTIONS = (
    (
        Opportunity.OpportunityType.SCHEME,
        'Government schemes',
        'admin:pages_scheme_changelist',
        'admin:pages_scheme_add',
    ),
    (
        Opportunity.OpportunityType.SCHOLARSHIP,
        'Scholarships',
        'admin:pages_scholarship_changelist',
        'admin:pages_scholarship_add',
    ),
    (
        Opportunity.OpportunityType.INTERNSHIP,
        'Internships',
        'admin:pages_internship_changelist',
        'admin:pages_internship_add',
    ),
)

PUBLISHED = Opportunity.Status.PUBLISHED
DRAFT = Opportunity.Status.DRAFT
ARCHIVED = Opportunity.Status.ARCHIVED


def _open_deadline(today):
    return Q(deadline_date__isnull=True) | Q(deadline_date__gte=today)


@register.simple_tag
def catalogue_stats():
    today = timezone.localdate()
    horizon = today + timedelta(days=30)
    catalogue = Opportunity.objects.all()

    status_counts = {
        row['status']: row['count']
        for row in catalogue.values('status').annotate(count=Count('id'))
    }

    def live(queryset):
        return queryset.filter(status=PUBLISHED).filter(_open_deadline(today)).count()

    sections = []
    for key, label, changelist, add_url in TYPE_SECTIONS:
        section = catalogue.filter(opportunity_type=key)
        sections.append({
            'key': key,
            'label': label,
            'url': reverse(changelist),
            'add_url': reverse(add_url),
            'total': section.count(),
            'live': live(section),
            'draft': section.filter(status=DRAFT).count(),
            'archived': section.filter(status=ARCHIVED).count(),
            'closing_soon': section.filter(
                status=PUBLISHED,
                deadline_date__gte=today,
                deadline_date__lte=horizon,
            ).count(),
        })

    return {
        'today': today,
        'total': catalogue.count(),
        'live': live(catalogue),
        'published': status_counts.get(PUBLISHED, 0),
        'draft': status_counts.get(DRAFT, 0),
        'archived': status_counts.get(ARCHIVED, 0),
        'closing_soon': catalogue.filter(
            status=PUBLISHED,
            deadline_date__gte=today,
            deadline_date__lte=horizon,
        ).count(),
        'closed': catalogue.filter(status=PUBLISHED, deadline_date__lt=today).count(),
        'sections': sections,
        'profiles': ScholarshipProfile.objects.count(),
        'staff': get_user_model().objects.filter(is_staff=True).count(),
    }
