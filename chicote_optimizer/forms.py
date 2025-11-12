from django import forms
from .models import Projeto, Circuito
from django.conf import settings
import pandas as pd
import os

class ProjetoForm(forms.ModelForm):
    class Meta:
        model = Projeto
        fields = '__all__'
        exclude = ['created_at']
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Chicote Shunt Porta-Malas'}),
            'comprimento_total': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '2.5'}),
            'num_ramificacoes': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '4'}),
            'tensao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '12.0'}),
            'num_vias': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '6'}),
            'temperatura_min': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '-40'}),
            'temperatura_max': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '125'}),
            'nivel_vibracao': forms.Select(choices=[
                ('Baixo', 'Baixo'), 
                ('Medio', 'Médio'), 
                ('Alto', 'Alto')
            ], attrs={'class': 'form-control'}),
            'ip_rating': forms.Select(choices=[], attrs={'class': 'form-control'}),
            'probabilidade_falha_desejada': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '30.0', 'min': '0', 'max': '100'}),
            'peso_maximo': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '800.0'}),
        }
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Popular dinamicamente as opções de IP com base nos conectores do CSV
        try:
            data_dir = os.path.join(settings.BASE_DIR, 'data')
            conectores_df = pd.read_csv(os.path.join(data_dir, 'conectores_.csv'), sep=';')
            ips = sorted(conectores_df['ip_rating'].dropna().unique().tolist())
            self.fields['ip_rating'].widget.choices = [(ip, ip) for ip in ips]
        except Exception:
            # Fallback padrão
            self.fields['ip_rating'].widget.choices = [('IP54', 'IP54'), ('IP65', 'IP65'), ('IP67', 'IP67'), ('IP68', 'IP68')]
        labels = {
            'nome': 'Nome do Chicote',
            'comprimento_total': 'Comprimento Total (m)',
            'num_ramificacoes': 'Número de Ramificações',
            'tensao': 'Tensão (V)',
            'num_vias': 'Número de Vias',
            'temperatura_min': 'Temperatura Mínima (°C)',
            'temperatura_max': 'Temperatura Máxima (°C)',
            'nivel_vibracao': 'Nível de Vibração',
            'ip_rating': 'Classificação IP',
            'probabilidade_falha_desejada': 'Probabilidade de Falha Desejada (%)',
            'peso_maximo': 'Peso Máximo (g)',
        }

CircuitoFormSet = forms.inlineformset_factory(
    Projeto, 
    Circuito, 
    fields=['nome_sinal', 'corrente_maxima', 'tipo_sinal', 'queda_tensao_max'],
    extra=3,
    can_delete=True,
    widgets={
        'nome_sinal': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Luz Freio'}),
        'corrente_maxima': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '5.0'}),
        'tipo_sinal': forms.Select(attrs={'class': 'form-control'}),
        'queda_tensao_max': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': '3.0'}),
    }
)
