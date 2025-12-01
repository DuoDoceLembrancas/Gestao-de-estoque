from django import forms
from decimal import Decimal
from .models import Produto, LoteEstoque, UNIDADE_TIPOS, CONVERSOES_PARA_BASE
from django.db import transaction
from django.db.models import Sum, F
from .models import ReceitaIngrediente, LoteEstoque, Metrica

# Criamos uma lista de TODAS as unidades de compra possíveis
UNIDADE_COMPRA_CHOICES = [
    ('g', 'Grama (g)'),
    ('kg', 'Quilograma (kg)'),
    ('ml', 'Mililitro (ml)'),
    ('l', 'Litro (l)'),
    ('un', 'Unidade (un)'),
]

class AdicionarLoteForm(forms.Form):

    """
    Este formulário substitui a lógica de 'input()' do seu script.
    (Permanece Inalterado)
    """

    # 1. 'Qual ingrediente você comprou?'
    produto = forms.ModelChoiceField(
        queryset=Produto.objects.filter(e_composto=False),
        label="Ingrediente",
        empty_label="--- Selecione um ingrediente ---"
    )

    # 2. 'Em qual unidade você comprou?'
    unidade_compra = forms.ChoiceField(
        choices=UNIDADE_COMPRA_CHOICES,
        label="Unidade da Compra"
    )

    # 3. 'Qual a quantidade comprada?'
    quantidade_compra = forms.DecimalField(
        label="Quantidade Comprada",
        min_value=Decimal('0.01'),
        max_digits=10,
        decimal_places=2
    )

    # 4. 'Qual foi o CUSTO TOTAL deste lote?'
    custo_total_compra = forms.DecimalField(
        label="Custo Total do Lote (R$)",
        min_value=Decimal('0.01'),
        max_digits=10,
        decimal_places=2
    )

    def clean(self):
        """
        Aqui fazemos a validação cruzada (a lógica de erro do seu script).
        """
        cleaned_data = super().clean()
        produto = cleaned_data.get('produto')
        unidade_compra = cleaned_data.get('unidade_compra')

        if not produto or not unidade_compra:
            return cleaned_data

        tipo_unidade_produto = produto.tipo_unidade
        tipo_unidade_compra = UNIDADE_TIPOS.get(unidade_compra)

        if tipo_unidade_produto != tipo_unidade_compra:
            raise forms.ValidationError(
                f"Erro de Incompatibilidade: O produto '{produto.nome}' "
                f"é medido em '{tipo_unidade_produto}', mas você está "
                f"tentando comprar em '{unidade_compra}' ({tipo_unidade_compra})."
            )

        return cleaned_data

    def salvar(self):
        """
        Esta função faz a parte de CONVERSÃO e INSERT do seu script.
        """
        data = self.cleaned_data
        produto = data['produto']
        unidade_compra = data['unidade_compra']
        quantidade_compra = data['quantidade_compra']
        custo_total_compra = data['custo_total_compra']

        fator_conversao = Decimal(CONVERSOES_PARA_BASE[unidade_compra])
        quantidade_base = quantidade_compra * fator_conversao

        if quantidade_base == 0:
             custo_unitario_base = Decimal('0.0')
        else:
             custo_unitario_base = custo_total_compra / quantidade_base

        lote = LoteEstoque.objects.create(
            produto=produto,
            quantidade_atual=float(quantidade_base),
            preco_custo_unitario_base=custo_unitario_base
        )
        return lote

class RegistrarProducaoForm(forms.Form):
    """
    Formulário para registrar a produção de uma receita.
    AGORA, ele consome ingredientes e CRIA um lote de produto acabado.
    """
    
    # 1. 'Qual receita será produzida?'
    receita = forms.ModelChoiceField(
        queryset=Produto.objects.filter(e_composto=True),
        label="Receita a Produzir",
        empty_label="--- Selecione uma receita ---"
    )
    
    # 2. 'Quantas 'receitas' de...?'
    quantidade_produzida = forms.IntegerField(
        label="Quantidade de 'Receitas' (Lotes)",
        min_value=1,
        initial=1,
        help_text="Quantas vezes a receita foi executada. Ex: 2"
    )
    
    # --- CAMPO 'preco_venda_total' FOI REMOVIDO ---

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['receita'].widget.attrs.update({'class': 'form-select'})
        self.fields['quantidade_produzida'].widget.attrs.update({'class': 'form-control'})

    def salvar(self):
        """
        Executa a lógica de transação:
        1. Verifica estoque de ingredientes.
        2. Debita ingredientes (FIFO).
        3. Calcula o custo total da produção.
        4. Calcula o custo unitário do produto final (ex: 1 biscoito).
        5. CRIA um novo LoteEstoque para o produto final.
        """
        data = self.cleaned_data
        receita = data['receita'] # Ex: Produto "Bolo de Chocolate"
        quantidade_produzida = data['quantidade_produzida'] # Ex: 2 (fize 2 bolos)
        
        custo_producao_total = Decimal('0.0')
        
        # 1. Busca a ficha técnica
        ingredientes_necessarios = ReceitaIngrediente.objects.filter(receita=receita)
        
        if not ingredientes_necessarios.exists():
            raise forms.ValidationError(
                f"A receita '{receita.nome}' não possui ingredientes cadastrados. "
                "Cadastre a ficha técnica no painel Admin."
            )

        # 2. Inicia a transação (TUDO ou NADA)
        with transaction.atomic():
            
            # 3. VERIFICAÇÃO DE ESTOQUE (PRIMEIRO LOOP)
            for item_receita in ingredientes_necessarios:
                ingrediente = item_receita.ingrediente
                qtd_total_debitar_float = item_receita.quantidade_necessaria * quantidade_produzida
                
                estoque_agregado = LoteEstoque.objects.filter(
                    produto=ingrediente
                ).aggregate(total=Sum('quantidade_atual'))
                
                estoque_total = estoque_agregado['total'] or 0.0

                if estoque_total < qtd_total_debitar_float:
                    raise forms.ValidationError(
                        f"ESTOQUE INSUFICIENTE DE '{ingrediente.nome}'. "
                        f"Necessário: {qtd_total_debitar_float:.2f} {ingrediente.unidade_base}, "
                        f"Em estoque: {estoque_total:.2f} {ingrediente.unidade_base}"
                    )

            # 4. DÉBITO FIFO E CÁLCULO DE CUSTO (SEGUNDO LOOP)
            for item_receita in ingredientes_necessarios:
                ingrediente = item_receita.ingrediente
                qtd_total_debitar = item_receita.quantidade_necessaria * quantidade_produzida
                
                lotes_disponiveis = LoteEstoque.objects.filter(
                    produto=ingrediente,
                    quantidade_atual__gt=0
                ).order_by('data_compra')

                for lote in lotes_disponiveis:
                    if qtd_total_debitar <= 0:
                        break
                    
                    qtd_lote = lote.quantidade_atual
                    custo_lote = lote.preco_custo_unitario_base
                    
                    if qtd_total_debitar >= qtd_lote:
                        custo_producao_total += Decimal(qtd_lote) * custo_lote
                        lote.quantidade_atual = 0.0
                        qtd_total_debitar -= qtd_lote
                    else:
                        custo_producao_total += Decimal(qtd_total_debitar) * custo_lote
                        lote.quantidade_atual = F('quantidade_atual') - qtd_total_debitar
                        qtd_total_debitar = 0.0
                    
                    lote.save()

            # 5. CÁLCULO DE CUSTO UNITÁRIO E CRIAÇÃO DO LOTE DE PRODUTO ACABADO
            
            # Busca o rendimento (Ex: 800 biscoitos)
            rendimento_por_receita = receita.rendimento_receita
            if rendimento_por_receita <= 0:
                raise forms.ValidationError(
                    f"Erro: A receita '{receita.nome}' está com rendimento 0 ou negativo. "
                    "Corrija no cadastro do produto."
                )

            # Quantidade total de itens produzidos (Ex: 2 receitas * 800 biscoitos = 1600)
            quantidade_total_produzida = rendimento_por_receita * quantidade_produzida
            
            # Custo unitário do item (Ex: Custo Total / 1600 biscoitos)
            custo_unitario_acabado = custo_producao_total / Decimal(quantidade_total_produzida)

            # 6. CRIA O NOVO LOTE DO PRODUTO ACABADO (Ex: Biscoitos)
            LoteEstoque.objects.create(
                produto=receita, # O "produto" é a própria receita (Ex: "Biscoito Amanteigado")
                quantidade_atual=float(quantidade_total_produzida),
                preco_custo_unitario_base=custo_unitario_acabado
            )
            
            # --- NÃO HÁ MAIS CÁLCULO DE LUCRO AQUI ---
            
            # Retorna dados para a mensagem de sucesso
            return (
                receita.nome, 
                quantidade_total_produzida, 
                receita.unidade_base,
                custo_producao_total,
                custo_unitario_acabado
            )

# ---
# --- NOVO FORMULÁRIO DE VENDA ---
# ---

class RegistrarVendaForm(forms.Form):
    """
    Formulário para VENDER os produtos acabados (biscoitos, bolos, etc.)
    e registrar o lucro.
    """

    # 1. 'Qual produto você vendeu?'
    produto = forms.ModelChoiceField(
        queryset=Produto.objects.filter(e_composto=True), # Só vende receitas
        label="Produto Vendido",
        empty_label="--- Selecione o produto ---"
    )
    
    # 2. 'Quantas unidades?'
    quantidade_vendida = forms.FloatField(
        label="Quantidade Vendida",
        min_value=0.01
    )

    # 3. 'Qual o PREÇO DE VENDA TOTAL...?'
    preco_venda_total = forms.DecimalField(
        label="Preço de Venda Total (R$)",
        min_value=Decimal('0.01'),
        max_digits=10,
        decimal_places=2
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produto'].widget.attrs.update({'class': 'form-select'})
        self.fields['quantidade_vendida'].widget.attrs.update({'class': 'form-control'})
        self.fields['preco_venda_total'].widget.attrs.update({'class': 'form-control'})
    
    def clean(self):
        """
        Validação de estoque ANTES de tentar salvar.
        """
        cleaned_data = super().clean()
        produto = cleaned_data.get('produto')
        quantidade_vendida = cleaned_data.get('quantidade_vendida')

        if not produto or not quantidade_vendida:
            return cleaned_data
        
        # Verifica se o total em estoque é suficiente
        estoque_agregado = LoteEstoque.objects.filter(
            produto=produto
        ).aggregate(total=Sum('quantidade_atual'))
        
        estoque_total = estoque_agregado['total'] or 0.0

        if estoque_total < quantidade_vendida:
            raise forms.ValidationError(
                f"ESTOQUE INSUFICIENTE DE '{produto.nome}'. "
                f"Disponível: {estoque_total:.2f} {produto.unidade_base}, "
                f"Solicitado: {quantidade_vendida:.2f} {produto.unidade_base}"
            )
        
        return cleaned_data

    def salvar(self):
        """
        Executa a lógica de Venda:
        1. Debita o produto acabado (FIFO).
        2. Calcula o CUSTO dessa venda (baseado nos lotes).
        3. Calcula o LUCRO (Preço Venda - Custo).
        4. Salva o lucro na métrica.
        """
        data = self.cleaned_data
        produto = data['produto'] # Ex: Biscoito
        quantidade_vendida = data['quantidade_vendida'] # Ex: 50
        preco_venda_total = data['preco_venda_total'] # Ex: R$ 75,00
        
        custo_venda_total = Decimal('0.0')
        qtd_total_debitar = float(quantidade_vendida) # Copia para o loop
        
        with transaction.atomic():
            
            # 1. DÉBITO FIFO (dos produtos acabados)
            lotes_disponiveis = LoteEstoque.objects.filter(
                produto=produto,
                quantidade_atual__gt=0
            ).order_by('data_compra')

            for lote in lotes_disponiveis:
                if qtd_total_debitar <= 0:
                    break
                
                qtd_lote = lote.quantidade_atual
                custo_lote = lote.preco_custo_unitario_base
                
                if qtd_total_debitar >= qtd_lote:
                    # Consome o lote inteiro
                    custo_venda_total += Decimal(qtd_lote) * custo_lote
                    lote.quantidade_atual = 0.0
                    qtd_total_debitar -= qtd_lote
                else:
                    # Consome parte do lote
                    custo_venda_total += Decimal(qtd_total_debitar) * custo_lote
                    lote.quantidade_atual = F('quantidade_atual') - qtd_total_debitar
                    qtd_total_debitar = 0.0
                
                lote.save()

            # 2. Salva o lucro
            lucro_venda = preco_venda_total - custo_venda_total
            
            metrica_lucro, created = Metrica.objects.get_or_create(
                chave='lucro_realizado',
                defaults={'valor': Decimal('0.00')}
            )
            
            metrica_lucro.valor = F('valor') + lucro_venda
            metrica_lucro.save()
            
            # Retorna dados para a mensagem de sucesso
            return (
                produto.nome, 
                quantidade_vendida,
                custo_venda_total, 
                lucro_venda
            )