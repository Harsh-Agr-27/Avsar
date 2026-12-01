"""Project URL configuration: admin is built in; pages owns the public site URLs."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('pages.urls')),
]

if settings.DEBUG:
    # In production, object storage (see settings) serves uploaded images.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
