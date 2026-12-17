"""Project URL configuration: admin is built in; pages owns the public site URLs."""
from django.urls import include, path

from pages.admin import admin_site

urlpatterns = [
    path('admin/', admin_site.urls),
    path('', include('pages.urls')),
]
