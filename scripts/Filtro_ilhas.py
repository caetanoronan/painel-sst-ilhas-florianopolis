import pandas as pd
import json
import numpy as np

# 1. Caminhos absolutos dos arquivos
caminho_csv = r"C:\Users\caetanoronan\OneDrive - UFSC\Área de Trabalho\Urbanização_Floripa\Temperatura_ilhas\sst_pontos_ilhas_otimizado.csv"
caminho_json = r"C:\Users\caetanoronan\OneDrive - UFSC\Área de Trabalho\Urbanização_Floripa\Temperatura_ilhas\dados_dashboard.json"

# 2. Carregar os dados
df = pd.read_csv(caminho_csv)

# 3. Limpar dados inválidos e garantir formato de data
df = df[df['sst'] != -9999.0].copy()
df['data'] = pd.to_datetime(df['data'])
df['ano'] = df['data'].dt.year
df['mes'] = df['data'].dt.month

# 4. Estruturar o dicionário para o JavaScript
dashboard_data = {}

for ilha in df['local'].unique():
    df_ilha = df[df['local'] == ilha].sort_values('data')
    
    # Médias anuais (para gráficos de tendência climática)
    tendencia_anual = df_ilha.groupby('ano')['sst'].mean().reset_index()
    
    # Sazonalidade (médias mensais históricas)
    sazonalidade = df_ilha.groupby('mes')['sst'].mean().reset_index()
    
    dashboard_data[ilha] = {
        # Série Temporal Completa
        "datas": df_ilha['data'].dt.strftime('%Y-%m-%d').tolist(),
        "sst": np.round(df_ilha['sst'].values, 2).tolist(),
        
        # Tendências
        "anos": tendencia_anual['ano'].tolist(),
        "sst_anual": np.round(tendencia_anual['sst'].values, 2).tolist(),
        
        # Climatologia Mensal
        "meses": sazonalidade['mes'].tolist(),
        "sst_mensal": np.round(sazonalidade['sst'].values, 2).tolist()
    }

# 5. Salvar o resultado
with open(caminho_json, 'w', encoding='utf-8') as f:
    json.dump(dashboard_data, f, ensure_ascii=False, indent=2)

print(f"✅ Sucesso! O arquivo 'dados_dashboard.json' foi salvo em:\n{caminho_json}")