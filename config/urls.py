from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Nürburg Coffee — администрирование"
admin.site.site_title = "Nürburg Coffee"
admin.site.index_title = "Управление сайтом"

urlpatterns = [
    path("competitions/", include("racing.urls")),
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("shop.urls")),
    path("feedback/", include("feedback.urls")),
]

# Раздача загруженных аватаров в режиме разработки (аналог php artisan storage:link)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
