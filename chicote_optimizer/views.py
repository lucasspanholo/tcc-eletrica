from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from .models import Projeto, Resultado
from .forms import ProjetoForm, CircuitoFormSet
from .ia_engine import ChicoteIAEngine
import time
import json
from django.http import HttpResponse
from django.template.loader import get_template
from xhtml2pdf import pisa
import os
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from django.conf import settings
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
import pandas as pd


def index(request):
    """Página inicial"""
    projetos_recentes = Projeto.objects.order_by('-created_at')[:5]
    return render(request, 'chicote_optimizer/index.html', {'projetos_recentes': projetos_recentes})

def novo_projeto(request):
    """Criar novo projeto"""
    if request.method == 'POST':
        try:
            # 1. PRIMEIRO: Processar dados do formulário
            requisitos = {
                'nome': request.POST.get('nome', 'Chicote Padrão'),
                'comprimento_total': float(request.POST.get('comprimento_total', 2.5)),
                'num_ramificacoes': int(request.POST.get('num_ramificacoes', 5)),
                'tensao': float(request.POST.get('tensao', 12)),
                'temperatura_min': float(request.POST.get('temperatura_min', -40)),
                'temperatura_max': float(request.POST.get('temperatura_max', 125)),
                'nivel_vibracao': request.POST.get('nivel_vibracao', 'Medio'),  # Corrigido
                'ip_rating': request.POST.get('ip_rating', 'IP67'),
                # custo_alvo fica como parâmetro interno para compatibilidade com IA
                'custo_alvo': float(request.POST.get('custo_alvo', 100)),
                'probabilidade_falha_desejada': float(request.POST.get('probabilidade_falha_desejada', 30.0)),
                'peso_maximo': float(request.POST.get('peso_maximo', 500)),
            }
            
            # Processar conectores
            conectores = []
            conector_vias = request.POST.getlist('conector_vias[]')
            conector_ips = request.POST.getlist('conector_ip[]')
            conector_pns = request.POST.getlist('conector_partnumber[]')
            
            for i, vias in enumerate(conector_vias):
                if vias and i < len(conector_ips):
                    item = {
                        'num_vias': int(vias),
                        'ip_rating': conector_ips[i]
                    }
                    if i < len(conector_pns):
                        pn_val = str(conector_pns[i] or '').strip()
                        if pn_val:
                            item['part_number'] = pn_val
                    conectores.append(item)

            # Processar acessórios
            acessorios = []
            acessorio_pns = request.POST.getlist('acessorio_part_number[]')
            for pn in acessorio_pns:
                pn = str(pn or '').strip()
                if pn:
                    acessorios.append({'part_number': pn})
            
            # Processar cabos
            cabos = []
            cabo_bitolas = request.POST.getlist('cabo_bitola_input[]')
            cabo_comprimentos = request.POST.getlist('cabo_comprimento[]')
            cabo_flexibilidades = request.POST.getlist('cabo_flexibilidade[]')
            
            corrente_maxima = 10.0
            num_vias_total = 4
            
            for i, bitola in enumerate(cabo_bitolas):
                if bitola and i < len(cabo_comprimentos) and i < len(cabo_flexibilidades):
                    corrente_estimada = float(bitola) * 15
                    corrente_maxima = max(corrente_maxima, corrente_estimada)
                    
                    cabos.append({
                        'bitola': float(bitola),
                        'comprimento': float(cabo_comprimentos[i]),
                        'flexibilidade': cabo_flexibilidades[i]
                    })
            
            if conectores:
                num_vias_total = max([c['num_vias'] for c in conectores])
            
            # Atualizar requisitos
            requisitos.update({
                'corrente_maxima': corrente_maxima,
                'num_vias': num_vias_total,
                'num_conectores': len(conectores) if conectores else 1,
                'num_circuitos': len(cabos) if cabos else 1,
                'conectores_especificados': conectores,
                'cabos_especificados': cabos,
                'acessorios_especificados': acessorios
            })
            
            # 2. SEGUNDO: Criar projeto no banco ANTES do processamento
            projeto = Projeto.objects.create(
                nome=requisitos['nome'],
                comprimento_total=requisitos['comprimento_total'],
                num_ramificacoes=requisitos['num_ramificacoes'],
                tensao=requisitos['tensao'],
                num_vias=requisitos['num_vias'],
                temperatura_min=requisitos['temperatura_min'],  # Campo estava faltando
                temperatura_max=requisitos['temperatura_max'],
                nivel_vibracao=requisitos['nivel_vibracao'],
                ip_rating=requisitos['ip_rating'],
                custo_alvo=requisitos['custo_alvo'],
                probabilidade_falha_desejada=requisitos['probabilidade_falha_desejada'],
                peso_maximo=requisitos['peso_maximo']
            )
            
            # 3. TERCEIRO: Processar com IA usando projeto criado
            return processar_projeto_com_ia(request, projeto, requisitos)
            
        except ValueError as e:
            messages.error(request, f'Erro nos dados fornecidos: {str(e)}')
        except Exception as e:
            messages.error(request, f'Erro ao criar projeto: {str(e)}')
            
        return redirect('index')
    
    # GET request - mostrar formulário vazio
    form = ProjetoForm()

    # Carregar opções dinâmicas a partir dos CSVs em /data
    data_dir = os.path.join(settings.BASE_DIR, 'data')
    connector_ip_options = []
    connector_rows = []
    accessory_type_options = []
    accessory_rows = []
    cable_bitola_options = []
    cable_flex_options = []
    cable_rows = []

    # Utilitário seguro para parsing de números (suporta vírgula decimal)
    def _parse_float(val, default=0.0):
        try:
            return float(str(val).replace(',', '.').strip())
        except Exception:
            return default

    try:
        conectores_df = pd.read_csv(os.path.join(data_dir, 'conectores_.csv'), sep=';', encoding='latin-1')
        # Normalizar nomes das colunas (remover espaços extras)
        conectores_df.columns = [str(c).strip() for c in conectores_df.columns]
        connector_ip_options = sorted(conectores_df['ip_rating'].dropna().unique().tolist())
        for _, row in conectores_df.iterrows():
            connector_rows.append({
                'part_number': str(row.get('part_number', '')).strip(),
                'num_vias': int(_parse_float(row.get('num_vias', 0), 0)),
                'ip_rating': str(row.get('ip_rating', '')).strip(),
                'custo_unitario_R_': _parse_float(row.get('custo_unitario_R_', 0), 0.0),
                'peso_unitario_kg': _parse_float(row.get('peso_unitario_kg', 0), 0.0),
            })
        connector_rows = [r for r in connector_rows if r['part_number']]
    except Exception:
        connector_ip_options = ['IP54', 'IP65', 'IP67', 'IP68']

    try:
        acessorios_df = pd.read_csv(os.path.join(data_dir, 'acessorios_.csv'), sep=';', encoding='latin-1')
        acessorios_df.columns = [str(c).strip() for c in acessorios_df.columns]
        accessory_type_options = sorted(acessorios_df['tipo_acessorio'].dropna().unique().tolist())
        # Preparar linhas completas para uso no template (seleção por part_number)
        for _, row in acessorios_df.iterrows():
            accessory_rows.append({
                'tipo_acessorio': str(row.get('tipo_acessorio', '')).strip(),
                'part_number': str(row.get('part_number', '')).strip(),
                'material': str(row.get('material', '')).strip(),
                'resistencia_temp_C': _parse_float(row.get('resistencia_temp_C', None), None),
                'resistencia_UV': str(row.get('resistencia_UV', '')).strip() if row.get('resistencia_UV', None) is not None else None,
                'custo_unitario_R_': _parse_float(row.get('custo_unitario_R_', 0), 0.0),
                'peso_unitario_kg': _parse_float(row.get('peso_unitario_kg', 0), 0.0),
            })
        # Filtrar registros sem part number
        accessory_rows = [r for r in accessory_rows if r['part_number']]
    except Exception:
        accessory_type_options = ['terminal', 'fusivel', 'rele', 'protetor', 'braçadeira']
        accessory_rows = []

    try:
        cabos_df = pd.read_csv(os.path.join(data_dir, 'cabos_variados.csv'), sep=';', encoding='latin-1')
        cabos_df.columns = [str(c).strip() for c in cabos_df.columns]
        # bitolas como floats para ordenação correta
        try:
            cable_bitola_options = sorted({_parse_float(b, b) for b in cabos_df['bitola_mm2'].dropna().tolist()})
        except Exception:
            cable_bitola_options = sorted(cabos_df['bitola_mm2'].dropna().unique().tolist())
        cable_flex_options = sorted(cabos_df['flexibilidade'].dropna().unique().tolist())
        for _, row in cabos_df.iterrows():
            cable_rows.append({
                'bitola_mm2': _parse_float(row.get('bitola_mm2', 0), 0.0),
                'corrente_max_A_ISO6722': _parse_float(row.get('corrente_max_A_ISO6722', 0), 0.0),
                'resistividade_Ohm_m': _parse_float(row.get('resistividade_Ohm_m', 0), 0.0),
                'peso_por_metro_kg': _parse_float(row.get('peso_por_metro_kg', 0), 0.0),
                'custo_por_metro_R_': _parse_float(row.get('custo_por_metro_R_', 0), 0.0),
                'temp_max_C': _parse_float(row.get('temp_max_C', 0), 0.0),
                'flexibilidade': str(row.get('flexibilidade', '')).strip(),
            })
    except Exception:
        cable_bitola_options = [0.5, 0.75, 1.0, 1.5, 2.5]
        cable_flex_options = ['rigido', 'semirigido', 'flexivel', 'extra_flexivel']

    return render(request, 'chicote_optimizer/novo_projeto.html', {
        'form': form,
        'connector_ip_options': connector_ip_options,
        'connector_rows': connector_rows,
        'accessory_type_options': accessory_type_options,
        'accessory_rows': accessory_rows,
        'cable_bitola_options': cable_bitola_options,
        'cable_flex_options': cable_flex_options,
        'cable_rows': cable_rows,
    })

def processar_projeto_com_ia(request, projeto, requisitos):
    """Processar projeto específico com IA Engine"""
    try:
        # Caminhos para dados (novos .xlsx em data_new, legado em data)
        data_path_new = os.path.join(settings.BASE_DIR, 'data_new')
        data_path_legacy = os.path.join(settings.BASE_DIR, 'data')

        # Verificar se diretório data_new existe
        if not os.path.exists(data_path_new):
            messages.error(request, f'''
                Pasta "data_new" não encontrada no caminho: {data_path_new}
                
                Para resolver:
                1. Crie a pasta "data_new" na raiz do projeto (mesmo nível do manage.py)
                2. Coloque os arquivos Excel necessários dentro desta pasta:
                   - base_acessorio_or.xlsx
                   - base_cabos_or.xlsx
                   - base_conectores_or.xlsx
                   - base_terminais_Or.xlsx
                Opcionalmente: histórico de falhas (historico_falhas_.xlsx/.csv) pode permanecer em "data".
            ''')
            return redirect('detalhes_projeto', projeto_id=projeto.id)

        # Verificar se bases existem em data_new (aceita .xlsx OU .csv)
        bases_necessarias = [
            ('base_acessorio_or.xlsx', 'base_acessorio_or.csv'),
            ('base_cabos_or.xlsx', 'base_cabos_or.csv'),
            ('base_conectores_or.xlsx', 'base_conectores_or.csv'),
            ('base_terminais_Or.xlsx', 'base_terminais_Or.csv')
        ]

        arquivos_faltando = []
        for xlsx, csv in bases_necessarias:
            caminho_xlsx = os.path.join(data_path_new, xlsx)
            caminho_csv = os.path.join(data_path_new, csv)
            if not (os.path.exists(caminho_xlsx) or os.path.exists(caminho_csv)):
                # Reporta base faltando, independente da extensão
                base_label = xlsx.split('.')[0]  # ex: base_cabos_or
                arquivos_faltando.append(f"{base_label} (.xlsx/.csv)")

        # Histórico de falhas pode estar em data_new (.xlsx/.csv) ou data (.csv)
        historico_ok = (
            os.path.exists(os.path.join(data_path_new, 'historico_falhas_.xlsx')) or
            os.path.exists(os.path.join(data_path_new, 'historico_falhas_.csv')) or
            os.path.exists(os.path.join(data_path_legacy, 'historico_falhas_.csv'))
        )

        if arquivos_faltando or not historico_ok:
            faltas_msg = []
            if arquivos_faltando:
                faltas_msg.append(f"Faltando em data_new: {', '.join(arquivos_faltando)}")
            if not historico_ok:
                faltas_msg.append("Histórico de falhas não encontrado em data_new (xlsx/csv) nem em data (csv)")
            messages.error(request, ' / '.join(faltas_msg))
            return redirect('detalhes_projeto', projeto_id=projeto.id)

        # Log dos requisitos para debug
        print(f"DEBUG - Processando projeto: {projeto.nome}")
        print(f"DEBUG - Requisitos: {requisitos}")

        # Inicializar IA Engine usando dados legados em CSV (pasta "data")
        # Observação: o motor atual lê CSV (acessorios_.csv, cabos_variados.csv, etc.).
        # Mantemos a verificação das bases em data_new (xlsx/csv) para diagnósticos,
        # e para cálculo de deltas de custo/peso com base_new.
        ia_engine = ChicoteIAEngine(data_path=data_path_legacy)
        
        # Processar com IA medindo tempo
        print("DEBUG - Chamando IA Engine...")
        t0 = time.perf_counter()
        resultado = ia_engine.processar_projeto_completo(requisitos)
        duration = time.perf_counter() - t0
        
        print(f"DEBUG - Resultado da IA: {resultado}")
        
        # Verificar se houve erro no processamento
        if 'erro' in resultado:
            messages.error(request, f"Erro no processamento da IA: {resultado['erro']}")
            return redirect('detalhes_projeto', projeto_id=projeto.id)
        
        # Verificar estrutura do resultado
        if 'resumo' not in resultado or 'bom_otimizada' not in resultado or 'analise_falhas' not in resultado:
            messages.error(request, "Estrutura de resultado inválida da IA")
            return redirect('detalhes_projeto', projeto_id=projeto.id)
        
        # Salvar resultado no banco
        resultado_obj = Resultado.objects.create(
            projeto=projeto,
            bom_otimizada=json.dumps(resultado['bom_otimizada'], default=str, ensure_ascii=False),
            custo_total=resultado['resumo']['custo_total'],
            peso_total=resultado['resumo']['peso_total'],
            probabilidade_falha=resultado['resumo']['probabilidade_falha'],
            nivel_risco=resultado['resumo']['nivel_risco'],
            recomendacoes=json.dumps(resultado['analise_falhas']['recomendacoes'], ensure_ascii=False),
            # Armazenar duração em milissegundos
            processing_time_seconds=int(round(duration * 1000))
        )
        
        print(f"DEBUG - Resultado salvo no banco com ID: {resultado_obj.id}")
        
        messages.success(request, f'Projeto "{projeto.nome}" processado com sucesso pela IA!')
        return redirect('resultado_projeto', resultado_id=resultado_obj.id)
        
    except FileNotFoundError as e:
        messages.error(request, f'Arquivo CSV não encontrado: {str(e)}. Verifique se todos os arquivos estão na pasta "data".')
        return redirect('detalhes_projeto', projeto_id=projeto.id)
    except Exception as e:
        print(f"DEBUG - Erro durante processamento: {str(e)}")
        import traceback
        traceback.print_exc()
        messages.error(request, f'Erro no processamento: {str(e)}')
        return redirect('detalhes_projeto', projeto_id=projeto.id)

def processar_projeto(request, projeto_id):
    """Reprocessar projeto existente com IA"""
    projeto = get_object_or_404(Projeto, id=projeto_id)
    
    # Preparar requisitos do projeto existente
    circuitos = projeto.circuito_set.all()
    corrente_maxima = max([c.corrente_maxima for c in circuitos]) if circuitos else 10.0
    
    requisitos = {
        'nome': projeto.nome,
        'comprimento_total': projeto.comprimento_total,
        'num_ramificacoes': projeto.num_ramificacoes,
        'tensao': projeto.tensao,
        'num_vias': projeto.num_vias,
        'temperatura_min': getattr(projeto, 'temperatura_min', -40),  # Default se não existir
        'temperatura_max': projeto.temperatura_max,
        'nivel_vibracao': projeto.nivel_vibracao,
        'ip_rating': projeto.ip_rating,
        # custo_alvo mantido como parâmetro interno para compatibilidade com IA
        'custo_alvo': 100.0,
        'peso_maximo': projeto.peso_maximo,
        'probabilidade_falha_desejada': getattr(projeto, 'probabilidade_falha_desejada', 30.0),
        'corrente_maxima': corrente_maxima,
        'num_conectores': 2,
        'num_circuitos': len(circuitos) if circuitos else 1,
    }
    
    try:
        # Caminho fixo para dados CSV
        data_path = os.path.join(settings.BASE_DIR, 'data')
        
        # Verificar se pasta e arquivos existem
        if not os.path.exists(data_path):
            messages.error(request, f'Pasta "data" não encontrada em: {data_path}')
            return redirect('detalhes_projeto', projeto_id=projeto.id)
        
        # Executar IA medindo tempo
        ia_engine = ChicoteIAEngine(data_path=data_path)
        t0 = time.perf_counter()
        resultado = ia_engine.processar_projeto_completo(requisitos)
        duration = time.perf_counter() - t0
        
        if 'erro' in resultado:
            messages.error(request, f"Erro no processamento: {resultado['erro']}")
            return redirect('detalhes_projeto', projeto_id=projeto.id)
        
        # Salvar resultado
        resultado_obj = Resultado.objects.create(
            projeto=projeto,
            bom_otimizada=json.dumps(resultado['bom_otimizada'], default=str, ensure_ascii=False),
            custo_total=resultado['resumo']['custo_total'],
            peso_total=resultado['resumo']['peso_total'],
            probabilidade_falha=resultado['resumo']['probabilidade_falha'],
            nivel_risco=resultado['resumo']['nivel_risco'],
            recomendacoes=json.dumps(resultado['analise_falhas']['recomendacoes'], ensure_ascii=False),
            # Armazenar duração em milissegundos
            processing_time_seconds=int(round(duration * 1000))
        )
        
        messages.success(request, 'Projeto reprocessado com sucesso!')
        return redirect('resultado_projeto', resultado_id=resultado_obj.id)
        
    except Exception as e:
        messages.error(request, f'Erro no reprocessamento: {str(e)}')
        return redirect('detalhes_projeto', projeto_id=projeto.id)

def resultado_projeto(request, resultado_id):
    """Exibir resultado do processamento"""
    resultado = get_object_or_404(Resultado, id=resultado_id)
    
    try:
        # Decodificar JSON
        bom_otimizada = json.loads(resultado.bom_otimizada)
        recomendacoes = json.loads(resultado.recomendacoes)
        
        # Extrair componentes do resultado
        cabo_info = bom_otimizada.get('cabo', {})
        conector_info = bom_otimizada.get('conector', {})
        terminal_info = bom_otimizada.get('terminal', {})
        
        # Calcular valores para o template
        probabilidade_falha_percentual = round(resultado.probabilidade_falha * 100, 2)
        
        # Determinar classe CSS baseada no nível de risco
        if resultado.probabilidade_falha < 0.3:
            risco_classe = 'success'
            risco_icone = 'check-circle'
        elif resultado.probabilidade_falha < 0.6:
            risco_classe = 'warning'
            risco_icone = 'exclamation-triangle'
        else:
            risco_classe = 'danger'
            risco_icone = 'exclamation-circle'
        
        context = {
            'resultado': resultado,
            'bom_otimizada': bom_otimizada,
            'recomendacoes': recomendacoes,
            'projeto': resultado.projeto,
            'cabo_info': cabo_info,
            'conector_info': conector_info,
            'terminal_info': terminal_info,
            'probabilidade_falha_percentual': probabilidade_falha_percentual,
            'risco_classe': risco_classe,
            'risco_icone': risco_icone,
        }
        
        return render(request, 'chicote_optimizer/resultado_projeto.html', context)
        
    except json.JSONDecodeError as e:
        messages.error(request, 'Erro ao decodificar dados do resultado')
        return redirect('detalhes_projeto', projeto_id=resultado.projeto.id)
    except Exception as e:
        messages.error(request, f'Erro ao exibir resultado: {str(e)}')
        return redirect('detalhes_projeto', projeto_id=resultado.projeto.id)

def detalhes_projeto(request, projeto_id):
    """Exibir detalhes do projeto"""
    projeto = get_object_or_404(Projeto, id=projeto_id)
    circuitos = projeto.circuito_set.all()
    resultados = projeto.resultado_set.order_by('-created_at')
    
    return render(request, 'chicote_optimizer/detalhes_projeto.html', {
        'projeto': projeto,
        'circuitos': circuitos,
        'resultados': resultados
    })

def listar_projetos(request):
    """Listar todos os projetos"""
    projetos = Projeto.objects.order_by('-created_at')
    # Média de risco (probabilidade de falha %) considerando todos os resultados
    resultados = Resultado.objects.all()
    if resultados.exists():
        soma = 0.0
        total = resultados.count()
        for r in resultados:
            soma += (r.probabilidade_falha or 0.0) * 100.0
        media_risco_percentual = round(soma / total, 2)
        # Média de tempo de processamento (milissegundos)
        soma_tempo = 0.0
        cnt_tempo = 0
        for r in resultados:
            if r.processing_time_seconds is not None:
                soma_tempo += r.processing_time_seconds
                cnt_tempo += 1
        media_tempo_ms = round(soma_tempo / cnt_tempo, 0) if cnt_tempo else 0.0
    else:
        media_risco_percentual = 0.0
        media_tempo_segundos = 0.0

    return render(
        request,
        'chicote_optimizer/listar_projetos.html',
        {
            'projetos': projetos,
            'media_risco_percentual': media_risco_percentual,
            'media_tempo_ms': media_tempo_ms,
        }
    )

 

def api_validar_dados(request):
    """API para validar se os dados estão disponíveis em data_new (.xlsx) e histórico em data_new/data."""
    try:
        import pandas as pd
        data_path_new = os.path.join(settings.BASE_DIR, 'data_new')
        data_path_legacy = os.path.join(settings.BASE_DIR, 'data')

        # Verificar se pasta existe
        if not os.path.exists(data_path_new):
            return JsonResponse({
                'status': 'erro',
                'erro': 'Pasta "data_new" não encontrada',
                'data_path': data_path_new,
                'instrucoes': f'Crie a pasta "data_new" no caminho: {data_path_new}',
                'pasta_existe': False
            })

        # Verificar arquivos necessários (aceita .xlsx OU .csv)
        bases_necessarias = [
            ('base_acessorio_or.xlsx', 'base_acessorio_or.csv'),
            ('base_cabos_or.xlsx', 'base_cabos_or.csv'),
            ('base_conectores_or.xlsx', 'base_conectores_or.csv'),
            ('base_terminais_Or.xlsx', 'base_terminais_Or.csv')
        ]

        arquivos_encontrados = []
        arquivos_faltando = []
        info_arquivos = {}

        for xlsx, csv in bases_necessarias:
            caminho_xlsx = os.path.join(data_path_new, xlsx)
            caminho_csv = os.path.join(data_path_new, csv)
            base_label = xlsx.split('.')[0]
            if os.path.exists(caminho_xlsx):
                arquivos_encontrados.append(xlsx)
                try:
                    df = pd.read_excel(caminho_xlsx)
                    linhas = len(df)
                    info_arquivos[base_label] = {'linhas': linhas, 'status': 'ok' if linhas > 0 else 'vazio', 'origem': 'xlsx'}
                except Exception as e:
                    info_arquivos[base_label] = {'linhas': 0, 'status': f'erro_leitura: {str(e)}', 'origem': 'xlsx'}
            elif os.path.exists(caminho_csv):
                arquivos_encontrados.append(csv)
                try:
                    df = pd.read_csv(caminho_csv, sep=';')
                    linhas = len(df)
                    info_arquivos[base_label] = {'linhas': linhas, 'status': 'ok' if linhas > 0 else 'vazio', 'origem': 'csv'}
                except Exception as e:
                    info_arquivos[base_label] = {'linhas': 0, 'status': f'erro_leitura: {str(e)}', 'origem': 'csv'}
            else:
                arquivos_faltando.append(f"{base_label} (.xlsx/.csv)")
                info_arquivos[base_label] = {'linhas': 0, 'status': 'nao_encontrado', 'origem': 'nao_encontrado'}

        # Histórico de falhas (.xlsx/.csv em data_new ou .csv em data)
        historico_status = 'nao_encontrado'
        historico_linhas = 0
        if os.path.exists(os.path.join(data_path_new, 'historico_falhas_.xlsx')):
            try:
                df = pd.read_excel(os.path.join(data_path_new, 'historico_falhas_.xlsx'))
                historico_linhas = len(df)
                historico_status = 'ok' if historico_linhas > 0 else 'vazio'
            except Exception as e:
                historico_status = f'erro_leitura: {str(e)}'
        elif os.path.exists(os.path.join(data_path_new, 'historico_falhas_.csv')):
            try:
                df = pd.read_csv(os.path.join(data_path_new, 'historico_falhas_.csv'), sep=';')
                historico_linhas = len(df)
                historico_status = 'ok' if historico_linhas > 0 else 'vazio'
            except Exception as e:
                historico_status = f'erro_leitura: {str(e)}'
        elif os.path.exists(os.path.join(data_path_legacy, 'historico_falhas_.csv')):
            try:
                df = pd.read_csv(os.path.join(data_path_legacy, 'historico_falhas_.csv'), sep=';')
                historico_linhas = len(df)
                historico_status = 'ok' if historico_linhas > 0 else 'vazio'
            except Exception as e:
                historico_status = f'erro_leitura: {str(e)}'

        info_arquivos['historico_falhas'] = {
            'linhas': historico_linhas,
            'status': historico_status,
            'origem': (
                'data_new/xlsx' if os.path.exists(os.path.join(data_path_new, 'historico_falhas_.xlsx')) else
                'data_new/csv' if os.path.exists(os.path.join(data_path_new, 'historico_falhas_.csv')) else
                'data/csv' if os.path.exists(os.path.join(data_path_legacy, 'historico_falhas_.csv')) else
                'nao_encontrado'
            )
        }

        status_ok = len(arquivos_faltando) == 0 and info_arquivos['historico_falhas']['status'] in ['ok']

        return JsonResponse({
            'status': 'ok' if status_ok else 'erro',
            'data_path': data_path_new,
            'pasta_existe': True,
            'arquivos_encontrados': arquivos_encontrados,
            'arquivos_faltando': arquivos_faltando,
            'total_necessarios': len(bases_necessarias),
            'total_encontrados': len(arquivos_encontrados),
            'info_arquivos': info_arquivos,
            'mensagem': 'Todos os arquivos estão OK!' if status_ok else f'Faltando: {", ".join(arquivos_faltando)}'
        })

    except Exception as e:
        return JsonResponse({
            'status': 'erro',
            'erro': f'Erro na validação: {str(e)}',
            'tipo_erro': 'exception'
        })
    



import json
from django.http import HttpResponse
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from textwrap import wrap

def gerar_pdf_resultados(request, projeto_id):
    import pandas as pd
    # Filtrar resultados apenas do projeto informado
    resultados = Resultado.objects.filter(projeto_id=projeto_id).order_by("-created_at")
    response = HttpResponse(content_type='application/pdf')
    # Nome do arquivo inclui o ID do projeto para clareza
    response['Content-Disposition'] = f'attachment; filename="relatorio_projeto_{projeto_id}.pdf"'
    
    # Usando SimpleDocTemplate para melhor controle de layout
    doc = SimpleDocTemplate(response, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    # Carregar bases atuais de data_new para comparação
    data_path_new = os.path.join(settings.BASE_DIR, 'data_new')
    cabos_df = conectores_df = terminais_df = None
    carregar_erro = None
    try:
        cabos_xlsx = os.path.join(data_path_new, 'base_cabos_or.xlsx')
        cabos_csv = os.path.join(data_path_new, 'base_cabos_or.csv')
        conectores_xlsx = os.path.join(data_path_new, 'base_conectores_or.xlsx')
        conectores_csv = os.path.join(data_path_new, 'base_conectores_or.csv')
        terminais_xlsx = os.path.join(data_path_new, 'base_terminais_Or.xlsx')
        terminais_csv = os.path.join(data_path_new, 'base_terminais_Or.csv')

        if os.path.exists(cabos_xlsx):
            cabos_df = pd.read_excel(cabos_xlsx)
        elif os.path.exists(cabos_csv):
            cabos_df = pd.read_csv(cabos_csv, sep=';')

        if os.path.exists(conectores_xlsx):
            conectores_df = pd.read_excel(conectores_xlsx)
        elif os.path.exists(conectores_csv):
            conectores_df = pd.read_csv(conectores_csv, sep=';')

        if os.path.exists(terminais_xlsx):
            terminais_df = pd.read_excel(terminais_xlsx)
        elif os.path.exists(terminais_csv):
            terminais_df = pd.read_csv(terminais_csv, sep=';')
    except Exception as e:
        carregar_erro = f"Erro ao carregar bases de data_new: {str(e)}"
    
    for r in resultados:
        # Cabeçalho do resultado
        titulo = f"<b>Resultado ID {r.id} - Projeto: {r.projeto.nome}</b>"
        story.append(Paragraph(titulo, styles['Title']))
        story.append(Spacer(1, 12))
        
        # Informações básicas em tabela
        dados_basicos = [
            ['Data/Hora:', r.created_at.strftime('%d/%m/%Y %H:%M')],
            ['Custo Total:', f'R$ {r.custo_total:.2f}'],
            ['Peso Total:', f'{r.peso_total:.1f} g'],
            ['Nível de Risco:', r.nivel_risco],
            ['Probabilidade de Falha:', f'{r.probabilidade_falha:.3f}']
        ]
        
        tabela_basicos = Table(dados_basicos, colWidths=[2*inch, 3*inch])
        tabela_basicos.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(tabela_basicos)
        story.append(Spacer(1, 20))

        # Comparação Atual vs Otimizado (data_new)
        def _buscar_cabo_atual(bom_cabo, comprimento):
            if cabos_df is None or not isinstance(bom_cabo, dict):
                return None
            linha = None
            try:
                if 'part_number' in bom_cabo and 'part_number' in cabos_df.columns:
                    m = cabos_df[cabos_df['part_number'] == bom_cabo['part_number']]
                    if not m.empty:
                        linha = m.iloc[0]
                if linha is None and 'bitola_mm2' in bom_cabo and 'bitola_mm2' in cabos_df.columns:
                    m = cabos_df[cabos_df['bitola_mm2'] == bom_cabo['bitola_mm2']]
                    if not m.empty:
                        linha = m.iloc[0]
            except Exception:
                linha = None
            if linha is None:
                return None
            try:
                custo_m = float(linha.get('custo_por_metro_R_', linha.get('custo_metro', 0)))
                peso_m_kg = float(linha.get('peso_por_metro_kg', linha.get('peso_metro_kg', 0)))
                return {
                    'custo_total': custo_m * float(comprimento),
                    'peso_total_g': peso_m_kg * float(comprimento) * 1000.0
                }
            except Exception:
                return None

        def _buscar_conector_atual(bom_con, quantidade=1):
            if conectores_df is None or not isinstance(bom_con, dict):
                return None
            linha = None
            try:
                if 'part_number' in bom_con and 'part_number' in conectores_df.columns:
                    m = conectores_df[conectores_df['part_number'] == bom_con['part_number']]
                    if not m.empty:
                        linha = m.iloc[0]
                if linha is None and 'num_vias' in bom_con and 'num_vias' in conectores_df.columns:
                    m = conectores_df[conectores_df['num_vias'] == bom_con['num_vias']]
                    if not m.empty:
                        linha = m.iloc[0]
            except Exception:
                linha = None
            if linha is None:
                return None
            try:
                custo_u = float(linha.get('custo_unitario_R_', linha.get('custo_unit', 0)))
                peso_u_kg = float(linha.get('peso_unitario_kg', linha.get('peso_unit_kg', 0)))
                return {
                    'custo_total': custo_u * int(quantidade),
                    'peso_total_g': peso_u_kg * int(quantidade) * 1000.0
                }
            except Exception:
                return None

        def _buscar_terminal_atual(bom_term, num_vias):
            if terminais_df is None or not isinstance(bom_term, dict):
                return None
            linha = None
            try:
                if 'part_number' in bom_term and 'part_number' in terminais_df.columns:
                    m = terminais_df[terminais_df['part_number'] == bom_term['part_number']]
                    if not m.empty:
                        linha = m.iloc[0]
                if linha is None and 'bitola_mm2' in bom_term and 'bitola_min_mm2' in terminais_df.columns and 'bitola_max_mm2' in terminais_df.columns:
                    bit = bom_term['bitola_mm2']
                    m = terminais_df[(terminais_df['bitola_min_mm2'] <= bit) & (terminais_df['bitola_max_mm2'] >= bit)]
                    if not m.empty:
                        linha = m.loc[m['custo_unitario_R_'].idxmin()] if 'custo_unitario_R_' in m.columns else m.iloc[0]
            except Exception:
                linha = None
            if linha is None:
                return None
            try:
                custo_u = float(linha.get('custo_unitario_R_', linha.get('custo_unit', 0)))
                peso_u_kg = float(linha.get('peso_unitario_kg', linha.get('peso_unit_kg', 0)))
                qtd = int(num_vias) * 2
                return {
                    'custo_total': custo_u * qtd,
                    'peso_total_g': peso_u_kg * qtd * 1000.0
                }
            except Exception:
                return None

        # Construir tabela de comparação
        bom_dict = {}
        try:
            bom_dict = json.loads(r.bom_otimizada)
        except Exception:
            bom_dict = {}

        comparacao_disponivel = (cabos_df is not None) or (conectores_df is not None) or (terminais_df is not None)
        if comparacao_disponivel:
            custo_atual_total = 0.0
            peso_atual_total = 0.0

            if 'cabo' in bom_dict and hasattr(r.projeto, 'comprimento_total'):
                info = _buscar_cabo_atual(bom_dict['cabo'], r.projeto.comprimento_total)
                if info:
                    custo_atual_total += info['custo_total']
                    peso_atual_total += info['peso_total_g']

            # Usar quantidade presente na BOM, com fallback 1
            if 'conector' in bom_dict:
                qtd_con = int(bom_dict.get('num_conectores', 1))
                info = _buscar_conector_atual(bom_dict['conector'], quantidade=qtd_con)
                if info:
                    custo_atual_total += info['custo_total']
                    peso_atual_total += info['peso_total_g']

            # Terminais: 2 por via
            if 'terminal' in bom_dict and hasattr(r.projeto, 'num_vias'):
                info = _buscar_terminal_atual(bom_dict['terminal'], r.projeto.num_vias)
                if info:
                    custo_atual_total += info['custo_total']
                    peso_atual_total += info['peso_total_g']

            dados_comp = []
            dados_comp.append(['Custo Otimizado', f"R$ {float(r.custo_total):.2f}"])
            dados_comp.append(['Custo Atual (data_new)', f"R$ {custo_atual_total:.2f}"])
            delta_c = custo_atual_total - float(r.custo_total)
            perc_c = (delta_c / float(r.custo_total) * 100.0) if float(r.custo_total) > 0 else 0.0
            dados_comp.append(['Variação de Custo', f"R$ {delta_c:.2f} ({perc_c:.1f}%)"])

            dados_comp.append(['Peso Otimizado', f"{float(r.peso_total):.1f} g"])
            dados_comp.append(['Peso Atual (data_new)', f"{peso_atual_total:.1f} g"])
            delta_p = peso_atual_total - float(r.peso_total)
            perc_p = (delta_p / float(r.peso_total) * 100.0) if float(r.peso_total) > 0 else 0.0
            dados_comp.append(['Variação de Peso', f"{delta_p:.1f} g ({perc_p:.1f}%)"])

            tabela_comp = Table(dados_comp, colWidths=[2.5*inch, 2.5*inch])
            tabela_comp.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))

            story.append(Paragraph('<b>Comparação Atual vs Otimizado (data_new)</b>', styles['Heading2']))
            story.append(Spacer(1, 6))
            story.append(tabela_comp)
            story.append(Spacer(1, 15))
        else:
            if carregar_erro:
                story.append(Paragraph(f"<i>{carregar_erro}</i>", styles['Normal']))
                story.append(Spacer(1, 10))
        
        # Recomendações formatadas
        try:
            recomendacoes = json.loads(r.recomendacoes)
            if isinstance(recomendacoes, str):
                recomendacoes = [recomendacoes]
        except (json.JSONDecodeError, TypeError):
            recomendacoes = []
            
        if recomendacoes:
            story.append(Paragraph("<b>Recomendações:</b>", styles['Heading2']))
            story.append(Spacer(1, 6))
            
            # Se é uma lista simples
            if isinstance(recomendacoes, list) and all(isinstance(x, str) for x in recomendacoes):
                for i, rec in enumerate(recomendacoes, 1):
                    texto_rec = quebrar_texto_longo(rec, 80)
                    story.append(Paragraph(f"<b>{i}.</b> {texto_rec}", styles['Normal']))
                    story.append(Spacer(1, 6))
            else:
                # Se é um objeto mais complexo
                rec_formatada = formatar_json_bonito(recomendacoes)
                story.append(Paragraph(f"<font name='Courier' size='9'>{rec_formatada}</font>", styles['Normal']))
            
            story.append(Spacer(1, 15))
        
        # BOM Otimizada formatada
        try:
            bom = json.loads(r.bom_otimizada)
        except (json.JSONDecodeError, TypeError):
            bom = {}
            
        if bom:
            story.append(Paragraph("<b>BOM Otimizada:</b>", styles['Heading2']))
            story.append(Spacer(1, 6))
            
            # Se é um dicionário simples, criar tabela
            if isinstance(bom, dict) and all(isinstance(v, (str, int, float)) for v in bom.values()):
                dados_bom = [[k, str(v)] for k, v in bom.items()]
                
                tabela_bom = Table(dados_bom, colWidths=[2.5*inch, 2.5*inch])
                tabela_bom.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.beige, colors.white]),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                story.append(tabela_bom)
            else:
                # Se é mais complexo, formatar como JSON bonito
                bom_formatada = formatar_json_bonito(bom)
                story.append(Paragraph(f"<font name='Courier' size='8'>{bom_formatada}</font>", styles['Normal']))
        
        # Quebra de página entre resultados
        story.append(Spacer(1, 30))
        story.append(Paragraph("<br/><br/>", styles['Normal']))  # Força nova página
    
    # Gerar o PDF
    doc.build(story)
    return response

def quebrar_texto_longo(texto, largura_max=80):
    """Quebra texto longo em linhas menores"""
    if len(texto) <= largura_max:
        return texto
    
    linhas = wrap(texto, largura_max)
    return '<br/>'.join(linhas)

def formatar_json_bonito(dados):
    """Formata JSON de forma mais legível"""
    try:
        # Converte para string JSON formatada
        json_str = json.dumps(dados, indent=2, ensure_ascii=False)
        
        # Substitui caracteres especiais para HTML
        json_str = json_str.replace('<', '&lt;').replace('>', '&gt;')
        json_str = json_str.replace('\n', '<br/>')
        json_str = json_str.replace('  ', '&nbsp;&nbsp;')  # Preserva indentação
        
        return json_str
    except:
        return str(dados)

# Versão alternativa mais simples usando canvas (se preferir manter o canvas original)
def gerar_pdf_resultados_canvas(request):
    resultados = Resultado.objects.all().order_by("-created_at")
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="relatorio_resultados.pdf"'
    
    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4
    
    for r in resultados:
        y = height - 50
        
        # Cabeçalho
        p.setFont("Helvetica-Bold", 14)
        p.drawString(50, y, f"Resultado ID {r.id} - Projeto: {r.projeto.nome}")
        y -= 30
        
        # Informações básicas
        p.setFont("Helvetica", 11)
        infos = [
            f"Data/Hora: {r.created_at.strftime('%d/%m/%Y %H:%M')}",
            f"Custo Total: R$ {r.custo_total:.2f}",
            f"Peso Total: {r.peso_total:.1f} g",
            f"Nível de Risco: {r.nivel_risco}",
            f"Probabilidade de Falha: {r.probabilidade_falha:.3f}"
        ]
        
        for info in infos:
            p.drawString(50, y, info)
            y -= 20
        
        y -= 10
        
        # Recomendações formatadas
        try:
            recomendacoes = json.loads(r.recomendacoes)
            if isinstance(recomendacoes, str):
                recomendacoes = [recomendacoes]
        except:
            recomendacoes = []
            
        if recomendacoes:
            p.setFont("Helvetica-Bold", 12)
            p.drawString(50, y, "Recomendações:")
            y -= 20
            
            p.setFont("Helvetica", 10)
            for i, rec in enumerate(recomendacoes, 1):
                # Quebra texto longo em múltiplas linhas
                linhas = quebrar_texto_para_pdf(rec, 75)
                for j, linha in enumerate(linhas):
                    if j == 0:
                        p.drawString(70, y, f"{i}. {linha}")
                    else:
                        p.drawString(85, y, linha)
                    y -= 15
                    
                    if y < 100:  # Verificar se precisa de nova página
                        p.showPage()
                        y = height - 50
                        p.setFont("Helvetica", 10)
                y -= 5
        
        # BOM Otimizada formatada
        try:
            bom = json.loads(r.bom_otimizada)
        except:
            bom = {}
            
        if bom:
            if y < 150:  # Garantir espaço suficiente
                p.showPage()
                y = height - 50
            
            p.setFont("Helvetica-Bold", 12)
            p.drawString(50, y, "BOM Otimizada:")
            y -= 20
            
            p.setFont("Helvetica", 10)
            for k, v in bom.items():
                # Formatar chave-valor de forma mais legível
                texto = f"{k}: {formatar_valor(v)}"
                linhas = quebrar_texto_para_pdf(texto, 70)
                
                for linha in linhas:
                    p.drawString(70, y, linha)
                    y -= 15
                    
                    if y < 100:
                        p.showPage()
                        y = height - 50
                        p.setFont("Helvetica", 10)
        
        # Nova página para cada resultado
        p.showPage()
    
    p.save()
    return response

def quebrar_texto_para_pdf(texto, largura_max):
    """Quebra texto para caber no PDF"""
    if len(texto) <= largura_max:
        return [texto]
    
    return wrap(texto, largura_max)

def formatar_valor(valor):
    """Formata valores para exibição mais bonita"""
    if isinstance(valor, float):
        return f"{valor:.2f}"
    elif isinstance(valor, dict):
        return f"{{...}} ({len(valor)} itens)"
    elif isinstance(valor, list):
        return f"[...] ({len(valor)} itens)"
    else:
        return str(valor)