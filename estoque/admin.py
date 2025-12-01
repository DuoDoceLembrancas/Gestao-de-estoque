from django.contrib import admin
from .models import Produto, LoteEstoque, ReceitaIngrediente, Metrica

class ReceitaIngredienteInline(admin.TabularInline):
    """ Permite editar ingredientes dentro da página da Receita (Produto) """
    model = ReceitaIngrediente
    fk_name = "receita" 
    extra = 1
    autocomplete_fields = ['ingrediente'] 

@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    # --- ALTERAÇÃO AQUI ---
    # Adicionado 'rendimento_receita' na lista
    list_display = ('nome', 'unidade_base', 'tipo_unidade', 'e_composto', 'rendimento_receita')
    list_filter = ('tipo_unidade', 'e_composto')
    search_fields = ('nome',)
    
    inlines = [ReceitaIngredienteInline]

    # --- NOVO BLOCO ---
    # Organiza a tela de edição
    fieldsets = (
        (None, {
            'fields': ('nome', 'unidade_base', 'tipo_unidade', 'e_composto')
        }),
        ('Configuração da Receita (Apenas se for "Produto Composto")', {
            'classes': ('collapse',), # Começa fechado
            'fields': ('rendimento_receita',),
            'description': 'Se este produto for uma receita (ex: "Biscoito"), '
                           'defina aqui quantas unidades (un, g, ml) ele rende.'
        }),
    )

@admin.register(LoteEstoque)
class LoteEstoqueAdmin(admin.ModelAdmin):
    # A 'data_compra' agora usará o verbose_name "Data da Compra/Produção"
    list_display = ('produto', 'data_compra', 'quantidade_atual', 'preco_custo_unitario_base')
    list_filter = ('produto', 'data_compra')
    search_fields = ('produto__nome',)
    readonly_fields = ('data_compra',)

@admin.register(Metrica)
class MetricaAdmin(admin.ModelAdmin):
    list_display = ('chave', 'valor')
    def has_add_permission(self, request):
        return False