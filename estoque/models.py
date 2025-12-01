from django.db import models
from django.core.exceptions import ValidationError
from decimal import Decimal

# Nossos dicionários 'UNIDADES_BASE' e 'CONVERSOES' viram constantes
# Isso é muito mais robusto, pois os dados ficam centralizados

# 1. Mapeamento de unidade para 'tipo' (peso, volume, unidade)
UNIDADE_TIPOS = {
    'g': 'peso',
    'kg': 'peso',
    'ml': 'volume',
    'l': 'volume',
    'un': 'unidade',
}

# 2. Fatores de conversão para a UNIDADE BASE (g, ml, un)
# A unidade base é sempre 1.0
CONVERSOES_PARA_BASE = {
    'g': 1.0,
    'kg': 1000.0,
    'ml': 1.0,
    'l': 1000.0,
    'un': 1.0,
}

# 3. Opções para os campos 'ChoiceField'
UNIDADE_BASE_CHOICES = [
    ('g', 'Grama (g)'),
    ('ml', 'Mililitro (ml)'),
    ('un', 'Unidade (un)'),
]

TIPO_UNIDADE_CHOICES = [
    ('peso', 'Peso'),
    ('volume', 'Volume'),
    ('unidade', 'Unidade'),
]

class Produto(models.Model):
    """
    Representa um ingrediente ou produto final.
    Substitui a tabela 'produtos' do script.
    """
    nome = models.CharField(max_length=100, unique=True, verbose_name="Nome")
    
    # A 'unidade_base' do seu script.
    unidade_base = models.CharField(
        max_length=3, 
        choices=UNIDADE_BASE_CHOICES,
        verbose_name="Unidade Base"
    )
    
    # O 'tipo' (peso, volume, un) que você validava com UNIDADES_BASE
    tipo_unidade = models.CharField(
        max_length=10, 
        choices=TIPO_UNIDADE_CHOICES,
        verbose_name="Tipo de Unidade"
    )
    
    # O 'e_composto' do seu script.
    e_composto = models.BooleanField(
        default=False, 
        verbose_name="É um produto composto?"
    )
    
    # --- NOVO CAMPO ---
    # Se 'e_composto' for True, quanto ele rende? (ex: 800 unidades)
    # O 'verbose_name' explica que é a unidade base do *próprio* produto
    # Ex: Receita "Massa de Biscoito" -> unidade_base="un" -> rendimento=800
    rendimento_receita = models.FloatField(
        default=1.0,
        verbose_name="Rendimento da Receita (em unidade base)",
        help_text="Quantas unidades (un, g, ml) esta receita produz."
    )

    def __str__(self):
        return f"{self.nome} ({self.unidade_base})"

    def clean(self):
        # Validação de consistência (mesma lógica do seu script)
        if UNIDADE_TIPOS.get(self.unidade_base) != self.tipo_unidade:
            raise ValidationError(
                f"Inconsistência: A unidade base '{self.unidade_base}' "
                f"não é do tipo '{self.tipo_unidade}'."
            )

    class Meta:
        verbose_name = "Produto (Ingrediente/Receita)"
        verbose_name_plural = "Produtos (Ingredientes/Receitas)"
        ordering = ['nome']


class LoteEstoque(models.Model):
    """
    Representa um lote de um ingrediente OU PRODUTO ACABADO.
    """
    produto = models.ForeignKey(
        Produto, 
        on_delete=models.CASCADE,
        # --- ALTERAÇÃO AQUI ---
        # A restrição 'limit_choices_to' foi REMOVIDA.
        # Agora o LoteEstoque pode guardar ingredientes E produtos compostos.
        verbose_name="Produto"
    )
    
    # Seu script salvava 'quantidade_atual'.
    quantidade_atual = models.FloatField(
        verbose_name="Quantidade Atual (em unidade base)"
    )
    
    # Seu script salvava 'preco_custo_unitario'.
    # Usamos DecimalField para dinheiro, NUNCA FloatField.
    preco_custo_unitario_base = models.DecimalField(
        max_digits=12, 
        decimal_places=6, # 6 casas, como no seu ':.6f'
        verbose_name="Preço de Custo Unitário (R$/un. base)"
    )
    
    data_compra = models.DateTimeField(
        auto_now_add=True, 
        verbose_name="Data da Compra/Produção"
    )

    def __str__(self):
        return (f"Lote de {self.produto.nome} - "
                f"{self.quantidade_atual:.2f} {self.produto.unidade_base} "
                f"@ R$ {self.preco_custo_unitario_base:.6f}")

    class Meta:
        verbose_name = "Lote de Estoque"
        verbose_name_plural = "Lotes de Estoque"
        ordering = ['-data_compra'] # Mantém o FIFO (mais antigo primeiro)

class ReceitaIngrediente(models.Model):
    """
    Representa a ficha técnica (a tabela 'receitas_definidas').
    Define quais ingredientes e qual quantidade formam uma receita.
    """
    receita = models.ForeignKey(
        Produto,
        on_delete=models.CASCADE,
        limit_choices_to={'e_composto': True},
        verbose_name="Receita (Produto Composto)",
        related_name="ingredientes_da_receita"
    )
    ingrediente = models.ForeignKey(
        Produto,
        on_delete=models.PROTECT, # Impede excluir um ingrediente se ele for usado
        limit_choices_to={'e_composto': False},
        verbose_name="Ingrediente"
    )
    # A 'quantidade_necessaria' do seu script.
    # Armazenada na unidade base do ingrediente (ex: 100g de farinha).
    quantidade_necessaria = models.FloatField(
        verbose_name="Quantidade Necessária (em un. base)"
    )

    def __str__(self):
        return (f"{self.ingrediente.nome} ({self.quantidade_necessaria} "
                f"{self.ingrediente.unidade_base})")
    
    class Meta:
        verbose_name = "Ingrediente da Receita"
        verbose_name_plural = "Ingredientes da Receita"
        # Garante que um ingrediente só apareça uma vez por receita
        unique_together = ('receita', 'ingrediente')


class Metrica(models.Model):
    """
    Representa a tabela 'metricas'.
    Um armazém simples de chave-valor para métricas globais.
    """
    chave = models.CharField(
        max_length=50, 
        unique=True, 
        primary_key=True,
        verbose_name="Chave da Métrica"
    )
    valor = models.DecimalField(
        max_digits=12, 
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name="Valor"
    )

    def __str__(self):
        return f"{self.chave}: {self.valor}"

    class Meta:
        verbose_name = "Métrica"
        verbose_name_plural = "Métricas"