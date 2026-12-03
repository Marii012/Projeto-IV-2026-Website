from django.urls import include, path

urlpatterns = [
    path('', include('laboratorio.urls')),
    path('api/', include('api.urls')),
]