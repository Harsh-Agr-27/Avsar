"""Admin configuration for the Avsar opportunity catalogue.

The admin is the content-management surface for the site. Each catalogue type
gets its own section, built from a proxy model over ``Opportunity`` so schemes,
scholarships and internships never mix in one list. Accounts and scholarship
profiles stay visible for support work.
"""

import json

from django import forms
from django.contrib import admin, messages
from django.core.validators import URLValidator

from .models import Opportunity, ScholarshipProfile

admin.site.site_header = 'Avsar administration'
admin.site.site_title = 'Avsar admin'
admin.site.index_title = 'Manage the opportunity catalogue'


class OpportunityAdminForm(forms.ModelForm):
    """Validate the JSON fields that the public site relies on.

    ``skills`` is parsed with ``json.loads`` when matching eligibility, and
    ``eligibility``/``documents`` are either JSON lists or plain text. Keeping
    them valid here stops an editor from breaking an opportunity page.
    """

    JSON_LIST_FIELDS = ('skills', 'eligibility', 'documents')

    class Meta:
        model = Opportunity
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].help_text = 'Shown as the card and page heading.'
        self.fields['provider'].help_text = 'Issuing ministry, department, company or university.'
        self.fields['benefit'].help_text = 'Short benefit summary, e.g. "₹5,000/month stipend".'
        self.fields['deadline'].help_text = 'Shown to students as-is, e.g. "15 Nov 2026".'
        self.fields['verified'].help_text = 'Verification note, e.g. "21 Oct 2026" or "Official portal".'
        self.fields['mode'].help_text = 'How students apply, e.g. "MY Bharat Portal".'
        self.fields['image'].help_text = (
            'Direct image URL (https://...). Leave empty to fall back to card styling.'
        )
        self.fields['official_link'].help_text = 'Official application or information page.'
        self.fields['min_education'].help_text = 'One of 10th, 11th, 12th, Diploma, UG, PG — or empty.'
        self.fields['category'].help_text = 'Eligible community category, or "All".'
        self.fields['gender'].help_text = 'Eligible gender, or "All".'
        self.fields['state'].help_text = 'Indian state/UT name, or "Central" / "All".'
        self.fields['skills'].help_text = (
            'JSON list of skill names, e.g. ["Excel", "Communication"].'
        )
        self.fields['eligibility'].help_text = (
            'JSON list of eligibility points, one string per point.'
        )
        self.fields['documents'].help_text = (
            'JSON list of required documents, one string per document.'
        )
        for name in self.JSON_LIST_FIELDS:
            self.fields[name].widget = forms.Textarea(attrs={'rows': 4})

        labels = {
            'image': 'Image URL',
            'benefit': 'Benefit summary',
            'deadline': 'Last application date',
            'verified': 'Verification note',
            'mode': 'How students apply',
            'min_education': 'Minimum education',
            'min_marks': 'Minimum marks (%)',
            'max_income': 'Maximum family income (₹)',
            'category': 'Community category',
            'gender': 'Gender',
            'state': 'State / UT',
            'min_age': 'Minimum age',
            'max_age': 'Maximum age',
            'pwd_only': 'Open to persons with disabilities only',
            'skills': 'Skills',
            'description': 'Description',
            'eligibility': 'Eligibility details',
            'documents': 'Documents required',
            'official_link': 'Official link',
        }
        for name, label in labels.items():
            self.fields[name].label = label

        for name in ('image', 'official_link'):
            self.fields[name].widget = forms.URLInput()

    def clean_official_link(self):
        value = self.cleaned_data.get('official_link', '').strip()
        URLValidator(schemes=['http', 'https'])(value)
        return value

    def clean_image(self):
        value = self.cleaned_data.get('image', '').strip()
        if value:
            URLValidator(schemes=['http', 'https'])(value)
        return value

    def _clean_json_list(self, value, label):
        if not value:
            return value
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            raise forms.ValidationError(
                f'{label} must be a JSON list, e.g. ["First item", "Second item"].'
            )
        if not isinstance(parsed, list) or any(
            not isinstance(item, str) for item in parsed
        ):
            raise forms.ValidationError(
                f'{label} must be a JSON list of text items, '
                'e.g. ["First item", "Second item"].'
            )
        return value

    def clean_skills(self):
        return self._clean_json_list(self.cleaned_data.get('skills'), 'Skills')

    def clean_eligibility(self):
        return self._clean_json_list(self.cleaned_data.get('eligibility'), 'Eligibility details')

    def clean_documents(self):
        return self._clean_json_list(self.cleaned_data.get('documents'), 'Documents required')


class OpportunityAdmin(admin.ModelAdmin):
    """Shared behaviour for the three catalogue sections."""

    form = OpportunityAdminForm
    opportunity_type = None

    list_display = ('title', 'provider', 'deadline', 'category', 'state', 'min_marks')
    list_display_links = ('title',)
    list_filter = ('category', 'state', 'gender', 'min_education', 'pwd_only')
    search_fields = ('title', 'provider', 'description', 'official_link', 'category', 'state')
    ordering = ('title',)
    list_per_page = 25
    save_on_top = True
    readonly_fields = ('opportunity_id',)
    actions = ('duplicate_selected',)
    fieldsets = (
        ('Overview', {
            'fields': (
                'opportunity_id',
                'title',
                'provider',
                'benefit',
                'deadline',
                'official_link',
                'image',
                'verified',
                'mode',
            ),
        }),
        ('Who can apply', {
            'description': (
                'Leave a field empty when there is no restriction. "All" and '
                '"Central" are treated as unrestricted by the matching logic.'
            ),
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
            ),
        }),
        ('Details shown on the site', {
            'fields': ('description', 'eligibility', 'documents'),
        }),
    )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if self.opportunity_type:
            queryset = queryset.filter(opportunity_type=self.opportunity_type)
        return queryset

    def save_model(self, request, obj, form, change):
        # The section decides the type, so editors cannot mis-file a record.
        if self.opportunity_type:
            obj.opportunity_type = self.opportunity_type
        super().save_model(request, obj, form, change)

    @admin.display(description='Opportunity ID')
    def opportunity_id(self, obj):
        if obj is None or not obj.pk:
            return 'Generated automatically when you save'
        return obj.pk

    @admin.action(description='Duplicate selected opportunities')
    def duplicate_selected(self, request, queryset):
        duplicates = 0
        for opportunity in queryset:
            opportunity.pk = None
            opportunity.id = ''
            opportunity.title = f'{opportunity.title} (copy)'
            opportunity._state.adding = True
            opportunity.save()
            duplicates += 1
        label = 'opportunity' if duplicates == 1 else 'opportunities'
        self.message_user(
            request,
            f'{duplicates} {label} duplicated with a new ID. '
            'Update the dates and details before sharing them.',
            messages.SUCCESS,
        )


class Scheme(Opportunity):
    class Meta:
        proxy = True
        verbose_name = 'Government scheme'
        verbose_name_plural = 'Government schemes'


class Scholarship(Opportunity):
    class Meta:
        proxy = True
        verbose_name = 'Scholarship'
        verbose_name_plural = 'Scholarships'


class Internship(Opportunity):
    class Meta:
        proxy = True
        verbose_name = 'Internship'
        verbose_name_plural = 'Internships'


@admin.register(Scheme)
class SchemeAdmin(OpportunityAdmin):
    opportunity_type = Opportunity.OpportunityType.SCHEME


@admin.register(Scholarship)
class ScholarshipAdmin(OpportunityAdmin):
    opportunity_type = Opportunity.OpportunityType.SCHOLARSHIP


@admin.register(Internship)
class InternshipAdmin(OpportunityAdmin):
    opportunity_type = Opportunity.OpportunityType.INTERNSHIP


@admin.register(ScholarshipProfile)
class ScholarshipProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'education_level',
        'domicile_state',
        'community_category',
        'gender',
        'previous_marks',
    )
    list_filter = ('education_level', 'gender', 'community_category', 'domicile_state')
    search_fields = (
        'user__username',
        'user__email',
        'user__first_name',
        'current_course_name',
    )
    list_select_related = ('user',)
    ordering = ('user__username',)
