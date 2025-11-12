from django.contrib import admin
from .models import Projeto, Circuito, Resultado

@admin.register(Projeto)
class ProjetoAdmin(admin.ModelAdmin):
    list_display = ['nome', 'tensao', 'comprimento_total', 'probabilidade_falha_desejada', 'created_at']
    list_filter = ['nivel_vibracao', 'ip_rating', 'created_at']
    search_fields = ['nome']
    readonly_fields = ['created_at']

@admin.register(Circuito)
class CircuitoAdmin(admin.ModelAdmin):
    list_display = ['projeto', 'nome_sinal', 'corrente_maxima', 'tipo_sinal']
    list_filter = ['tipo_sinal', 'projeto']
    search_fields = ['nome_sinal', 'projeto__nome']

@admin.register(Resultado)
class ResultadoAdmin(admin.ModelAdmin):
    list_display = ['projeto', 'custo_total', 'peso_total', 'nivel_risco', 'created_at']
    list_filter = ['nivel_risco', 'created_at']
    readonly_fields = ['created_at']
    search_fields = ['projeto__nome']