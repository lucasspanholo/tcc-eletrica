# Chicote Optimizer Project

Projeto Django para otimização de componentes de chicotes elétricos (cabos, conectores, terminais e acessórios) com base em bases CSV. Inclui uma interface web para criar projetos, selecionar parâmetros e executar a otimização com motor de IA.

## Visão Geral

- Backend em Django (`project/`, `chicote_optimizer/`).
- UI principal em `Novo Projeto` para configurar e rodar a otimização.
- Bases de dados em CSV (`data/` e `data_new/`) com separador `;` e codificação `latin-1`.
- Conversão robusta de números com vírgula decimal (ex.: `0,35`) para evitar erros de comparação.

## Pré-requisitos

- `Python 3.11` (recomendado) e `pip`.
- macOS (ambiente atual); também funciona em Linux/Windows com ajustes mínimos.

## Instalação

1. Crie e ative um ambiente virtual:
   - macOS/Linux:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
   - Windows (PowerShell):
     ```powershell
     python -m venv venv
     .\venv\Scripts\activate
     ```

2. Instale dependências:
   ```bash
   pip install -r requirements.txt
   ```

3. Aplique migrações do banco:
   ```bash
   python manage.py migrate
   ```

## Execução

Inicie o servidor de desenvolvimento:

```bash
python manage.py runserver 0.0.0.0:8000
```

Acesse no navegador:

- `http://0.0.0.0:8000/` (padrão)
- `http://0.0.0.0:8000/novo-projeto/` (fluxo principal)

## Configuração de Ambiente

- `ALLOWED_HOSTS`: já configurado para `localhost`, `127.0.0.1` e `0.0.0.0` em `project/settings.py`.
- `STATICFILES_DIRS`: se aparecer o aviso de diretório inexistente, crie a pasta `static/` na raiz do projeto ou ajuste o caminho em `settings.py`.
- Bases CSV: coloque os arquivos nas pastas `data/` e/ou `data_new/` (ver seções abaixo). Use separador `;` e codificação `latin-1`.

## Uso da Aplicação

1. Acesse `Novo Projeto` em `http://0.0.0.0:8000/novo-projeto/`.
2. Preencha os parâmetros do projeto (nome, requisitos elétricos, limites de bitola/corrente, etc.).
3. Selecione componentes a partir das listas carregadas dos CSV (cabos, conectores, terminais, acessórios).
4. Execute a otimização; os resultados mostram combinações recomendadas com custo/peso estimados.

Notas importantes:
- Os dados das listas são carregados de `data/` automaticamente.
- Números com vírgula decimal (ex.: `21,46`) são convertidos internamente, evitando erros como `'>=' not supported between instances of 'str' and 'float'`.
- Caso altere os CSV, recarregue a página; o servidor detecta mudanças e recarrega.

## Bases de Dados (CSV)

Pastas suportadas:

- `data/` (base principal)
  - `acessorios_.csv`
  - `cabos_variados.csv`
  - `conectores_.csv`
  - `terminais_.csv`
  - `historico_falhas_.csv`

- `data_new/` (variações novas/flexíveis)
  - `base_acessorio_or.csv`
  - `base_cabos_or.csv`
  - `base_conectores_or.csv`
  - `base_terminais_Or.csv`

Formato esperado:

- Separador: `;`
- Codificação: `latin-1`
- Exemplos de colunas importantes (podem variar conforme base, os nomes são normalizados removendo espaços extras):
  - Cabos: `bitola_mm2`, `corrente_max_A_ISO6722`, `temp_max_C`, `custo_por_metro_R_`, `peso_por_metro_kg`.
  - Conectores: `num_vias`, `corrente_por_pino_max_A`, `custo_unitario_R_`, `peso_unitario_kg`.
  - Terminais: `bitola_min_mm2`, `bitola_max_mm2`, `corrente_max_A`, `custo_unitario_R_`, `peso_unitario_kg`.
  - Acessórios: `tipo_acessorio`, `part_number`, `custo_unitario_R_`, `peso_unitario_kg`.

Observações:
- Valores como `0,35` são aceitos; a aplicação converte para `0.35` automaticamente.
- Colunas com nomes levemente diferentes são compatibilizadas removendo espaços excedentes.

## Rotas Principais

- `GET /novo-projeto/`: página de criação e otimização de projeto.
- `GET /admin/` (opcional): administração Django, requer superusuário.

## Pontos de Entrada no Código

- UI e views: `chicote_optimizer/views.py` + templates em `chicote_optimizer/templates/chicote_optimizer/`.
- Motor de IA e carregamento de planilhas: `chicote_optimizer/ia_engine.py`.
- Configurações do projeto: `project/settings.py`.

## Dicas e Solução de Problemas

- Erro `DisallowedHost`: já mitigado via `ALLOWED_HOSTS`. Se mudar host, ajuste em `settings.py`.
- Aviso `STATICFILES_DIRS`: crie a pasta `static/` na raiz ou remova/ajuste a configuração.
- Erros de comparação (`'>=' not supported...`): verifique se seus CSV usam `;` e `latin-1` e se números usam vírgula decimal. O código já converte, mas CSVs com colunas inesperadas podem exigir ajuste.
- Codificação incorreta: salve como `latin-1` ou UTF-8 sem BOM; se aparecer caracteres estranhos, prefira `latin-1`.

## Desenvolvimento

- Para atualizar bases, edite os CSV em `data/` e/ou `data_new/` e recarregue a página.
- Alterações no motor de IA: veja funções `_carregar_planilhas`, `_carregar_planilhas_new` e utilitários de conversão numérica em `ia_engine.py`.
- Estilos e estáticos: utilize a pasta `static/` e configure em `settings.py`.

## Comandos Úteis

```bash
# Formatar/migrar banco
python manage.py makemigrations
python manage.py migrate

# Criar superusuário
python manage.py createsuperuser

# Rodar servidor
python manage.py runserver 0.0.0.0:8000
```

## Estrutura do Projeto (simplificada)

```
chicote_optimizer_project/
├── chicote_optimizer/
│   ├── ia_engine.py
│   ├── views.py
│   ├── urls.py
│   └── templates/chicote_optimizer/
├── data/
├── data_new/
├── project/
│   ├── settings.py
│   └── urls.py
├── manage.py
├── requirements.txt
└── README.md
```

## Licença

Este repositório não define uma licença explícita. Consulte o proprietário do projeto antes de reutilizar o código.