from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Opportunity


class AvsarAdminSite(admin.AdminSite):
    site_header = 'Avsar administration'
    site_title = 'Avsar admin'
    index_title = 'Opportunity management'
    index_template = 'pages/admin/index.html'

    def index(self, request, extra_context=None):
        extra_context = dict(extra_context or {})
        opportunities = Opportunity.objects.all()
        extra_context['opportunity_total'] = opportunities.count()
        extra_context['opportunity_counts'] = [
            {
                'label': label,
                'count': opportunities.filter(opportunity_type=value).count(),
            }
            for value, label in Opportunity.OpportunityType.choices
        ]
        user_admin = self._registry.get(get_user_model())
        extra_context['can_view_registered_users'] = (
            user_admin is not None and user_admin.has_view_permission(request)
        )
        return super().index(request, extra_context=extra_context)


class OpportunityAdmin(admin.ModelAdmin):
    change_form_template = 'pages/admin/opportunity_change_form.html'
    list_display = ('title', 'opportunity_type', 'provider', 'deadline')
    list_filter = ('opportunity_type',)
    search_fields = ('id', 'title', 'provider')
    ordering = ('title',)
    list_per_page = 25
    fieldsets = (
        ('Opportunity', {
            'fields': (
                'id',
                'opportunity_type',
                'title',
                'provider',
                'image',
                'benefit',
                'deadline',
                'verified',
                'mode',
                'official_link',
            ),
        }),
        ('Eligibility', {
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
        ('Description', {
            'fields': ('description',),
        }),
    )


class RegisteredUserAdmin(admin.ModelAdmin):
    fields = ('first_name', 'last_name', 'email', 'date_joined', 'is_active')
    readonly_fields = fields
    list_display = ('display_name', 'email', 'date_joined', 'is_active')
    list_filter = ('is_active', 'date_joined')
    search_fields = ('first_name', 'last_name', 'email', 'username')
    ordering = ('-date_joined',)
    date_hierarchy = 'date_joined'
    actions = None

    @admin.display(description='Name', ordering='first_name')
    def display_name(self, user):
        return user.get_full_name() or user.get_username()

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=False, is_superuser=False)

    def changelist_view(self, request, extra_context=None):
        extra_context = dict(extra_context or {})
        extra_context['title'] = 'Registered people'
        return super().changelist_view(request, extra_context=extra_context)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


avsar_admin_site = AvsarAdminSite(name='admin')
avsar_admin_site.register(Opportunity, OpportunityAdmin)
avsar_admin_site.register(get_user_model(), RegisteredUserAdmin)
