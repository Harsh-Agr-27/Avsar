import json
from urllib.parse import urlencode
from uuid import uuid4

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.http import QueryDict
from django.urls import reverse
from django.utils.html import format_html

from .models import Opportunity


CATEGORY_LABELS = {
    'scheme': 'Government schemes',
    'scholarship': 'Scholarships',
    'internship': 'Internships',
}


class AvsarAdminSite(admin.AdminSite):
    site_header = 'Avsar Admin'
    site_title = 'Avsar Admin'
    index_title = 'Opportunity dashboard'
    index_template = 'admin/index.html'

    def index(self, request, extra_context=None):
        categories = []
        changelist_url = reverse(
            'admin:pages_opportunity_changelist',
            current_app=self.name,
        )
        for value, _ in Opportunity.OpportunityType.choices:
            filters = urlencode({'opportunity_type__exact': value})
            categories.append({
                'value': value,
                'label': CATEGORY_LABELS[value],
                'count': Opportunity.objects.filter(opportunity_type=value).count(),
                'url': f'{changelist_url}?{filters}',
            })

        context = dict(extra_context or {})
        context['opportunity_categories'] = categories
        context['user_count'] = get_user_model().objects.count()
        context['user_admin_url'] = reverse(
            'admin:auth_user_changelist',
            current_app=self.name,
        )
        return super().index(request, extra_context=context)


admin_site = AvsarAdminSite(name='admin')


@admin.register(Opportunity, site=admin_site)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'provider',
        'benefit',
        'deadline',
        'documents_required',
        'edit_link',
    )
    list_display_links = None
    list_filter = ()
    actions = None
    search_fields = ('id', 'title', 'provider')
    ordering = ('title',)
    list_per_page = 25
    fieldsets = (
        ('Opportunity details', {
            'fields': (
                'title',
                'opportunity_type',
                'provider',
                'benefit',
                'deadline',
                'verified',
                'mode',
                'description',
                'image',
                'official_link',
            ),
        }),
        ('Eligibility criteria', {
            'fields': (
                'min_education',
                'min_marks',
                'max_income',
                'category',
                'gender',
                'state',
                'min_age',
                'max_age',
                'pwd_only',
                'skills',
                'eligibility',
                'documents',
            ),
        }),
    )

    def changelist_view(self, request, extra_context=None):
        context = dict(extra_context or {})
        selected_type = request.GET.get('opportunity_type__exact')
        context['title'] = CATEGORY_LABELS.get(selected_type, 'All opportunities')
        return super().changelist_view(request, extra_context=context)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        selected_type = request.GET.get('opportunity_type__exact')
        if selected_type in CATEGORY_LABELS:
            queryset = queryset.filter(opportunity_type=selected_type)
        return queryset

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        selected_type = request.GET.get('opportunity_type__exact')
        if not selected_type and request.GET.get('_changelist_filters'):
            filters = QueryDict(request.GET['_changelist_filters'])
            selected_type = filters.get('opportunity_type__exact')

        category_values = {value for value, _ in Opportunity.OpportunityType.choices}
        if selected_type in category_values:
            initial['opportunity_type'] = selected_type
        return initial

    @admin.display(description='Documents required')
    def documents_required(self, obj):
        if not obj.documents:
            return '—'
        try:
            documents = json.loads(obj.documents)
        except json.JSONDecodeError:
            return obj.documents
        if isinstance(documents, list):
            return ', '.join(map(str, documents)) or '—'
        return str(documents)

    @admin.display(description='Edit')
    def edit_link(self, obj):
        url = reverse(
            'admin:pages_opportunity_change',
            args=[obj.pk],
            current_app=self.admin_site.name,
        )
        filters = urlencode({
            '_changelist_filters': urlencode({
                'opportunity_type__exact': obj.opportunity_type,
            }),
        })
        return format_html(
            '<a class="admin-edit-link" href="{}?{}">Edit</a>',
            url,
            filters,
        )

    def save_model(self, request, obj, form, change):
        if not change and not obj.pk:
            obj.pk = uuid4().hex
        super().save_model(request, obj, form, change)


@admin.register(get_user_model(), site=admin_site)
class AvsarUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'is_active', 'is_staff', 'date_joined')
    list_filter = ()
    actions = None
