from django.shortcuts import render, redirect
from django.contrib import messages
from django.db.models import Sum
# Importamos o novo RegistrarVendaForm
from .forms import AdicionarLoteForm, RegistrarProducaoForm, RegistrarVendaForm
from .models import LoteEstoque, Metrica, Produto
from django import forms # Necessário para capturar o forms.ValidationError

def menu_principal(request):
    """ Uma view simples para o menu principal. """
    ultimos_lotes = LoteEstoque.objects.all()[:5]
    
    # Puxa o lucro para o menu
    lucro_total, created = Metrica.objects.get_or_create(
        chave='lucro_realizado',
        defaults={'valor': 0}
    )
    
    context = {
        'ultimos_lotes': ultimos_lotes,
        'lucro_total': lucro_total.valor
    }
    return render(request, 'estoque/menu_principal.html', context)


def adicionar_lote_estoque(request):
    """
    Esta view permanece 100% igual.
    """
    if request.method == 'POST':
        form = AdicionarLoteForm(request.POST)
        
        if form.is_valid():
            try:
                lote = form.salvar()
                messages.success(
                    request, 
                    f"Sucesso! Lote de {lote.produto.nome} adicionado ao estoque."
                )
                return redirect('adicionar_lote')

            except Exception as e:
                messages.error(request, f"Ocorreu um erro ao salvar: {e}")
    else:
        form = AdicionarLoteForm()

    context = {
        'form': form
    }
    return render(request, 'estoque/adicionar_lote.html', context)

def registrar_producao(request):
    """
    Página para registrar a produção.
    A lógica da view é a mesma, mas a mensagem de sucesso mudou.
    """
    if request.method == 'POST':
        form = RegistrarProducaoForm(request.POST)
        if form.is_valid():
            try:
                # --- MUDANÇA AQUI ---
                # O form.salvar() agora retorna uma tupla diferente
                (nome_receita, qtd_produzida, 
                 un_base, custo_tot, custo_un) = form.salvar()
                
                # --- Nova mensagem de sucesso ---
                messages.success(
                    request,
                    f"Produção de '{nome_receita}' registrada! "
                    f"{qtd_produzida:.2f} {un_base} adicionados ao estoque. "
                    f"Custo total: R$ {custo_tot:.2f} (Custo unitário: R$ {custo_un:.6f})"
                )
                return redirect('registrar_producao')

            except forms.ValidationError as e:
                form.add_error(None, e)
            except Exception as e:
                messages.error(request, f"Ocorreu um erro inesperado: {e}")
    
    else:
        form = RegistrarProducaoForm()

    context = {
        'form': form
    }
    return render(request, 'estoque/registrar_producao.html', context)


# ---
# --- NOVA VIEW DE VENDA ---
# ---
def registrar_venda(request):
    """
    Página para registrar a VENDA de produtos acabados (Ex: biscoitos).
    É aqui que o lucro é calculado.
    """
    if request.method == 'POST':
        form = RegistrarVendaForm(request.POST)
        if form.is_valid():
            try:
                # A mágica acontece na função salvar() do formulário
                (nome_produto, qtd_vendida, 
                 custo_venda, lucro) = form.salvar()
                
                messages.success(
                    request,
                    f"Venda de {qtd_vendida}x '{nome_produto}' registrada! "
                    f"Custo: R$ {custo_venda:.2f}, Lucro: R$ {lucro:.2f}"
                )
                return redirect('registrar_venda')

            except forms.ValidationError as e:
                # Captura erros de lógica (ex: estoque insuficiente)
                form.add_error(None, e)
            except Exception as e:
                messages.error(request, f"Ocorreu um erro inesperado: {e}")
    
    else:
        form = RegistrarVendaForm()

    context = {
        'form': form
    }
    # Precisamos criar este template depois
    return render(request, 'estoque/registrar_venda.html', context)


def visualizar_estoque(request):
    """
    Página que mostra o estoque atual, agora separado
    por Ingredientes e Produtos Acabados.
    """
    
    # 1. Busca estoque de INGREDIENTES
    estoque_ingredientes = Produto.objects.filter(
        e_composto=False, # <-- Falso
        loteestoque__quantidade_atual__gt=0
    ).annotate(
        quantidade_total=Sum('loteestoque__quantidade_atual')
    ).values(
        'nome', 
        'unidade_base', 
        'quantidade_total'
    ).order_by('nome')

    # 2. Busca estoque de PRODUTOS ACABADOS
    estoque_acabados = Produto.objects.filter(
        e_composto=True, # <-- Verdadeiro
        loteestoque__quantidade_atual__gt=0
    ).annotate(
        quantidade_total=Sum('loteestoque__quantidade_atual')
    ).values(
        'nome', 
        'unidade_base', 
        'quantidade_total'
    ).order_by('nome')

    # 3. Busca lucro total
    lucro_total, created = Metrica.objects.get_or_create(
        chave='lucro_realizado',
        defaults={'valor': 0}
    )

    # --- Contexto alterado ---
    context = {
        'estoque_ingredientes': estoque_ingredientes,
        'estoque_acabados': estoque_acabados,
        'lucro_total': lucro_total.valor
    }
    # Precisamos atualizar este template depois
    return render(request, 'estoque/visualizar_estoque.html', context)