"""Project URL configuration: Django admin and public site routes."""
from django.urls import include, path

from pages.admin import avsar_admin_site

urlpatterns = [
    path('admin/', avsar_admin_site.urls),
    path('', include('pages.urls')),
]
