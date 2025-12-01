from django.urls import path
from . import views

urlpatterns = [
    # Rota: http://127.0.0.1:8000/
    path('', views.menu_principal, name='menu_principal'),

    # Rota: http://127.0.0.1:8000/adicionar-lote/
    path(
        'adicionar-lote/', 
        views.adicionar_lote_estoque, 
        name='adicionar_lote'
    ),
    # Rota: http://127.0.0.1:8000/registrar-producao/
    path(
        'registrar-producao/', 
        views.registrar_producao, 
        name='registrar_producao'
    ),
    
    # --- NOVA ROTA ---
    # Rota: http://127.0.0.1:8000/registrar-venda/
    path(
        'registrar-venda/',
        views.registrar_venda,
        name='registrar_venda'
    ),
    
    # Rota: http://127.0.0.1:8000/visualizar-estoque/
    path(
        'visualizar-estoque/', 
        views.visualizar_estoque, 
        name='visualizar_estoque'
    ),
]