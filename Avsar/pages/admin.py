"""Admin configuration for the Avsar opportunity catalogue.

The admin is the content-management surface for the site. Each catalogue type
gets its own section, built from a proxy model over ``Opportunity`` so schemes,
scholarships and internships never mix in one list. Accounts and scholarship
profiles stay visible for support work, and the admin home page is a dashboard
of what is live, what is closing and what needs attention.
"""

import json

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.validators import URLValidator
from django.utils.html import format_html

from .models import Opportunity, ScholarshipProfile

admin.site.site_header = 'Avsar administration'
admin.site.site_title = 'Avsar admin'
admin.site.index_title = 'Manage the opportunity catalogue'
admin.site.index_template = 'admin/avsar_index.html'

MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # Vercel caps request bodies at ~4.5 MB.


class OpportunityAdminForm(forms.ModelForm):
    """Validate the fields that the public site depends on.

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
        self.fields['deadline'].help_text = (
            'Shown to students as-is. Dates like "15 Nov 2026" also fill in the '
            'closing date below.'
        )
        self.fields['deadline_date'].help_text = (
            'Used to hide the record automatically once the deadline passes.'
        )
        self.fields['verified'].help_text = 'Verification note, e.g. "21 Oct 2026" or "Official portal".'
        self.fields['mode'].help_text = 'How students apply, e.g. "MY Bharat Portal".'
        self.fields['image'].help_text = (
            'External image URL (https://...). Used when no file is uploaded below.'
        )
        self.fields['image_file'].help_text = (
            'Upload a JPG, PNG or WebP up to 4 MB. Takes precedence over the URL.'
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
            'status': 'Status',
            'image': 'Image URL',
            'image_file': 'Upload image',
            'benefit': 'Benefit summary',
            'deadline': 'Last application date (display text)',
            'deadline_date': 'Last application date',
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

        if settings.RUNNING_ON_VERCEL and not settings.REMOTE_MEDIA_ENABLED:
            self.fields['image_file'].help_text = (
                'Uploads need object storage on Vercel. Add AWS_STORAGE_BUCKET_NAME '
                '(see README) or use the image URL field instead.'
            )

    def clean_official_link(self):
        value = self.cleaned_data.get('official_link', '').strip()
        URLValidator(schemes=['http', 'https'])(value)
        return value

    def clean_image(self):
        value = self.cleaned_data.get('image', '').strip()
        if value:
            URLValidator(schemes=['http', 'https'])(value)
        return value

    def clean_image_file(self):
        image = self.cleaned_data.get('image_file')
        is_new_upload = bool(image) and not getattr(image, '_committed', True)
        if not is_new_upload:
            return image
        if settings.RUNNING_ON_VERCEL and not settings.REMOTE_MEDIA_ENABLED:
            raise forms.ValidationError(
                'Image uploads need object storage on Vercel. Set '
                'AWS_STORAGE_BUCKET_NAME (see README) or use an image URL.'
            )
        if image.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError('Images must be 4 MB or smaller.')
        return image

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

    list_display = (
        'status_badge',
        'image_thumb',
        'title',
        'provider',
        'deadline_date',
        'category',
        'state',
    )
    list_display_links = ('title',)
    list_filter = ('status', 'deadline_date', 'category', 'state', 'gender', 'min_education', 'pwd_only')
    search_fields = ('title', 'provider', 'description', 'official_link', 'category', 'state')
    ordering = ('title',)
    list_per_page = 25
    save_on_top = True
    readonly_fields = ('opportunity_id', 'image_preview')
    actions = ('publish_selected', 'draft_selected', 'archive_selected', 'duplicate_selected')
    fieldsets = (
        ('Overview', {
            'fields': (
                'opportunity_id',
                'status',
                'title',
                'provider',
                'benefit',
                'deadline',
                'deadline_date',
                'official_link',
            ),
        }),
        ('Media', {
            'fields': ('image', 'image_file', 'image_preview'),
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
        ('Provenance', {
            'classes': ('collapse',),
            'fields': ('verified', 'mode'),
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

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        if obj is None:
            return '—'
        label = obj.get_status_display()
        note = format_html('<span class="status-note">deadline passed</span>') if obj.is_closed else ''
        return format_html(
            '<span class="status-pill status-{}">{}</span>{}',
            obj.status,
            label,
            note,
        )

    @admin.display(description='Image')
    def image_thumb(self, obj):
        url = obj.display_image if obj else ''
        if not url:
            return '—'
        return format_html(
            '<img src="{}" alt="" class="list-image-thumb" loading="lazy">',
            url,
        )

    @admin.display(description='Current image')
    def image_preview(self, obj):
        url = obj.display_image if obj else ''
        if not url:
            return 'No image yet'
        source = 'Uploaded file' if obj and obj.image_file else 'External URL'
        return format_html(
            '<figure class="image-preview">'
            '<img src="{}" alt="">'
            '<figcaption>{}</figcaption>'
            '</figure>',
            url,
            source,
        )

    @admin.action(description='Publish selected opportunities')
    def publish_selected(self, request, queryset):
        updated = queryset.update(status=Opportunity.Status.PUBLISHED)
        self.message_user(
            request,
            f'{updated} opportunit{"y" if updated == 1 else "ies"} published. '
            'Records past their deadline stay hidden from the site.',
            messages.SUCCESS,
        )

    @admin.action(description='Move selected opportunities to draft')
    def draft_selected(self, request, queryset):
        updated = queryset.update(status=Opportunity.Status.DRAFT)
        self.message_user(
            request,
            f'{updated} opportunit{"y" if updated == 1 else "ies"} moved to draft '
            'and hidden from the site.',
            messages.SUCCESS,
        )

    @admin.action(description='Archive selected opportunities')
    def archive_selected(self, request, queryset):
        updated = queryset.update(status=Opportunity.Status.ARCHIVED)
        self.message_user(
            request,
            f'{updated} opportunit{"y" if updated == 1 else "ies"} archived and '
            'hidden from the site.',
            messages.SUCCESS,
        )

    @admin.action(description='Duplicate selected opportunities')
    def duplicate_selected(self, request, queryset):
        duplicates = 0
        for opportunity in queryset:
            opportunity.pk = None
            opportunity.id = ''
            opportunity.title = f'{opportunity.title} (copy)'
            opportunity.status = Opportunity.Status.DRAFT
            opportunity._state.adding = True
            opportunity.save()
            duplicates += 1
        label = 'opportunity' if duplicates == 1 else 'opportunities'
        self.message_user(
            request,
            f'{duplicates} {label} duplicated as drafts with a new ID. '
            'Update the dates and details, then publish.',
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
