from django.contrib import admin
from django.urls import path, include # Adicione 'include'

urlpatterns = [
    path('admin/', admin.site.urls),

    # Diz ao Django para incluir todas as URLs de 'estoque/urls.py'
    # na raiz do site.
    path('', include('estoque.urls')), 
]