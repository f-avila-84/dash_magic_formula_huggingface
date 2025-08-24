# export_data.py (Salve este arquivo na raiz do seu projeto e execute-o localmente UMA VEZ)

import pyodbc
import pandas as pd

import os

# Define o nome do arquivo a ser exportado
nome_arquivo = 'fundamentus_data.csv'

# Obtém o diretório onde o script está salvo
diretorio_script = os.path.dirname(__file__)

# Cria o caminho completo para o arquivo de exportação
caminho_arquivo_exportar = os.path.join(diretorio_script, nome_arquivo)

# Assegure que estas configurações correspondam às do seu DB_CONFIG no app.py
DB_CONFIG = {
    'driver': '{ODBC Driver 18 for SQL Server}',
    'server': 'DESKTOP', # Este é o seu servidor local
    'database': 'FundamentosDB',
    'uid': 'python_user',
    'pwd': 'python_user'
}

conn_str = (
    f"DRIVER={DB_CONFIG['driver']};"
    f"SERVER={DB_CONFIG['server']};"
    f"DATABASE={DB_CONFIG['database']};"
    f"UID={DB_CONFIG['uid']};"
    f"PWD={DB_CONFIG['pwd']};"
    f"Encrypt=yes;"
    f"TrustServerCertificate=yes;"
    f"Connection Timeout=30;"
)

try:
    cnxn = pyodbc.connect(conn_str)
    query = """
    SELECT
        ticker, empresa, setor, subsetor, roic_clean, earnings_yield_clean, rank_roic, rank_ey, magic_formula_rank,
        cotacao, vol_med_2m, pl, pvp, div_yield, lpa, "30_dias", "12_meses", marg_liquida, data_execucao
    FROM
        vw_ranking_magic_formula
    ORDER BY
        magic_formula_rank ASC;
    """
    df = pd.read_sql(query, cnxn)
    cnxn.close()
    
    # Salvar o DataFrame em um arquivo CSV
    # O nome do arquivo será 'fundamentus_data.csv'
    df.to_csv(caminho_arquivo_exportar, index=False, encoding='utf-8')
    print("Dados exportados para 'fundamentus_data.csv' com sucesso!")

except Exception as e:
    print(f"Erro ao exportar dados para CSV: {e}")
