from django.db import models
import json

class Projeto(models.Model):
    nome = models.CharField(max_length=200)
    comprimento_total = models.FloatField()
    num_ramificacoes = models.IntegerField()
    tensao = models.FloatField()
    num_vias = models.IntegerField()
    temperatura_min = models.FloatField()
    temperatura_max = models.FloatField()
    nivel_vibracao = models.CharField(max_length=50)
    ip_rating = models.CharField(max_length=10)
    custo_alvo = models.FloatField()
    probabilidade_falha_desejada = models.FloatField(default=30.0)
    peso_maximo = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

class Circuito(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE)
    nome_sinal = models.CharField(max_length=100)
    corrente_maxima = models.FloatField()
    tipo_sinal = models.CharField(max_length=20, choices=[('potencia', 'Potência'), ('sinal', 'Sinal')])
    queda_tensao_max = models.FloatField()

class Resultado(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE)
    bom_otimizada = models.TextField()  # JSON
    custo_total = models.FloatField()
    peso_total = models.FloatField()
    probabilidade_falha = models.FloatField()
    nivel_risco = models.CharField(max_length=20)
    recomendacoes = models.TextField()  # JSON
    processing_time_seconds = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)