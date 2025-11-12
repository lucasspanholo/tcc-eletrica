import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
import pickle
import os
from typing import Dict, List, Tuple, Any
import unicodedata

class ChicoteIAEngine:
    def __init__(self, data_path='data/'):
        self.otimizacao_model = None
        self.falha_model = None
        self.scaler = StandardScaler()
        self.label_encoders = {}
        self.data_path = data_path
        # Caminho para base atual (data_new) relativo à raiz do projeto
        try:
            self.data_path_new = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data_new')
        except Exception:
            self.data_path_new = 'data_new'
        self._carregar_planilhas()
        self._carregar_planilhas_new()
        self._treinar_modelos()
    
    def _carregar_planilhas(self):
        """Carrega as planilhas CSV com os dados reais e normaliza tipos."""
        try:
            def _read_csv(path):
                try:
                    return pd.read_csv(path, sep=';', encoding='latin-1')
                except Exception:
                    return pd.read_csv(path, sep=';')

            # Base de Acessórios
            self.acessorios_df = _read_csv(os.path.join(self.data_path, 'acessorios_.csv'))
            # Base de Cabos
            self.cabos_df = _read_csv(os.path.join(self.data_path, 'cabos_variados.csv'))
            # Base de Conectores
            self.conectores_df = _read_csv(os.path.join(self.data_path, 'conectores_.csv'))
            # Base de Terminais
            self.terminais_df = _read_csv(os.path.join(self.data_path, 'terminais_.csv'))
            # Histórico de Falhas
            self.historico_falhas_df = _read_csv(os.path.join(self.data_path, 'historico_falhas_.csv'))

            # Normalizar nomes de colunas (remover espaços)
            for df in [self.acessorios_df, self.cabos_df, self.conectores_df, self.terminais_df, self.historico_falhas_df]:
                df.columns = [str(c).strip() for c in df.columns]

            # Converter colunas numéricas para float
            def _to_num(df, cols):
                for c in cols:
                    if c in df.columns:
                        df[c] = pd.to_numeric(df[c].astype(str).str.replace(',', '.').str.strip(), errors='coerce')

            _to_num(self.cabos_df, ['corrente_max_A_ISO6722', 'temp_max_C', 'bitola_mm2', 'peso_por_metro_kg', 'custo_por_metro_R_', 'peso_por_metro_g'])
            _to_num(self.conectores_df, ['num_vias', 'corrente_por_pino_max_A', 'custo_unitario_R_', 'peso_unitario_kg', 'peso_unitario_g'])
            _to_num(self.terminais_df, ['bitola_min_mm2', 'bitola_max_mm2', 'corrente_max_A', 'custo_unitario_R_', 'peso_unitario_kg', 'peso_unitario_g'])
            
            print(f"Planilhas carregadas com sucesso:")
            print(f"- Acessórios: {len(self.acessorios_df)} registros")
            print(f"- Cabos: {len(self.cabos_df)} registros")
            print(f"- Conectores: {len(self.conectores_df)} registros")
            print(f"- Terminais: {len(self.terminais_df)} registros")
            print(f"- Histórico de falhas: {len(self.historico_falhas_df)} registros")
            
        except FileNotFoundError as e:
            print(f"Erro ao carregar planilhas: {e}")
            raise Exception(f"Planilha não encontrada: {e}")
        except Exception as e:
            print(f"Erro inesperado ao carregar planilhas: {e}")
            raise

    def _carregar_planilhas_new(self):
        """Carrega bases atualizadas em data_new (CSV), se existirem, e normaliza tipos."""
        try:
            # Inicializar como DataFrames vazios por padrão
            self.cabos_new_df = pd.DataFrame()
            self.conectores_new_df = pd.DataFrame()
            self.terminais_new_df = pd.DataFrame()
            self.acessorios_new_df = pd.DataFrame()

            def _read_csv_flex(path):
                try:
                    return pd.read_csv(path, sep=';', encoding='latin-1')
                except Exception:
                    return pd.read_csv(path)

            cabos_csv = os.path.join(self.data_path_new, 'base_cabos_or.csv')
            conectores_csv = os.path.join(self.data_path_new, 'base_conectores_or.csv')
            term_csv = os.path.join(self.data_path_new, 'base_terminais_Or.csv')
            acess_csv = os.path.join(self.data_path_new, 'base_acessorio_or.csv')

            if os.path.exists(cabos_csv):
                self.cabos_new_df = _read_csv_flex(cabos_csv)
            if os.path.exists(conectores_csv):
                self.conectores_new_df = _read_csv_flex(conectores_csv)
            if os.path.exists(term_csv):
                self.terminais_new_df = _read_csv_flex(term_csv)
            if os.path.exists(acess_csv):
                self.acessorios_new_df = _read_csv_flex(acess_csv)

            # Normalizar nomes de colunas
            for df in [self.cabos_new_df, self.conectores_new_df, self.terminais_new_df, self.acessorios_new_df]:
                if not df.empty:
                    df.columns = [str(c).strip() for c in df.columns]

            # Converter colunas numéricas
            def _to_num(df, cols):
                for c in cols:
                    if c in df.columns:
                        df[c] = pd.to_numeric(df[c].astype(str).str.replace(',', '.').str.strip(), errors='coerce')

            _to_num(self.cabos_new_df, ['corrente_max_A_ISO6722', 'temp_max_C', 'bitola_mm2', 'peso_por_metro_kg', 'custo_por_metro_R_', 'peso_por_metro_g'])
            _to_num(self.conectores_new_df, ['num_vias', 'corrente_por_pino_max_A', 'custo_unitario_R_', 'peso_unitario_kg', 'peso_unitario_g'])
            _to_num(self.terminais_new_df, ['bitola_min_mm2', 'bitola_max_mm2', 'corrente_max_A', 'custo_unitario_R_', 'peso_unitario_kg', 'peso_unitario_g'])

            print("Bases data_new carregadas:")
            print(f"- Cabos (new): {len(self.cabos_new_df)}")
            print(f"- Conectores (new): {len(self.conectores_new_df)}")
            print(f"- Terminais (new): {len(self.terminais_new_df)}")
            print(f"- Acessórios (new): {len(self.acessorios_new_df)}")
        except Exception as e:
            print(f"AVISO: Não foi possível carregar data_new: {e}")

    def _col_or(self, df_row_or_df: Any, prefer: List[str], default: float = 0.0, allow_keyword_fallback: bool = True) -> float:
        """Obtém valor numérico por nomes preferidos, normalizando acentos/casos.
        Quando allow_keyword_fallback=False, não tenta achar por palavras‑chave genéricas (preco/custo/peso),
        evitando capturar colunas de unidade diferente (ex.: g em vez de kg).
        """
        try:
            def norm(s: str) -> str:
                try:
                    s = str(s)
                    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
                    return s.strip().lower().replace(' ', '').replace('-', '_')
                except Exception:
                    return str(s).strip().lower()

            # Construir mapa de colunas normalizadas -> originais
            col_map = {}
            if isinstance(df_row_or_df, pd.Series):
                for k in df_row_or_df.index:
                    col_map[norm(k)] = k
            elif isinstance(df_row_or_df, pd.DataFrame) and not df_row_or_df.empty:
                for k in df_row_or_df.columns:
                    col_map[norm(k)] = k

            # Normalizar preferências e incluir variantes comuns
            prefer_norm = [norm(p) for p in prefer]
            extra = []
            for p in prefer_norm:
                if 'preco' in p or 'custo' in p:
                    extra.extend(['preco', 'custounitario', 'preco_unitario', 'custo', 'custopormetro', 'preco_pormetro'])
                if 'peso' in p:
                    extra.extend(['peso', 'pesopormetro', 'peso_unitario', 'peso_kg', 'pesometro'])
            prefer_norm.extend(extra)

            # Tentar correspondência direta
            for pn in prefer_norm:
                if pn in col_map:
                    key = col_map[pn]
                    if isinstance(df_row_or_df, pd.Series):
                        val = df_row_or_df.get(key, default)
                    else:
                        val = df_row_or_df[key].iloc[0]
                    try:
                        return float(str(val).replace(',', '.').strip())
                    except Exception:
                        continue

            # Fallback: procurar por palavras‑chave (opcional)
            if allow_keyword_fallback:
                for kw in ['preco', 'custo', 'peso']:
                    for nk, orig in col_map.items():
                        if kw in nk:
                            val = df_row_or_df.get(orig, default) if isinstance(df_row_or_df, pd.Series) else df_row_or_df[orig].iloc[0]
                            try:
                                return float(str(val).replace(',', '.').strip())
                            except Exception:
                                continue

            return default
        except Exception:
            return default

    def _buscar_cabo_base_new(self, bitola: float, flex: str = ''):
        try:
            df = self.cabos_new_df
            if df.empty:
                return None
            match = None
            if 'bitola_mm2' in df.columns:
                cand = df[df['bitola_mm2'] == bitola]
                if 'flexibilidade' in df.columns and flex:
                    cand = cand[cand['flexibilidade'].astype(str).str.strip() == str(flex).strip()]
                if not cand.empty:
                    match = cand.iloc[0]
            return match
        except Exception:
            return None

    def _buscar_conector_base_new(self, conector_dict: Dict):
        try:
            df = self.conectores_new_df
            if df.empty:
                return None
            match = None
            if 'part_number' in conector_dict and 'part_number' in df.columns:
                cand = df[df['part_number'] == conector_dict['part_number']]
                if not cand.empty:
                    match = cand.iloc[0]
            if match is None:
                # fallback por vias + ip
                vias = conector_dict.get('num_vias')
                ip = conector_dict.get('ip_rating')
                if ('num_vias' in df.columns) and ('ip_rating' in df.columns) and vias is not None and ip is not None:
                    cand = df[(df['num_vias'] == vias) & (df['ip_rating'] == ip)]
                    if not cand.empty:
                        match = cand.iloc[0]
            return match
        except Exception:
            return None

    def _buscar_terminal_base_new(self, terminal_dict: Dict, bitola_mm2: float):
        try:
            df = self.terminais_new_df
            if df.empty:
                return None
            match = None
            if 'part_number' in terminal_dict and 'part_number' in df.columns:
                cand = df[df['part_number'] == terminal_dict['part_number']]
                if not cand.empty:
                    match = cand.iloc[0]
            if match is None and {'bitola_min_mm2','bitola_max_mm2'}.issubset(set(df.columns)):
                cand = df[(df['bitola_min_mm2'] <= bitola_mm2) & (df['bitola_max_mm2'] >= bitola_mm2)]
                if not cand.empty:
                    match = cand.iloc[0]
            return match
        except Exception:
            return None

    # -----------------------------
    # Helpers de parsing e cálculo
    # -----------------------------
    def _parse_float(self, val: Any, default: float = 0.0) -> float:
        try:
            if val is None:
                return float(default)
            if isinstance(val, str):
                val = val.strip().replace(',', '.')
            return float(val)
        except Exception:
            return float(default)

    def _calc_custo_peso_cabo(self, cabo_row: Dict[str, Any], comprimento_total: float, cabos_especificados: List[Dict[str, Any]] | None = None) -> Tuple[float, float]:
        """Calcula custo e peso do(s) cabo(s) em R$ e kg."""
        custo = 0.0
        peso_kg = 0.0
        preco_m = self._parse_float(cabo_row.get('custo_por_metro_R_'), 0.0)
        # Detecta peso por metro em kg/g (prioriza kg; se só g existir, converte)
        peso_m_kg_val = self._parse_float(cabo_row.get('peso_por_metro_kg'), 0.0)
        peso_m_g_val = self._parse_float(cabo_row.get('peso_por_metro_g'), 0.0)
        peso_m = peso_m_kg_val if peso_m_kg_val > 0 else (peso_m_g_val / 1000.0 if peso_m_g_val > 0 else 0.0)
        if cabos_especificados:
            for seg in cabos_especificados:
                comp = self._parse_float(seg.get('comprimento'), 0.0)
                if comp <= 0:
                    continue
                custo += preco_m * comp
                peso_kg += peso_m * comp
        else:
            custo = preco_m * float(comprimento_total)
            peso_kg = peso_m * float(comprimento_total)
        return custo, peso_kg

    def _calc_custo_peso_conector(self, conector_row: Dict[str, Any], num_conectores: int) -> Tuple[float, float]:
        preco_u = self._parse_float(conector_row.get('custo_unitario_R_'), 0.0)
        # Detecta peso unitário em kg/g
        peso_u_kg_val = self._parse_float(conector_row.get('peso_unitario_kg'), 0.0)
        peso_u_g_val = self._parse_float(conector_row.get('peso_unitario_g'), 0.0)
        peso_u = peso_u_kg_val if peso_u_kg_val > 0 else (peso_u_g_val / 1000.0 if peso_u_g_val > 0 else 0.0)
        return preco_u * int(num_conectores), peso_u * int(num_conectores)

    def _calc_custo_peso_terminal(self, terminal_row: Dict[str, Any], num_terminais: int) -> Tuple[float, float]:
        preco_u = self._parse_float(terminal_row.get('custo_unitario_R_'), 0.0)
        # Detecta peso unitário em kg/g
        peso_u_kg_val = self._parse_float(terminal_row.get('peso_unitario_kg'), 0.0)
        peso_u_g_val = self._parse_float(terminal_row.get('peso_unitario_g'), 0.0)
        peso_u = peso_u_kg_val if peso_u_kg_val > 0 else (peso_u_g_val / 1000.0 if peso_u_g_val > 0 else 0.0)
        return preco_u * int(num_terminais), peso_u * int(num_terminais)

    def _calc_custo_peso_acessorios(self, acessorios_especificados: List[Dict[str, Any]]) -> Tuple[float, float]:
        """Soma custo/peso dos acessórios por part_number (1 unid por item)."""
        if not acessorios_especificados or self.acessorios_df.empty:
            return 0.0, 0.0
        custo = 0.0
        peso_kg = 0.0
        for acc in acessorios_especificados:
            pn = str(acc.get('part_number', '')).strip()
            if pn and 'part_number' in self.acessorios_df.columns:
                m = self.acessorios_df[self.acessorios_df['part_number'] == pn]
                if not m.empty:
                    linha = m.iloc[0]
                    custo += self._parse_float(linha.get('custo_unitario_R_'), 0.0)
                    # Detecta peso unitário em kg/g
                    peso_u_kg_val = self._parse_float(linha.get('peso_unitario_kg'), 0.0)
                    peso_u_g_val = self._parse_float(linha.get('peso_unitario_g'), 0.0)
                    peso_kg += (peso_u_kg_val if peso_u_kg_val > 0 else (peso_u_g_val / 1000.0 if peso_u_g_val > 0 else 0.0))
        return custo, peso_kg

    def _calc_custo_peso_revestimento_legacy(self, requisitos: Dict) -> Tuple[float, float]:
        """Obtém custo/peso do Revestimento a partir do CSV legado (acessorios_.csv).
        Critérios: primeiro por part_number em acessorios_especificados cujo tipo_acessorio == 'Revestimento';
        caso contrário, por tipo_acessorio + material se disponíveis nos requisitos.
        Retorna (custo, peso_kg)."""
        try:
            if self.acessorios_df.empty:
                return 0.0, 0.0
            # 1) Tentar via part_number em acessorios_especificados
            for acc in requisitos.get('acessorios_especificados', []) or []:
                pn = str(acc.get('part_number', '')).strip()
                if not pn:
                    continue
                dfm = self.acessorios_df[self.acessorios_df.get('part_number', '') == pn]
                if not dfm.empty:
                    row = dfm.iloc[0]
                    tipo = str(row.get('tipo_acessorio', '')).strip()
                    if tipo.lower() == 'revestimento':
                        custo = self._parse_float(row.get('custo_unitario_R_'), 0.0)
                        pkg = self._parse_float(row.get('peso_unitario_kg'), 0.0)
                        pg = self._parse_float(row.get('peso_unitario_g'), 0.0)
                        peso_kg = pkg if pkg > 0 else (pg / 1000.0 if pg > 0 else 0.0)
                        return custo, peso_kg
            # 2) Tentar por tipo + material
            tipo_req = str(requisitos.get('tipo_acessorio', '') or '').strip().lower()
            material_req = str(requisitos.get('material', '') or '').strip()
            if tipo_req == 'revestimento' and material_req:
                dfm = self.acessorios_df[(self.acessorios_df.get('tipo_acessorio', '').astype(str).str.lower() == 'revestimento') &
                                         (self.acessorios_df.get('material', '').astype(str).str.strip() == material_req)]
                if not dfm.empty:
                    row = dfm.iloc[0]
                    custo = self._parse_float(row.get('custo_unitario_R_'), 0.0)
                    pkg = self._parse_float(row.get('peso_unitario_kg'), 0.0)
                    pg = self._parse_float(row.get('peso_unitario_g'), 0.0)
                    peso_kg = pkg if pkg > 0 else (pg / 1000.0 if pg > 0 else 0.0)
                    return custo, peso_kg
            return 0.0, 0.0
        except Exception:
            return 0.0, 0.0

    def _buscar_revestimento_base_new(self, requisitos: Dict):
        """Busca registro do Revestimento em data_new (base_acessorio_or.csv) por PN ou (tipo+material)."""
        try:
            df = self.acessorios_new_df
            if df.empty:
                return None
            # PN especificado
            for acc in requisitos.get('acessorios_especificados', []) or []:
                pn = str(acc.get('part_number', '')).strip()
                if pn and 'part_number' in df.columns:
                    cand = df[df['part_number'] == pn]
                    if not cand.empty:
                        row = cand.iloc[0]
                        tipo = str(row.get('tipo_acessorio', '')).strip().lower()
                        if tipo == 'revestimento':
                            return row
            # tipo + material
            tipo_req = str(requisitos.get('tipo_acessorio', '') or '').strip().lower()
            material_req = str(requisitos.get('material', '') or '').strip()
            if tipo_req == 'revestimento' and material_req and {'tipo_acessorio','material'}.issubset(set(df.columns)):
                cand = df[(df['tipo_acessorio'].astype(str).str.lower() == 'revestimento') &
                          (df['material'].astype(str).str.strip() == material_req)]
                if not cand.empty:
                    return cand.iloc[0]
            return None
        except Exception:
            return None

    def _compute_score(self, bitola_media: float, corrente_req: float, custo_total: float, peso_total_kg: float) -> float:
        """Computa score usando modelo treinado quando possível; aplica clamp [0,100]."""
        try:
            features = np.array([[float(bitola_media), float(corrente_req), float(custo_total), float(peso_total_kg)]])
            features_scaled = self.scaler.transform(features)
            score = float(self.otimizacao_model.predict(features_scaled)[0])
        except Exception:
            # Fallback baseado em eficiência
            score = 50.0 + (100.0 / max(float(custo_total), 1.0)) + (1000.0 / max(float(peso_total_kg), 1.0))
        return max(0.0, min(100.0, float(score)))

    def _recalcular_com_base_new(self, melhor: Dict, requisitos: Dict) -> Dict:
        """Recalcula custo/peso com a base data_new e retorna deltas vs cálculo atual"""
        try:
            if not isinstance(melhor, dict):
                return {}
            # Quantidades usadas
            num_conectores = int(melhor.get('num_conectores', requisitos.get('num_conectores', 1)))
            # Revestimento (acessório)
            custo_rev_new = 0.0
            peso_rev_kg_new = 0.0
            reg_rev = self._buscar_revestimento_base_new(requisitos)
            if reg_rev is not None:
                preco_u = self._col_or(reg_rev, ['custo_unitario_R_', 'custo_unitario_R$', 'preco_unitario_R_', 'preco', 'preco_unitario'], 0.0, allow_keyword_fallback=True)
                peso_u_kg = self._col_or(reg_rev, ['peso_unitario_kg', 'peso_unitario_KG'], 0.0, allow_keyword_fallback=False)
                peso_u_g = self._col_or(reg_rev, ['peso_unitario_g', 'peso_g'], 0.0, allow_keyword_fallback=False)
                peso_u = peso_u_kg if peso_u_kg > 0 else (peso_u_g / 1000.0 if peso_u_g > 0 else 0.0)
                # Fallback de peso para base legado se não existir na base_new
                if peso_u <= 0:
                    _, peso_legacy = self._calc_custo_peso_revestimento_legacy(requisitos)
                    peso_u = peso_legacy
                custo_rev_new = preco_u
                peso_rev_kg_new = peso_u
            else:
                # Fallback: usa valores do acessório Revestimento na base legado
                custo_rev_new, peso_rev_kg_new = self._calc_custo_peso_revestimento_legacy(requisitos)

            # Conector
            custo_con_new = 0.0
            peso_con_kg_new = 0.0
            reg_con = self._buscar_conector_base_new(melhor.get('conector', {}))
            if reg_con is not None:
                preco_u = self._col_or(reg_con, ['custo_unitario_R_', 'custo_unitario_R$', 'preco_unitario_R_', 'preco', 'preco_unitario'], 0.0, allow_keyword_fallback=True)
                # Detectar kg vs g para peso unitário de conector (estrito, sem fallback genérico)
                peso_u_kg = self._col_or(reg_con, ['peso_unitario_kg', 'peso_unitario_KG'], 0.0, allow_keyword_fallback=False)
                peso_u_g = self._col_or(reg_con, ['peso_unitario_g', 'peso_g'], 0.0, allow_keyword_fallback=False)
                peso_u = peso_u_kg if peso_u_kg > 0 else (peso_u_g / 1000.0 if peso_u_g > 0 else 0.0)
                if peso_u <= 0:
                    peso_u = self._parse_float(melhor.get('conector', {}).get('peso_unitario_kg'), 0.0)
            else:
                # Fallback: usa valores do conector da base legacy
                preco_u = self._parse_float(melhor.get('conector', {}).get('custo_unitario_R_'), 0.0)
                peso_u = self._parse_float(melhor.get('conector', {}).get('peso_unitario_kg'), 0.0)
            custo_con_new = preco_u * num_conectores
            peso_con_kg_new = peso_u * num_conectores

            # Pela lógica requisitada, totais consideram apenas Conector + Revestimento
            custo_total_new = custo_rev_new + custo_con_new
            peso_total_kg_new = peso_rev_kg_new + peso_con_kg_new
            peso_total_g_new = peso_total_kg_new * 1000.0

            # Por via (novo)
            try:
                num_vias = int(requisitos.get('num_vias', 1) or 1)
                custo_por_via_new = float(custo_total_new) / max(num_vias, 1)
                peso_por_via_kg_new = float(peso_total_kg_new) / max(num_vias, 1)
                peso_por_via_g_new = float(peso_total_g_new) / max(num_vias, 1)
            except Exception:
                custo_por_via_new = float(custo_total_new)
                peso_por_via_kg_new = float(peso_total_kg_new)
                peso_por_via_g_new = float(peso_total_g_new)

            # Deltas vs cálculo atual
            delta_custo = float(custo_total_new) - float(melhor.get('custo_total', 0.0))
            delta_peso_g = float(peso_total_g_new) - float(melhor.get('peso_total_g', 0.0))
            delta_peso_kg = float(peso_total_kg_new) - float(melhor.get('peso_total_kg', 0.0))

            return {
                'custo_total_base_new': custo_total_new,
                'peso_total_g_base_new': peso_total_g_new,
                'peso_total_kg_base_new': peso_total_kg_new,
                'custo_por_via_base_new': custo_por_via_new,
                'peso_por_via_g_base_new': peso_por_via_g_new,
                'peso_por_via_kg_base_new': peso_por_via_kg_new,
                'delta_custo_total': delta_custo,
                'delta_peso_total_g': delta_peso_g,
                'delta_peso_total_kg': delta_peso_kg,
            }
        except Exception as e:
            print(f"DEBUG - Erro no recálculo com base_new: {e}")
            return {}
    
    def _preparar_dados_historico(self):
        """Prepara os dados do histórico de falhas para treinamento"""
        
        # Verificar se há dados suficientes
        if len(self.historico_falhas_df) < 10:
            raise ValueError("Histórico de falhas insuficiente para treinamento (mínimo 10 registros)")
        
        # Preparar features para o modelo de falhas
        falha_features = [
            'comprimento_total_mm', 'num_circuitos', 'temperatura_operacao_C',
            'corrente_max_circuito_A', 'ip_rating_numeric', 'bitola_media_mm2',
            'custo_total_R_', 'peso_total_kg', 'vibracao_nivel'
        ]
        
        # Verificar se todas as colunas existem
        missing_cols = [col for col in falha_features + ['falha_ocorreu'] 
                       if col not in self.historico_falhas_df.columns]
        
        if missing_cols:
            raise ValueError(f"Colunas faltando no histórico de falhas: {missing_cols}")
        
        # Limpar dados (remover NaN e valores inválidos)
        dados_limpos = self.historico_falhas_df[falha_features + ['falha_ocorreu']].copy()
        dados_limpos = dados_limpos.dropna()
        
        if len(dados_limpos) < 10:
            raise ValueError("Dados insuficientes após limpeza (mínimo 10 registros)")
        
        # Preparar encoder para vibração se necessário
        if 'vibracao_nivel' in dados_limpos.columns:
            if dados_limpos['vibracao_nivel'].dtype == 'object':
                le_vibracao = LabelEncoder()
                dados_limpos['vibracao_nivel'] = le_vibracao.fit_transform(dados_limpos['vibracao_nivel'])
                self.label_encoders['vibracao'] = le_vibracao
        
        return dados_limpos, falha_features
    
    def _gerar_dados_otimizacao(self):
        """Gera dados de otimização baseados no histórico real"""
        
        # Usar dados do histórico para criar dataset de otimização
        otim_data = []
        
        for _, row in self.historico_falhas_df.iterrows():
            # Calcular eficiências baseadas nos dados históricos
            eficiencia_custo = min(1.0, 100.0 / max(row['custo_total_R_'], 1))
            eficiencia_peso = min(1.0, 1000.0 / max(row['peso_total_kg'], 1))
            
            # Score baseado na ausência de falhas e eficiências
            score_base = 50 if row['falha_ocorreu'] == 0 else 10
            score_otimizacao = score_base + (eficiencia_custo * 30) + (eficiencia_peso * 20)
            
            otim_data.append({
                'bitola_media_mm2': row['bitola_media_mm2'],
                'corrente_max_circuito_A': row['corrente_max_circuito_A'],
                'custo_total_R_': row['custo_total_R_'],
                'peso_total_kg': row['peso_total_kg'],
                'score_otimizacao': min(100, score_otimizacao)
            })
        
        return pd.DataFrame(otim_data)
    
    def _treinar_modelos(self):
        """Treina os modelos de IA com dados reais"""
        
        try:
            # Preparar dados de falhas
            dados_falhas, falha_features = self._preparar_dados_historico()
            
            # Treinar modelo de predição de falhas
            X_falha = dados_falhas[falha_features]
            y_falha = dados_falhas['falha_ocorreu']
            
            if len(X_falha) < 5:
                print("AVISO: Poucos dados para treinamento robusto do modelo de falhas")
            
            self.falha_model = RandomForestClassifier(
                n_estimators=min(100, len(X_falha) * 2),
                random_state=42,
                min_samples_split=max(2, len(X_falha) // 10),
                min_samples_leaf=max(1, len(X_falha) // 20)
            )
            self.falha_model.fit(X_falha, y_falha)
            
            # Treinar modelo de otimização
            otim_dataset = self._gerar_dados_otimizacao()
            otim_features = ['bitola_media_mm2', 'corrente_max_circuito_A', 'custo_total_R_', 'peso_total_kg']
            
            X_otim = otim_dataset[otim_features]
            y_otim = otim_dataset['score_otimizacao']
            
            # Normalizar dados para rede neural
            self.scaler.fit(X_otim)
            X_otim_scaled = self.scaler.transform(X_otim)
            
            self.otimizacao_model = MLPRegressor(
                hidden_layer_sizes=(min(100, len(X_otim)), min(50, len(X_otim)//2)),
                max_iter=1000,
                random_state=42,
                alpha=0.001
            )
            self.otimizacao_model.fit(X_otim_scaled, y_otim)
            
            print("Modelos treinados com sucesso!")
            
        except Exception as e:
            print(f"Erro durante treinamento dos modelos: {e}")
            raise
    
    def otimizar_componentes(self, requisitos: Dict) -> Dict:
        """Otimização e recomendação de componentes usando dados reais"""
        
        try:
            # Debug: Imprimir requisitos recebidos
            print(f"DEBUG - Requisitos recebidos:")
            for key, value in requisitos.items():
                print(f"  {key}: {value}")
            
            # Debug: Verificar dados dos cabos disponíveis
            print(f"DEBUG - Cabos disponíveis no CSV:")
            print(f"  Total de cabos: {len(self.cabos_df)}")
            if not self.cabos_df.empty:
                print(f"  Colunas: {list(self.cabos_df.columns)}")
                print(f"  Corrente máxima disponível: {self.cabos_df['corrente_max_A_ISO6722'].max()}")
                print(f"  Temperatura máxima disponível: {self.cabos_df['temp_max_C'].max()}")
                print(f"  Bitolas disponíveis: {sorted(self.cabos_df['bitola_mm2'].unique())}")
            
            # Validar requisitos obrigatórios
            campos_obrigatorios = [
                'corrente_maxima', 'temperatura_max', 'num_vias', 
                'comprimento_total', 'custo_alvo', 'peso_maximo'
            ]
            
            for campo in campos_obrigatorios:
                if campo not in requisitos:
                    return {'erro': f'Campo obrigatório faltando: {campo}'}
            
            # Ajustar requisitos se necessário (tornar menos restritivos)
            corrente_requisito = requisitos['corrente_maxima']
            temp_requisito = requisitos['temperatura_max']
            
            # Debug: Verificar filtros iniciais
            print(f"DEBUG - Filtrando cabos com:")
            print(f"  Corrente >= {corrente_requisito}A")
            print(f"  Temperatura >= {temp_requisito}°C")
            
            # Pré-seleção de cabos com margem de segurança
            cabos_validos = self.cabos_df[
                (self.cabos_df['corrente_max_A_ISO6722'] >= corrente_requisito * 0.8) &  # 20% de margem
                (self.cabos_df['temp_max_C'] >= temp_requisito * 0.9)  # 10% de margem
            ].copy()
            
            print(f"DEBUG - Cabos após filtro com margem: {len(cabos_validos)}")
            
            # Se ainda não há cabos válidos, relaxar mais os critérios
            if cabos_validos.empty:
                print("DEBUG - Relaxando critérios...")
                cabos_validos = self.cabos_df[
                    (self.cabos_df['corrente_max_A_ISO6722'] >= corrente_requisito * 0.5) &
                    (self.cabos_df['temp_max_C'] >= temp_requisito * 0.8)
                ].copy()
                
                print(f"DEBUG - Cabos após relaxar critérios: {len(cabos_validos)}")
            
            # Se ainda está vazio, usar qualquer cabo (para debug)
            if cabos_validos.empty:
                print("DEBUG - Usando qualquer cabo disponível")
                cabos_validos = self.cabos_df.head(3).copy()  # Pegar os 3 primeiros
            
            # Debug: Conectores
            print(f"DEBUG - Conectores disponíveis no CSV:")
            print(f"  Total de conectores: {len(self.conectores_df)}")
            if not self.conectores_df.empty:
                print(f"  Vias máximas disponíveis: {self.conectores_df['num_vias'].max()}")
                print(f"  Corrente máxima por pino: {self.conectores_df['corrente_por_pino_max_A'].max()}")
            
            # Pré-seleção de conectores (mais flexível)
            conectores_validos = self.conectores_df[
                (self.conectores_df['num_vias'] >= requisitos['num_vias'] * 0.8) &  # 20% de margem
                (self.conectores_df['corrente_por_pino_max_A'] >= corrente_requisito * 0.8)
            ].copy()

            # Se o usuário especificou um PN, restringir ao conector escolhido
            try:
                conectores_especificados = requisitos.get('conectores_especificados', []) or []
                if conectores_especificados and 'part_number' in self.conectores_df.columns:
                    pn_sel = str(conectores_especificados[0].get('part_number', '')).strip()
                    if pn_sel:
                        m = self.conectores_df[self.conectores_df['part_number'] == pn_sel]
                        if not m.empty:
                            conectores_validos = m.copy()
            except Exception:
                pass
            
            # Filtrar por IP rating se especificado
            if 'ip_rating' in requisitos and not conectores_validos.empty:
                ip_especifico = conectores_validos[
                    conectores_validos['ip_rating'] == requisitos['ip_rating']
                ]
                if not ip_especifico.empty:
                    conectores_validos = ip_especifico
            
            print(f"DEBUG - Conectores válidos: {len(conectores_validos)}")
            
            # Se não há conectores válidos, relaxar critérios
            if conectores_validos.empty:
                conectores_validos = self.conectores_df.head(3).copy()  # Pegar os 3 primeiros
                print("DEBUG - Usando qualquer conector disponível")
            
            if cabos_validos.empty:
                return {'erro': f'Nenhum cabo encontrado no CSV. Verifique se cabos_variados.csv tem dados válidos.'}
            
            if conectores_validos.empty:
                return {'erro': f'Nenhum conector encontrado no CSV. Verifique se conectores_.csv tem dados válidos.'}
            
            # Gerar e avaliar combinações
            melhor_combinacao = None
            melhor_score = -1
            combinacoes_testadas = 0
            
            for _, cabo in cabos_validos.iterrows():
                for _, conector in conectores_validos.iterrows():
                    combinacoes_testadas += 1
                    
                    # Verificar compatibilidade de bitola (se coluna existir)
                    if 'compatibilidade_cabo_mm2' in conector and pd.notna(conector['compatibilidade_cabo_mm2']):
                        compat = str(conector['compatibilidade_cabo_mm2'])
                        if str(cabo['bitola_mm2']) not in compat:
                            continue
                    
                    # Calcular custos e peso (kg internamente; g para restrições/display)
                    try:
                        # Quantidade de conectores: usa lista especificada se presente, senão fallback
                        num_conectores = len(requisitos.get('conectores_especificados', [])) or requisitos.get('num_conectores', 1)

                        # Custo/peso dos conectores com a quantidade definida
                        custo_conector, peso_conector_kg = self._calc_custo_peso_conector(conector, num_conectores)

                        # Custo/peso do(s) cabo(s): se especificados, somar por cada segmento; senão usar comprimento_total com o cabo atual
                        cabos_especificados = requisitos.get('cabos_especificados', []) or []
                        custo_cabo = 0.0
                        peso_cabo_kg = 0.0
                        if cabos_especificados:
                            for seg in cabos_especificados:
                                try:
                                    comp = float(seg.get('comprimento', 0) or 0)
                                    bit = float(seg.get('bitola', cabo.get('bitola_mm2', 0)) or 0)
                                    flex = str(seg.get('flexibilidade', cabo.get('flexibilidade', ''))).strip()
                                    # Procurar registro correspondente no DF por bitola+flex; se não encontrar, usar cabo atual
                                    registro = None
                                    if 'flexibilidade' in self.cabos_df.columns:
                                        df_match = self.cabos_df[(self.cabos_df['bitola_mm2'] == bit) & (self.cabos_df['flexibilidade'].astype(str).str.strip() == flex)]
                                        if not df_match.empty:
                                            registro = df_match.iloc[0]
                                    if registro is None:
                                        registro = cabo
                                    # Preço e peso por metro com fallback kg/g
                                    preco_m = self._parse_float(registro.get('custo_por_metro_R_'), 0.0)
                                    peso_m_kg_val = self._parse_float(registro.get('peso_por_metro_kg'), 0.0)
                                    peso_m_g_val = self._parse_float(registro.get('peso_por_metro_g'), 0.0)
                                    peso_m = peso_m_kg_val if peso_m_kg_val > 0 else (peso_m_g_val / 1000.0 if peso_m_g_val > 0 else 0.0)
                                    custo_cabo += preco_m * comp
                                    peso_cabo_kg += peso_m * comp
                                except Exception:
                                    # Fallback para cabo atual com comprimento informado
                                    comp = float(seg.get('comprimento', 0) or 0)
                                    preco_m = self._parse_float(cabo.get('custo_por_metro_R_'), 0.0)
                                    peso_m_kg_val = self._parse_float(cabo.get('peso_por_metro_kg'), 0.0)
                                    peso_m_g_val = self._parse_float(cabo.get('peso_por_metro_g'), 0.0)
                                    peso_m = peso_m_kg_val if peso_m_kg_val > 0 else (peso_m_g_val / 1000.0 if peso_m_g_val > 0 else 0.0)
                                    custo_cabo += preco_m * comp
                                    peso_cabo_kg += peso_m * comp
                        else:
                            comprimento_total = float(requisitos['comprimento_total'])
                            preco_m = self._parse_float(cabo.get('custo_por_metro_R_'), 0.0)
                            peso_m_kg_val = self._parse_float(cabo.get('peso_por_metro_kg'), 0.0)
                            peso_m_g_val = self._parse_float(cabo.get('peso_por_metro_g'), 0.0)
                            peso_m = peso_m_kg_val if peso_m_kg_val > 0 else (peso_m_g_val / 1000.0 if peso_m_g_val > 0 else 0.0)
                            custo_cabo = preco_m * comprimento_total
                            peso_cabo_kg = peso_m * comprimento_total
                        # Revestimento: custo/peso unitário conforme CSV legado
                        custo_revestimento, peso_revestimento_kg = self._calc_custo_peso_revestimento_legacy(requisitos)
                        # Totais segundo a lógica solicitada: Conector + Revestimento
                        custo_total = custo_conector + custo_revestimento
                        peso_total_kg = peso_conector_kg + peso_revestimento_kg

                        # Converter para gramas apenas para comparação com restrição/UI
                        peso_total_g = peso_total_kg * 1000.0

                    except (ValueError, TypeError) as e:
                        print(f"DEBUG - Erro ao calcular custos: {e}")
                        continue
                    
                    # Verificar restrições de custo e peso (mais flexível)
                    if custo_total > requisitos['custo_alvo'] * 1.2:  # 20% de margem
                        continue
                    # comparar em gramas com meta em gramas
                    if peso_total_g > requisitos['peso_maximo'] * 1.2:  # 20% de margem
                        continue
                    
                    # Avaliar com modelo de otimização
                    try:
                        # Bitola média: usa especificados se presente (média ponderada pelo comprimento)
                        bitola_media = float(cabo['bitola_mm2'])
                        if cabos_especificados:
                            soma_len = 0.0
                            soma_bit = 0.0
                            for seg in cabos_especificados:
                                comp = float(seg.get('comprimento', 0) or 0)
                                bit = float(seg.get('bitola', bitola_media) or bitola_media)
                                soma_len += comp
                                soma_bit += bit * comp
                            if soma_len > 0:
                                bitola_media = soma_bit / soma_len

                        features = np.array([[
                            bitola_media,
                            float(corrente_requisito), 
                            custo_total, 
                            peso_total_kg
                        ]])
                        features_scaled = self.scaler.transform(features)
                        score = float(self.otimizacao_model.predict(features_scaled)[0])
                    except Exception as e:
                        print(f"DEBUG - Erro na avaliação da combinação: {e}")
                        # Fallback: usa ganhos relativos às metas (custo_alvo e peso_maximo)
                        try:
                            custo_alvo = float(requisitos.get('custo_alvo', custo_total) or custo_total)
                            peso_maximo_g = float(requisitos.get('peso_maximo', peso_total_g) or peso_total_g)
                            # ganhos relativos (0 a 1), zero se acima das metas
                            savings_custo = max(0.0, (custo_alvo - custo_total) / max(custo_alvo, 1e-6))
                            savings_peso = max(0.0, (peso_maximo_g - peso_total_g) / max(peso_maximo_g, 1e-6))
                            # combinação ponderada custo 60% e peso 40%
                            score = 100.0 * (0.6 * savings_custo + 0.4 * savings_peso)
                        except Exception:
                            # fallback mínimo caso metas não estejam acessíveis
                            score = 0.0

                    # Limitar o score no intervalo [0, 100]
                    score = max(0.0, min(100.0, float(score)))

                    # Atualiza melhor combinação após cálculo do score (normal ou fallback)
                    if score > melhor_score:
                        melhor_score = score
                        melhor_combinacao = {
                            'cabo': cabo.to_dict(),
                            'conector': conector.to_dict(),
                            'custo_total': custo_total,
                            'peso_total_kg': peso_total_kg,
                            'peso_total_g': peso_total_g,
                            'num_conectores': num_conectores,
                            'cabos_especificados': cabos_especificados
                        }
            
            print(f"DEBUG - Combinações testadas: {combinacoes_testadas}")
            
            if melhor_combinacao is None:
                # Fallback: escolher a melhor combinação possível ignorando restrições de custo/peso
                print("DEBUG - Nenhuma combinação dentro das metas. Ativando fallback de melhor aproximação.")
                try:
                    custo_alvo = float(requisitos.get('custo_alvo', 0.0) or 0.0)
                    peso_maximo_g = float(requisitos.get('peso_maximo', 0.0) or 0.0)
                except Exception:
                    custo_alvo = 0.0
                    peso_maximo_g = 0.0

                melhor_penalidade = float('inf')
                melhor_fallback = None

                for _, cabo in cabos_validos.iterrows():
                    for _, conector in conectores_validos.iterrows():
                        try:
                            num_conectores = len(requisitos.get('conectores_especificados', [])) or requisitos.get('num_conectores', 1)
                            custo_conector, peso_conector_kg = self._calc_custo_peso_conector(conector, num_conectores)
                            custo_revestimento, peso_revestimento_kg = self._calc_custo_peso_revestimento_legacy(requisitos)
                            custo_total = custo_conector + custo_revestimento
                            peso_total_kg = peso_conector_kg + peso_revestimento_kg
                            peso_total_g = peso_total_kg * 1000.0

                            # Penalidade relativa às metas (quanto menor, melhor)
                            c_ref = custo_alvo if custo_alvo > 0 else custo_total if custo_total > 0 else 1.0
                            p_ref = peso_maximo_g if peso_maximo_g > 0 else peso_total_g if peso_total_g > 0 else 1.0
                            penalidade = 0.6 * (custo_total / c_ref) + 0.4 * (peso_total_g / p_ref)

                            if penalidade < melhor_penalidade:
                                melhor_penalidade = penalidade
                                melhor_fallback = {
                                    'cabo': cabo.to_dict(),
                                    'conector': conector.to_dict(),
                                    'custo_total': custo_total,
                                    'peso_total_kg': peso_total_kg,
                                    'peso_total_g': peso_total_g,
                                    'num_conectores': num_conectores,
                                    'cabos_especificados': requisitos.get('cabos_especificados', []) or []
                                }
                        except Exception as e:
                            print(f"DEBUG - Fallback erro em combinação: {e}")
                            continue

                if melhor_fallback is None:
                    return {
                        'erro': f'Nenhuma combinação viável encontrada após testar {combinacoes_testadas} combinações. Verifique se os requisitos não são muito restritivos.'
                    }
                melhor_combinacao = melhor_fallback
            
            # Adicionar terminais compatíveis
            if not self.terminais_df.empty:
                terminais_compativeis = self.terminais_df[
                    (self.terminais_df['bitola_min_mm2'] <= melhor_combinacao['cabo']['bitola_mm2']) &
                    (self.terminais_df['bitola_max_mm2'] >= melhor_combinacao['cabo']['bitola_mm2']) &
                    (self.terminais_df['corrente_max_A'] >= corrente_requisito)
                ]
                
                if not terminais_compativeis.empty:
                    # Escolher terminal de menor custo
                    terminal = terminais_compativeis.loc[terminais_compativeis['custo_unitario_R_'].idxmin()]
                    melhor_combinacao['terminal'] = terminal.to_dict()
                    # OBS: Pela nova lógica, terminais não entram em custo/peso total
                else:
                    print("DEBUG - Nenhum terminal compatível encontrado")

            # Somar acessórios especificados (1 unidade por item)
            try:
                acessorios_especificados = requisitos.get('acessorios_especificados', []) or []
                # OBS: Pela nova lógica, acessórios não entram em custo/peso total
                _ = acessorios_especificados
            except Exception:
                pass
            
            print(f"DEBUG - Melhor combinação encontrada:")
            print(f"  Cabo: {melhor_combinacao['cabo']['bitola_mm2']}mm² - {melhor_combinacao['cabo']['corrente_max_A_ISO6722']}A")
            print(f"  Conector: {melhor_combinacao['conector']['num_vias']} vias - {melhor_combinacao['conector']['ip_rating']}")
            print(f"  Custo total: R$ {melhor_combinacao['custo_total']:.2f}")
            print(f"  Peso total: {melhor_combinacao['peso_total_g']:.1f}g")

            # Cálculo por via (novo): custo_total/num_vias e peso_total/num_vias
            try:
                num_vias = int(requisitos.get('num_vias', 1) or 1)
                melhor_combinacao['custo_por_via'] = float(melhor_combinacao['custo_total']) / max(num_vias, 1)
                melhor_combinacao['peso_por_via_kg'] = float(melhor_combinacao['peso_total_kg']) / max(num_vias, 1)
                melhor_combinacao['peso_por_via_g'] = float(melhor_combinacao['peso_total_g']) / max(num_vias, 1)
            except Exception:
                melhor_combinacao['custo_por_via'] = float(melhor_combinacao['custo_total'])
                melhor_combinacao['peso_por_via_kg'] = float(melhor_combinacao['peso_total_kg'])
                melhor_combinacao['peso_por_via_g'] = float(melhor_combinacao['peso_total_g'])

            # Recalcular com base_new e anexar deltas
            deltas = self._recalcular_com_base_new(melhor_combinacao, requisitos)
            if deltas:
                melhor_combinacao.update(deltas)
                print(f"DEBUG - Base_new custo: R$ {deltas.get('custo_total_base_new', 0):.2f} | Delta custo: {deltas.get('delta_custo_total', 0):.2f}")
                print(f"DEBUG - Base_new peso: {deltas.get('peso_total_g_base_new', 0):.1f}g | Delta peso: {deltas.get('delta_peso_total_g', 0):.1f}g")
            
            return melhor_combinacao
            
        except Exception as e:
            print(f"DEBUG - Erro geral durante otimização: {e}")
            import traceback
            traceback.print_exc()
            return {'erro': f'Erro durante otimização: {str(e)}'}

    
    def prever_falhas(self, projeto_otimizado: Dict, requisitos: Dict) -> Dict:
        """Predição de falhas usando modelo treinado com dados reais"""
        
        try:
            # Preparar features para predição baseadas no modelo treinado
            features_dict = {
                # converter comprimento de m para mm
                'comprimento_total_mm': float(requisitos.get('comprimento_total', 1.0)) * 1000.0,
                'num_circuitos': requisitos.get('num_circuitos', 1),
                'temperatura_operacao_C': requisitos['temperatura_max'],
                'corrente_max_circuito_A': requisitos['corrente_maxima'],
                'ip_rating_numeric': self._converter_ip_rating(requisitos.get('ip_rating', 'IP67')),
                'bitola_media_mm2': projeto_otimizado['cabo']['bitola_mm2'],
                'custo_total_R_': projeto_otimizado['custo_total'],
                # usar kg conforme treinamento
                'peso_total_kg': projeto_otimizado.get('peso_total_kg', 0),
                'vibracao_nivel': self._converter_vibracao(requisitos.get('nivel_vibracao', 'Medio'))
            }
            
            # Preparar array para predição
            feature_order = [
                'comprimento_total_mm', 'num_circuitos', 'temperatura_operacao_C',
                'corrente_max_circuito_A', 'ip_rating_numeric', 'bitola_media_mm2',
                'custo_total_R_', 'peso_total_kg', 'vibracao_nivel'
            ]
            
            X_pred = np.array([[features_dict[col] for col in feature_order]])
            
            # Fazer predição
            prob_falha = self.falha_model.predict_proba(X_pred)[0][1]
            
            # Classificar nível de risco
            if prob_falha < 0.3:
                nivel_risco = 'Baixo'
            elif prob_falha < 0.6:
                nivel_risco = 'Médio'
            else:
                nivel_risco = 'Alto'
            
            # Gerar recomendações
            recomendacoes = self._gerar_recomendacoes_reais(features_dict, prob_falha, projeto_otimizado)
            
            return {
                'probabilidade_falha': round(prob_falha, 3),
                'nivel_risco': nivel_risco,
                'recomendacoes': recomendacoes,
                'fatores_risco': self._identificar_fatores_risco(features_dict)
            }
            
        except Exception as e:
            return {'erro': f'Erro na predição de falhas: {str(e)}'}
    
    def _converter_ip_rating(self, ip_rating: str) -> int:
        """Converte IP rating para valor numérico"""
        conversao = {
            'IP54': 54, 'IP67': 67, 'IP68': 68, 'IP65': 65,
            'IP20': 20, 'IP44': 44, 'IP55': 55
        }
        return conversao.get(ip_rating, 67)
    
    def _converter_vibracao(self, nivel_vibracao: str) -> int:
        """Converte nível de vibração para valor numérico"""
        if 'vibracao' in self.label_encoders:
            try:
                return self.label_encoders['vibracao'].transform([nivel_vibracao])[0]
            except:
                pass
        
        # Fallback para conversão manual
        conversao = {'Baixo': 0, 'Medio': 1, 'Alto': 2}
        return conversao.get(nivel_vibracao, 1)
    
    def _identificar_fatores_risco(self, features: Dict) -> List[str]:
        """Identifica fatores de risco específicos"""
        fatores = []
        
        if features['temperatura_operacao_C'] > 100:
            fatores.append('Temperatura de operação elevada')
        
        if features['corrente_max_circuito_A'] / features['bitola_media_mm2'] > 20:
            fatores.append('Alta densidade de corrente')
        
        if features['vibracao_nivel'] == 2:
            fatores.append('Nível de vibração alto')
        
        if features['ip_rating_numeric'] < 60:
            fatores.append('Proteção IP insuficiente')
        
        return fatores
    
    def _gerar_recomendacoes_reais(self, features: Dict, prob_falha: float, projeto: Dict) -> List[str]:
        """Gera recomendações baseadas nos dados reais e análise"""
        recomendacoes = []
        
        if prob_falha > 0.7:
            recomendacoes.append("CRÍTICO: Revisão completa do projeto necessária")
        elif prob_falha > 0.5:
            recomendacoes.append("ATENÇÃO: Projeto apresenta riscos elevados")
        
        # Análise específica baseada nos dados
        if features['temperatura_operacao_C'] > projeto['cabo']['temp_max_C'] * 0.8:
            recomendacoes.append("Considerar cabo com temperatura máxima superior")
        
        densidade_corrente = features['corrente_max_circuito_A'] / features['bitola_media_mm2']
        if densidade_corrente > 15:
            recomendacoes.append("Densidade de corrente elevada - considerar bitola superior")
        
        if features['vibracao_nivel'] == 2 and features['ip_rating_numeric'] < 67:
            recomendacoes.append("Combinação de alta vibração e baixo IP - risco de infiltração")
        
        # Recomendações de manutenção
        if prob_falha > 0.4:
            recomendacoes.append("Implementar inspeções periódicas")
            recomendacoes.append("Monitorar temperatura de operação")
        
        if not recomendacoes:
            recomendacoes.append("Projeto dentro dos padrões de segurança")
        
        return recomendacoes
    
    def processar_projeto_completo(self, requisitos: Dict) -> Dict:
        """Processa um projeto completo através de todos os passos da IA"""
        
        try:
            # Validação inicial
            if not requisitos:
                return {'erro': 'Requisitos não fornecidos'}
            
            # Passo 1: Otimização
            projeto_otimizado = self.otimizar_componentes(requisitos)
            
            if 'erro' in projeto_otimizado:
                return projeto_otimizado
            
            # Passo 2: Predição de falhas
            analise_falhas = self.prever_falhas(projeto_otimizado, requisitos)
            
            if 'erro' in analise_falhas:
                return {'erro': 'Falha na análise de riscos', 'detalhes': analise_falhas}
            
            # Consolidar resultados
            resultado_final = {
                'status': 'sucesso',
                'bom_otimizada': projeto_otimizado,
                'analise_falhas': analise_falhas,
                'resumo': {
                    # custo_real: custo calculado com os dados reais inseridos (combinação otimizada)
                    'custo_real': round(projeto_otimizado['custo_total'], 2),
                    # custo_esperado: custo estimado a partir das bases em data_new
                    'custo_esperado': round(projeto_otimizado.get('custo_total_base_new', 0.0), 2),
                    # custo_total = custo_real - custo_esperado (conforme solicitado)
                    'custo_total': round(
                        float(projeto_otimizado['custo_total']) - float(projeto_otimizado.get('custo_total_base_new', 0.0)),
                        2
                    ),
                    # peso_real/peso_esperado e diferença (em gramas)
                    'peso_real': round(projeto_otimizado.get('peso_total_g', 0.0), 1),
                    'peso_esperado': round(projeto_otimizado.get('peso_total_g_base_new', 0.0), 1),
                    'peso_total': round(
                        float(projeto_otimizado.get('peso_total_g', 0.0)) - float(projeto_otimizado.get('peso_total_g_base_new', 0.0)),
                        1
                    ),
                    # Por via (novo)
                    'custo_por_via_real': round(
                        float(projeto_otimizado.get('custo_por_via', projeto_otimizado['custo_total']))
                        , 2
                    ),
                    'custo_por_via_esperado': round(
                        float(projeto_otimizado.get('custo_por_via_base_new', projeto_otimizado.get('custo_total_base_new', 0.0)))
                        , 2
                    ),
                    'peso_por_via_real_kg': round(
                        float(projeto_otimizado.get('peso_por_via_kg', projeto_otimizado.get('peso_total_kg', 0.0)))
                        , 4
                    ),
                    'peso_por_via_esperado_kg': round(
                        float(projeto_otimizado.get('peso_por_via_kg_base_new', projeto_otimizado.get('peso_total_kg_base_new', 0.0)))
                        , 4
                    ),
                    'peso_por_via_total_kg': round(
                        float(projeto_otimizado.get('peso_por_via_kg', projeto_otimizado.get('peso_total_kg', 0.0)))
                        - float(projeto_otimizado.get('peso_por_via_kg_base_new', projeto_otimizado.get('peso_total_kg_base_new', 0.0)))
                        , 4
                    ),
                    'nivel_risco': analise_falhas['nivel_risco'],
                    'probabilidade_falha': analise_falhas['probabilidade_falha'],
                    # Campos extras com comparação à base_new (quando disponível)
                    'custo_total_base_new': round(projeto_otimizado.get('custo_total_base_new', 0.0), 2),
                    'peso_total_base_new_g': round(projeto_otimizado.get('peso_total_g_base_new', 0.0), 1),
                    'delta_custo_total': round(projeto_otimizado.get('delta_custo_total', 0.0), 2),
                    'delta_peso_total_g': round(projeto_otimizado.get('delta_peso_total_g', 0.0), 1)
                }
            }
            
            return resultado_final
            
        except Exception as e:
            return {'erro': f'Erro no processamento completo: {str(e)}'}
    
    def salvar_modelo(self, caminho: str):
        """Salva os modelos treinados"""
        try:
            modelo_data = {
                'otimizacao_model': self.otimizacao_model,
                'falha_model': self.falha_model,
                'scaler': self.scaler,
                'label_encoders': self.label_encoders
            }
            
            with open(caminho, 'wb') as f:
                pickle.dump(modelo_data, f)
            
            print(f"Modelos salvos em: {caminho}")
            
        except Exception as e:
            print(f"Erro ao salvar modelos: {e}")
    
    def carregar_modelo(self, caminho: str):
        """Carrega modelos previamente treinados"""
        try:
            with open(caminho, 'rb') as f:
                modelo_data = pickle.load(f)
            
            self.otimizacao_model = modelo_data['otimizacao_model']
            self.falha_model = modelo_data['falha_model']
            self.scaler = modelo_data['scaler']
            self.label_encoders = modelo_data['label_encoders']
            
            print(f"Modelos carregados de: {caminho}")
            
        except Exception as e:
            print(f"Erro ao carregar modelos: {e}")
            raise