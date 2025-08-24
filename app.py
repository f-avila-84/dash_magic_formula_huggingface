import dash
from dash import dcc, html, dash_table
from dash.dependencies import Input, Output, State
import pandas as pd
import pyodbc
import datetime

# --- Configurações do Banco de Dados ---
DB_CONFIG = {
    'driver': '{ODBC Driver 18 for SQL Server}',
    'server': 'DESKTOP',
    'database': 'FundamentosDB',
    'uid': 'python_user',
    'pwd': 'python_user'
}

# --- Mapeamento de todas as colunas possíveis e seus nomes de exibição ---
ALL_COLUMNS_MAP = {
    'ticker': 'Ticker',
    'empresa': 'Empresa',
    'setor': 'Setor',
    'subsetor': 'Subsetor',
    'roic_clean': 'ROIC (%)',
    'earnings_yield_clean': 'EY (%)',
    'rank_roic': 'Rank ROIC',
    'rank_ey': 'Rank EY',
    'magic_formula_rank': 'Rank MF',
    'cotacao': 'Cotação (R$)',
    'vol_med_2m': 'Vol. Médio 2M (R$)',
    'pl': 'P/L',
    'pvp': 'P/VP',
    'div_yield': 'Div. Yield (%)',
    'lpa': 'LPA (R$)',
    '30_dias': 'Ret. 30D (%)',
    '12_meses': 'Ret. 12M (%)',
    'marg_liquida': 'Margem Líquida (%)',
    # NOVAS COLUNAS PARA O CÁLCULO DE ALOCAÇÃO (calculadas no Python)
    # Estes são os nomes internos que o Pandas usará.
    'valor_alocado': 'Valor Alocado (R$)',
    'qtd_acoes': 'Qtd. Ações',
    'peso_carteira': '% na Carteira',
    'data_execucao': 'Data Execução',
}

# --- Regras de Formatação para os nomes de exibição das colunas ---
FORMATTING_RULES = {
    'ROIC (%)': lambda x: '{:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'EY (%)': lambda x: '{:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'Cotação (R$)': lambda x: 'R$ {:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'Vol. Médio 2M (R$)': lambda x: 'R$ {:,}'.format(int(x)) if pd.notna(x) else 'N/A',
    'P/L': lambda x: '{:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'P/VP': lambda x: '{:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'Div. Yield (%)': lambda x: '{:.2f}%'.format(x) if pd.notna(x) else 'N/A',
    'LPA (R$)': lambda x: 'R$ {:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'Ret. 30D (%)': lambda x: '{:.2f}%'.format(x) if pd.notna(x) else 'N/A',
    'Ret. 12M (%)': lambda x: '{:.2f}%'.format(x) if pd.notna(x) else 'N/A',
    'Margem Líquida (%)': lambda x: '{:.2f}%'.format(x) if pd.notna(x) else 'N/A',
    'Valor Alocado (R$)': lambda x: 'R$ {:.2f}'.format(x) if pd.notna(x) else 'N/A',
    'Qtd. Ações': lambda x: '{:.0f}'.format(x) if pd.notna(x) else 'N/A',
    '% na Carteira': lambda x: '{:.2f}%'.format(x) if pd.notna(x) else 'N/A',
    'Data Execução': lambda x: pd.to_datetime(x).strftime('%d/%m/%Y') if pd.notna(x) else 'N/A',
}

# --- Colunas selecionadas por padrão no multiselect (usando os nomes de exibição) ---
DEFAULT_SELECTED_COLUMNS_DISPLAY = [
    'Ticker', 
    'Empresa', 
    'Setor', 
    #'Subsetor', 
    'Cotação (R$)', 
    'Vol. Médio 2M (R$)',
    'ROIC (%)', 
    'EY (%)', 
    'Rank MF', 
    #'P/L', 
    #'P/VP', 
    #'Div. Yield (%)', 
    #'LPA (R$)',
    #'Ret. 30D (%)', 
    #'Ret. 12M (%)', 
    #'Margem Líquida (%)', 
    'Valor Alocado (R$)',
    'Qtd. Ações', 
    '% na Carteira',
]

# --- Função para carregar dados do arquivo CSV exportado ---
# Necessario para deploy no Hugging Face, que não permite conexões diretas ao SQL Server
def get_magic_formula_data():
    try:
        # Carrega os dados de um arquivo CSV local
        # Certifique-se que 'fundamentus_data.csv' está no seu repositório GitHub
        df = pd.read_csv('fundamentus_data.csv') 
        
        # Converte a coluna 'data_execucao' para datetime, se ela vier como string no CSV
        if 'data_execucao' in df.columns:
            df['data_execucao'] = pd.to_datetime(df['data_execucao']) 

        # Assegura que as colunas '30_dias' e '12_meses' são numéricas
        for col in ['30_dias', '12_meses']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        # Inicializa as colunas de alocação com 0.0 para que sempre existam no DataFrame
        for alloc_col in ['valor_alocado', 'qtd_acoes', 'peso_carteira']:
            if alloc_col not in df.columns:
                df[alloc_col] = 0.0

        data_execucao_val = None
        if 'data_execucao' in df.columns and not df.empty:
            data_execucao_val = df['data_execucao'].iloc[0]

        return df, data_execucao_val
    except Exception as e:
        print(f"Erro ao carregar dados do arquivo: {e}")
        # Retorna um DataFrame vazio e None para data_execucao em caso de erro
        return pd.DataFrame(), None



# --- Função para calcular alocação para um dado DataFrame ---
def calculate_allocation_for_df(df_to_calc, total_invest, tipo_compra):
    df_to_calc['cotacao'] = pd.to_numeric(df_to_calc['cotacao'], errors='coerce')
    
    # Reset allocation columns before calculation for all rows
    df_to_calc['qtd_acoes'] = 0.0
    df_to_calc['valor_alocado'] = 0.0
    df_to_calc['peso_carteira'] = 0.0

    df_selected_for_calc = df_to_calc[df_to_calc['_selected_for_allocation']].copy()

    if total_invest > 0 and not df_selected_for_calc.empty:
        num_empresas_selecionadas_para_alocacao = len(df_selected_for_calc)
        if num_empresas_selecionadas_para_alocacao > 0:
            investimento_por_empresa_ideal = total_invest / num_empresas_selecionadas_para_alocacao
            lot_size = 1 if tipo_compra == 'Fracionário (1+ ações)' else 100

            for index, row in df_selected_for_calc.iterrows():
                cotacao = row['cotacao']
                if pd.notna(cotacao) and cotacao > 0:
                    ideal_shares = investimento_por_empresa_ideal / cotacao
                    if tipo_compra == 'Fracionário (1+ ações)':
                        shares_to_buy = round(ideal_shares)
                    else:
                        shares_to_buy = round(ideal_shares / lot_size) * lot_size
                    if shares_to_buy < 0:
                        shares_to_buy = 0
                    df_to_calc.loc[index, 'qtd_acoes'] = shares_to_buy
                    df_to_calc.loc[index, 'valor_alocado'] = shares_to_buy * cotacao

            total_alocado_real = df_to_calc['valor_alocado'].sum()
            if total_alocado_real > 0:
                df_to_calc['peso_carteira'] = (df_to_calc['valor_alocado'] / total_alocado_real) * 100
    return df_to_calc

# --- Inicialização do App Dash ---
app = dash.Dash(__name__, external_stylesheets=['/assets/style.css'])
app.title = "Fórmula Mágica de Joel Greenblatt"

# --- Layout do Dashboard ---
app.layout = html.Div([
    # Store para guardar o DataFrame bruto e evitar múltiplas chamadas ao DB
    dcc.Store(id='raw-data-store'),
    dcc.Store(id='filtered-data-store'), # Store para dados filtrados (pré-alocação)
    dcc.Store(id='calculated-data-store'), # Store para dados com alocação calculada

    # Cabeçalho Fixo
    html.Div(id='fixed-header-container', children=[
        html.Div(className='golden-line'),
        html.H1("A FÓRMULA MÁGICA", className='header-title-text', style={'color': '#EFC448'}),
        html.H1("de JOEL GREENBLATT", className='header-subtitle-text', style={'color': 'white'}),
        html.Div(className='golden-line'),
    ]),

    # Wrapper para Sidebar e Conteúdo Principal (para layout flexível)
    html.Div(className='main-content-wrapper', children=[
        # Sidebar
        html.Div(id='sidebar', children=[
            html.H3("Configurações do Ranking"),
            html.Div([
                html.P("Número de empresas a exibir e pré-selecionar:", className='sidebar-label'),
                dcc.Slider(
                    id='num-empresas-slider',
                    min=1, max=50, step=1, value=20,
                    marks={i: str(i) for i in range(0, 51, 10)},
                    className='dash-slider-custom' # Para aplicar CSS customizado
                )
            ]),
            html.Div([
                html.P("Volume Médio Negociado (últimos 2 meses) Mínimo (R$):", className='sidebar-label'),
                dcc.Input(
                    id='min-volume-input',
                    type='number',
                    value=20000000.0,
                    step=1000000.0,
                    min=0.0,
                    className='dash-input-custom'
                )
            ]),
            html.Hr(), # Separador
            html.H3("Configurações de Investimento"),
            html.Div([
                html.P("Valor a Investir (R$):", className='sidebar-label'),
                dcc.Input(
                    id='total-investimento-input',
                    type='number',
                    value=10000.0,
                    step=100.0,
                    min=0.0,
                    className='dash-input-custom'
                )
            ]),
            html.Div([
                html.P("Tipo de Lote de Compra:", className='sidebar-label'),
                dcc.RadioItems(
                    id='tipo-compra-radio',
                    options=[
                        {'label': 'Fracionário (1+ ações)', 'value': 'Fracionário (1+ ações)'},
                        {'label': 'Padrão (100+ ações)', 'value': 'Padrão (100+ ações)'}
                    ],
                    value='Fracionário (1+ ações)',
                    className='dash-radioitems-custom'
                )
            ]),
            html.Hr(), # Separador
            html.H3("Colunas a Exibir"),
            html.Div([
                html.P("Selecione as colunas para exibir:", className='sidebar-label'),
                dcc.Dropdown(
                    id='selected-columns-dropdown',
                    options=[{'label': col, 'value': col} for col in ALL_COLUMNS_MAP.values()],
                    value=DEFAULT_SELECTED_COLUMNS_DISPLAY,
                    multi=True,
                    className='dash-dropdown-custom' # Para aplicar CSS customizado
                )
            ]),
        ]),

        # Conteúdo Principal
        html.Div(id='main-content', children=[
            html.H2("Dashboard de Ranking e Alocação de Investimento"),
            html.P("Marque as caixas para incluir as empresas no cálculo de alocação de investimento. Os valores de 'Qtd. Ações', 'Valor Alocado' e 'Peso na Carteira' serão atualizados dinamicamente."),

            # Tabela de Dados
            dash_table.DataTable(
                id='magic-formula-table',
                # colunas serão definidas no callback
                row_selectable='multi', # Habilita checkboxes de seleção
                # Dados serão definidos no callback
                style_as_list_view=True,
                style_table={'overflowX': 'auto', 'border': '1px solid #1E3D82', 'borderRadius': '8px', 'boxShadow': '0 4px 8px rgba(0,0,0,0.1)'},
                style_header={
                    'backgroundColor': '#EEEEEE',
                    'fontWeight': 'bold',
                    'color': '#1E3D82',
                    'borderBottom': '2px solid #1E3D82',
                    'fontFamily': 'Montserrat', #'sans-serif'
                },
                style_data_conditional=[
                    {
                        'if': {'row_index': 'odd'},
                        'backgroundColor': '#F8F8F8'
                    },
                    {
                        'if': {'row_index': 'even'},
                        'backgroundColor': '#EEEEEE'
                    },
                ],
            ),

            # Info Box (Data de Atualização)
            html.Div(id='info-box', className='info-box-container', children=[
                html.P(id='last-updated-date-text'),
                html.P(id='source-text')
            ]),

            html.Hr(), # Separador
            html.H3("Resumo da Alocação de Investimento"),
            html.Div(id='allocation-summary'), # Resumo será preenchido por callback

            html.Hr(), # Separador
            html.H3("Entendendo as Métricas:"),
            html.Ul([
                html.Li([
                    html.B("ROIC (Return on Invested Capital):"),
                    " Mede a eficiência com que uma empresa usa o capital investido para gerar lucro. Quanto maior, melhor."
                ]),
                html.Li([
                    html.B("EY:"),
                    " É o inverso do P/L (Preço/Lucro), ou seja, Lucro por Ação / Preço por Ação. Indica o retorno percentual que o lucro da empresa representa em relação ao preço da ação. Quanto maior, mais \"barata\" a empresa em relação aos seus lucros."
                ]),
                html.Li([
                    html.B("Rank MF:"),
                    " Ranking da Fórmula Mágica. É a soma dos rankings de ROIC e Earnings Yield. Empresas com menor soma são consideradas as melhores pela Fórmula Mágica."
                ]),
                html.Li([
                    html.B("Cotação (R$):"),
                    " Preço da ação no fechamento do dia anterior."
                ]),
                html.Li([
                    html.B("Vol. Médio 2M (R$):"),
                    " Volume médio negociado da ação nos últimos 2 meses. Importante para avaliar a liquidez."
                ]),
                html.Li([
                    html.B("P/L (Preço/Lucro):"),
                    " Relação entre o preço da ação e o lucro por ação. Indica quantos anos de lucro são necessários para \"pagar\" o preço da ação."
                ]),
                html.Li([
                    html.B("P/VP (Preço/Valor Patrimonial):"),
                    " Relação entre o preço da ação e o valor patrimonial por ação. Indica o quanto o mercado está pagando pelo patrimônio líquido da empresa."
                ]),
                html.Li([
                    html.B("Div. Yield (%):"),
                    " Dividendo por ação dividido pelo preço da ação. Indica o retorno em dividendos em relação ao preço da ação."
                ]),
                html.Li([
                    html.B("LPA (Lucro Por Ação):"),
                    " Lucro líquido da empresa dividido pelo número de ações."
                ]),
                html.Li([
                    html.B("Ret. 30D (%):"),
                    " Variação percentual do preço da ação nos últimos 30 dias."
                ]),
                html.Li([
                    html.B("Ret. 12M (%):"),
                    " Variação percentual do preço da ação nos últimos 12 meses."
                ]),
                html.Li([
                    html.B("Margem Líquida (%):"),
                    " Lucro líquido dividido pela receita líquida. Indica a porcentagem de cada real de receita que se transforma em lucro."
                ]),
                html.Li([
                    html.B("Valor Alocado (R$):"),
                    " O valor real alocado para a empresa, considerando a cotação e a quantidade de ações compradas."
                ]),
                html.Li([
                    html.B("Qtd. Ações:"),
                    " A quantidade de ações a serem compradas da empresa, arredondada para a unidade ou lote mais próxima."
                ]),
                html.Li([
                    html.B("% na Carteira:"),
                    " O peso percentual real da empresa na carteira, com base no valor alocado."
                ]),
            ])
        ])
    ])
])

# --- Callbacks ---

# Callback inicial para carregar e armazenar os dados brutos e a data de execução
@app.callback(
    Output('raw-data-store', 'data'),
    Output('last-updated-date-text', 'children'),
    Output('source-text', 'children'),
    Input('raw-data-store', 'data') # Input dummy para disparar na inicialização
)
def load_raw_data(dummy_input):
    df_raw, data_execucao = get_magic_formula_data()
    
    date_text = ""
    source_elem = html.Span() # Elemento HTML vazio por padrão
    
    if data_execucao:
        formatted_date = data_execucao.strftime('%d/%m/%Y')
        date_text = f"Dados atualizados em: {formatted_date}"
        source_elem = html.Span([
            "Fonte: ",
            html.A("Fundamentus", href="https://www.fundamentus.com.br/", target="_blank", rel="noopener noreferrer")
        ])
    else:
        date_text = "Data de atualização dos dados não disponível."
        source_elem = html.Span() # Ainda vazio se não houver dados

    # Adicionar a coluna de seleção para uso futuro
    df_raw['_selected_for_allocation'] = True # Será ajustado pelos filtros e interações

    return df_raw.to_json(date_format='iso', orient='split'), date_text, source_elem

# Callback para filtrar os dados com base nos controles da sidebar e preparar para a tabela
@app.callback(
    [Output('filtered-data-store', 'data'),
     Output('magic-formula-table', 'data'),
     Output('magic-formula-table', 'columns'),
     Output('magic-formula-table', 'selected_rows')],
    [Input('num-empresas-slider', 'value'),
     Input('min-volume-input', 'value'),
     Input('selected-columns-dropdown', 'value'),
     Input('raw-data-store', 'data')] # Depende dos dados brutos
)
def update_filtered_data_and_table(num_empresas, min_volume, selected_cols_display, raw_data_json):
    if not raw_data_json:
        # Retorna valores vazios se os dados brutos não estiverem carregados
        return pd.DataFrame().to_json(date_format='iso', orient='split'), [], [], []

    df_raw = pd.read_json(raw_data_json, orient='split')

    if df_raw.empty:
        return pd.DataFrame().to_json(date_format='iso', orient='split'), [], [], []

    # Aplica filtro de volume
    df_filtered = df_raw[df_raw['vol_med_2m'] >= min_volume].copy()
    df_filtered = df_filtered.sort_values(by='magic_formula_rank')

    # Limita ao número de empresas (após filtros)
    df_filtered = df_filtered.head(num_empresas)
    df_filtered.reset_index(drop=True, inplace=True)

    # Inicializa a coluna de seleção para as empresas filtradas (todas selecionadas por padrão no início)
    df_filtered['_selected_for_allocation'] = True 

    # Prepara as colunas para o Dash DataTable
    dash_table_columns = [
        {"name": "Nº", "id": "Nº"},
    ]
    
    # Mapear os nomes de exibição de volta para os IDs reais das colunas
    reverse_map = {v: k for k, v in ALL_COLUMNS_MAP.items()}

    # Adiciona as colunas selecionadas pelo usuário
    for col_display_name in selected_cols_display:
        original_col_name = reverse_map.get(col_display_name, col_display_name)
        # Garante que a coluna de seleção real (interna) não seja adicionada explicitamente se não estiver na lista de exibição
        if original_col_name in df_filtered.columns and col_display_name not in ["Nº"]:
            dash_table_columns.append({"name": col_display_name, "id": original_col_name})
            
    # Explicitamente adiciona as colunas calculadas de alocação (sempre visíveis)
    # Garante que o ID da coluna para o DataTable seja o nome original do DB/DataFrame
    calculated_cols_original_names = ['valor_alocado', 'qtd_acoes', 'peso_carteira']
    for original_name in calculated_cols_original_names:
        display_name = ALL_COLUMNS_MAP[original_name] # Obtém o nome de exibição
        # Adiciona se não estiver já presente
        if original_name in df_filtered.columns and original_name not in [col['id'] for col in dash_table_columns]:
            dash_table_columns.append({"name": display_name, "id": original_name})


    # Prepara os dados para a tabela, aplicando formatação e incluindo a coluna 'Nº'
    df_for_display = df_filtered.copy()
    df_for_display.insert(0, 'Nº', range(1, 1 + len(df_for_display)))

    # Aplica as regras de formatação para as colunas que serão exibidas
    for col_def in dash_table_columns:
        col_id = col_def['id']
        col_name = col_def['name'] # Nome de exibição, usado para o FORMATTING_RULES
        if col_name in FORMATTING_RULES and col_id in df_for_display.columns:
            df_for_display[col_id] = df_for_display[col_id].apply(FORMATTING_RULES[col_name])

    # Converte o DataFrame para o formato de dicionário que o DataTable espera
    table_data = df_for_display.to_dict('records')

    # Retorna os índices das linhas selecionadas inicialmente (todas as visíveis)
    initial_selected_rows_indices = list(range(len(df_filtered)))

    return df_filtered.to_json(date_format='iso', orient='split'), table_data, dash_table_columns, initial_selected_rows_indices

# Callback para recalcular a alocação e atualizar o resumo, disparado por:
# 1. Mudança na seleção de linhas da tabela
# 2. Mudança no valor total de investimento
# 3. Mudança no tipo de compra (fracionário/padrão)
@app.callback(
    [Output('calculated-data-store', 'data'),
     Output('allocation-summary', 'children')],
    [Input('magic-formula-table', 'selected_rows'),
     Input('total-investimento-input', 'value'),
     Input('tipo-compra-radio', 'value')],
    [State('filtered-data-store', 'data')] # Usa os dados filtrados como estado
)
def update_allocation_and_summary(selected_rows_indices, total_investimento, tipo_compra, filtered_data_json):
    if not filtered_data_json:
        return pd.DataFrame().to_json(date_format='iso', orient='split'), html.P("Não há dados para calcular alocação.")

    df_filtered = pd.read_json(filtered_data_json, orient='split')

    if df_filtered.empty:
        return pd.DataFrame().to_json(date_format='iso', orient='split'), html.P("Nenhuma empresa atende aos critérios de filtro.")

    # Atualiza a coluna '_selected_for_allocation' com base nos selected_rows_indices
    df_filtered['_selected_for_allocation'] = False
    if selected_rows_indices is not None:
        df_filtered.loc[selected_rows_indices, '_selected_for_allocation'] = True

    # Calcula a alocação
    df_with_allocation = calculate_allocation_for_df(df_filtered.copy(), total_investimento, tipo_compra)

    # Prepara o resumo
    df_selected_final = df_with_allocation[df_with_allocation['_selected_for_allocation']].copy()
    total_alocado_real_final = df_selected_final['valor_alocado'].sum()
    num_empresas_selecionadas_final = len(df_selected_final) # Variável correta

    summary_elements = []
    summary_elements.append(html.P(f"Valor a Investir: R$ {total_investimento:,.2f}"))
    summary_elements.append(html.P(f"Número de Empresas Selecionadas para Alocação: {num_empresas_selecionadas_final}"))

    if num_empresas_selecionadas_final > 0:
        investimento_por_empresa_ideal_final = total_investimento / num_empresas_selecionadas_final
        summary_elements.append(html.P(f"Valor Alocado por Empresa (Ideal): R$ {investimento_por_empresa_ideal_final:,.2f}"))
    else:
        summary_elements.append(html.P(f"Valor Alocado por Empresa (Ideal): R$ 0.00"))

    summary_elements.append(html.P(f"Valor Total Alocado (Real): R$ {total_alocado_real_final:,.2f}"))
    summary_elements.append(html.P(f"Diferença (Não Alocado): R$ {total_investimento - total_alocado_real_final:,.2f}"))

    return df_with_allocation.to_json(date_format='iso', orient='split'), html.Div(summary_elements)

# Callback para atualizar a tabela com os valores de alocação calculados
@app.callback(
    Output('magic-formula-table', 'data', allow_duplicate=True), # Permite duplicar a saída
    [Input('calculated-data-store', 'data')],
    [State('selected-columns-dropdown', 'value')],
    prevent_initial_call=True # Importante para evitar loop infinito
)
def update_table_with_calculated_data(calculated_data_json, selected_cols_display):
    if not calculated_data_json:
        return []

    df_calculated = pd.read_json(calculated_data_json, orient='split')

    # Reconstroi a lista de IDs de colunas para exibição na tabela
    # Deve ser a mesma lógica do update_filtered_data_and_table
    dash_table_columns_ids = ["Nº"]
    reverse_map = {v: k for k, v in ALL_COLUMNS_MAP.items()}

    for col_display_name in selected_cols_display:
        original_col_name = reverse_map.get(col_display_name, col_display_name)
        if original_col_name in df_calculated.columns and col_display_name != "Nº":
            dash_table_columns_ids.append(original_col_name)
    
    # Adiciona as colunas calculadas
    calculated_cols_original_names = ['valor_alocado', 'qtd_acoes', 'peso_carteira']
    for original_name in calculated_cols_original_names:
        display_name = ALL_COLUMNS_MAP[original_name] # Obtém o nome de exibição
        if original_name in df_calculated.columns and original_name not in dash_table_columns_ids:
            dash_table_columns_ids.append(original_name)


    df_for_display = df_calculated.copy()
    df_for_display.insert(0, 'Nº', range(1, 1 + len(df_for_display))) # Adiciona Nº de volta

    # Aplica formatação para as colunas que estão na tabela
    for col_id in dash_table_columns_ids:
        col_display_name = ALL_COLUMNS_MAP.get(col_id, col_id) 
        if col_display_name in FORMATTING_RULES and col_id in df_for_display.columns:
            df_for_display[col_id] = df_for_display[col_id].apply(FORMATTING_RULES[col_display_name])

    return df_for_display[dash_table_columns_ids].to_dict('records')


if __name__ == '__main__':
    app.run(debug=True)