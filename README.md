# Painel SST das Ilhas de Florianópolis

Repositório local para organizar, reproduzir e publicar os produtos de Temperatura da Superfície do Mar (SST) das ilhas costeiras de Florianópolis.

O projeto reúne a base consolidada em CSV, produtos HTML interativos, mapa de calor, script reprodutível em Python e documentação metodológica para conferência estatística.

## Produtos

- Dashboard completo: `dashboard/painel_sst_florianopolis_plotly.html`
- Dashboard simples: `dashboard_sst_ilhas_1.html`
- Mapa de calor: `webmap/webmap_sst_florianopolis.html`
- Base principal: `dados/sst_pontos_ilhas_otimizado.csv`
- Base JSON anterior preservada: `dados/dados_dashboard_legacy.json`
- Script gerador: `scripts/gerar_dashboard_sst_ilhas_florianopolis_plotly.py`
- Script gerador do dashboard simples: `scripts/gerar_dashboard_simples_sst_ilhas.py`
- Script original de filtragem: `scripts/Filtro_ilhas.py`
- Produtos anteriores preservados: `legacy/`

## Resumo dos dados

- Período: 2002-07-03 a 2025-11-30
- Ilhas analisadas: 7
- Registros totais: 59.059
- Registros válidos de SST: 28.682
- Registros inválidos ou ausentes: 30.377
- Cobertura válida geral: 48,56%
- SST média geral: 21,67 °C
- Tendência anual geral: +0,43 °C por década
- p-valor da tendência anual geral: 0,01404
- R² da tendência anual geral: 0,2445
- Mês climatologicamente mais quente: fevereiro, 25,26 °C
- Mês climatologicamente mais frio: julho, 17,92 °C

## Estatísticas por ilha

| Ilha | Latitude | Longitude | Registros válidos | SST média | SST mínima | SST máxima |
|---|---:|---:|---:|---:|---:|---:|
| Reserva Biológica do Arvoredo | -27.271903 | -48.374590 | 4.134 | 22,39 °C | 13,34 °C | 30,48 °C |
| Ilha das Aranhas | -27.481945 | -48.360200 | 4.096 | 22,05 °C | 13,53 °C | 29,21 °C |
| Ilha do Xavier | -27.607156 | -48.387684 | 4.084 | 21,70 °C | 12,75 °C | 28,87 °C |
| Ilha do Campeche | -27.689537 | -48.464781 | 4.034 | 21,53 °C | 13,10 °C | 32,68 °C |
| Ilha dos Moleques do Sul | -27.839051 | -48.428131 | 4.171 | 21,47 °C | 12,40 °C | 29,46 °C |
| Ilha Três Irmãs (Irmã de Fora) | -27.846138 | -48.506116 | 4.131 | 21,33 °C | 12,84 °C | 29,15 °C |
| Ilha do Coral | -27.942707 | -48.538180 | 4.032 | 21,23 °C | 12,64 °C | 29,22 °C |

## Estrutura da base

O arquivo `dados/sst_pontos_ilhas_otimizado.csv` contém:

- `system:index`: identificador do registro exportado.
- `data`: data da imagem MODIS-Aqua.
- `image_id`: identificador da imagem.
- `lat`: latitude do ponto de amostragem.
- `local`: nome da ilha.
- `lon`: longitude do ponto de amostragem.
- `pixels_validos`: número de pixels válidos dentro do buffer.
- `sst`: temperatura da superfície do mar em °C.
- `.geo`: geometria do ponto em GeoJSON.

Valores `sst = -9999` representam ausência de dado e são removidos das estatísticas de temperatura.

## Organização das pastas

```text
repositorio_sst_ilhas_florianopolis/
├── index.html
├── README.md
├── dashboard_sst_ilhas_1.html
├── assets/
│   └── marine-sst-cover.png
├── dashboard/
│   └── painel_sst_florianopolis_plotly.html
├── dados/
│   ├── sst_pontos_ilhas_otimizado.csv
│   └── dados_dashboard_legacy.json
├── legacy/
│   ├── dashboard_sst_ilhas.html
│   ├── dashboard_sst_ilhas_1.html
│   ├── grafico_sst_florianopolis.png
│   └── webmap_sst_florianopolis.png
├── scripts/
│   ├── Filtro_ilhas.py
│   ├── gerar_dashboard_sst_ilhas_florianopolis_plotly.py
│   └── gerar_dashboard_simples_sst_ilhas.py
└── webmap/
    └── webmap_sst_florianopolis.html
```

## Passo a passo estatístico

### 1. Leitura e padronização

O CSV é lido com `pandas.read_csv`, convertendo `data` para data calendário:

```python
raw = pd.read_csv(CSV_PATH, parse_dates=["data"])
```

Os nomes com problemas de codificação são corrigidos por substituição direta:

```python
raw["local"] = raw["local"].replace(NAME_FIX)
```

### 2. Tratamento de ausência de dado

O valor sentinela `-9999` é convertido para `NaN`:

```python
raw.loc[raw["sst"].eq(-9999), "sst"] = np.nan
valid = raw.dropna(subset=["sst"]).copy()
```

Matematicamente:

```text
SST_i = NaN, se SST_i = -9999
SST_i = SST_i, caso contrário
```

### 3. Cobertura válida

Para cada ilha e para a base geral, a cobertura é:

```text
Cobertura (%) = (N_validos / N_total) * 100
```

Onde:

- `N_validos` é o número de registros com SST válida.
- `N_total` é o número total de registros disponíveis para a ilha ou conjunto.

### 4. Média, mínimo e máximo

Para cada ilha:

```text
SST_media = (1 / n) * soma(SST_i)
SST_min = min(SST_i)
SST_max = max(SST_i)
```

Onde `n` considera somente registros válidos.

### 5. Agregação mensal

A série mensal é calculada agrupando por `ano-mês`:

```text
SST_mensal(y,m) = (1 / n_y,m) * soma(SST_i)
```

Onde `n_y,m` é o número de observações válidas no mês `m` do ano `y`.

### 6. Média móvel de 12 meses

Para suavizar a variabilidade mensal:

```text
MM12_t = media(SST_mensal[t-5], ..., SST_mensal[t+6])
```

No script, a janela é centralizada, com mínimo de 6 meses válidos:

```python
monthly["media_movel_12m"] = (
    monthly["sst_media"]
    .rolling(12, min_periods=6, center=True)
    .mean()
)
```

### 7. Média anual

Para cada ano:

```text
SST_anual(y) = (1 / n_y) * soma(SST_i)
```

Também são calculados mínimo, máximo e número de observações válidas por ano.

### 8. Climatologia mensal

A climatologia mensal histórica usa todos os anos disponíveis:

```text
SST_clim(m) = (1 / n_m) * soma(SST_i para todos os anos no mês m)
```

Isso permite comparar a sazonalidade média de janeiro a dezembro.

### 9. Regressão linear

A tendência é estimada por regressão linear simples:

```text
y = a + b*x + erro
```

Onde:

- `y` é a SST.
- `x` é o tempo.
- `a` é o intercepto.
- `b` é o coeficiente angular da tendência.

Coeficiente angular:

```text
b = soma((x_i - media(x)) * (y_i - media(y))) / soma((x_i - media(x))^2)
```

Intercepto:

```text
a = media(y) - b * media(x)
```

### 10. Tendência por década

Para a regressão diária, o tempo é convertido para ordinal de data. A tendência por década é:

```text
Tendencia_diaria_decada = b_diario * 3652,5
```

Para a regressão anual:

```text
Tendencia_anual_decada = b_anual * 10
```

### 11. Coeficiente de determinação

O R² mostra a fração da variação explicada pela regressão linear:

```text
R² = r²
```

Onde `r` é o coeficiente de correlação linear retornado pela regressão.

### 12. p-valor

O p-valor testa a hipótese nula de coeficiente angular igual a zero:

```text
H0: b = 0
H1: b diferente de 0
```

Valores menores indicam maior evidência estatística de tendência linear diferente de zero, sempre considerando as limitações de autocorrelação temporal, sazonalidade e lacunas da série.

## Como executar

Abra um terminal na pasta do repositório:

```powershell
cd "C:\Users\caetanoronan\OneDrive - UFSC\Área de Trabalho\Urbanização_Floripa\repositorio_sst_ilhas_florianopolis"
```

Execute o script:

```powershell
python scripts\gerar_dashboard_sst_ilhas_florianopolis_plotly.py
```

O comando recria:

```text
dashboard/painel_sst_florianopolis_plotly.html
webmap/webmap_sst_florianopolis.html
```

Para recriar o dashboard simples:

```powershell
python scripts\gerar_dashboard_simples_sst_ilhas.py
```

O comando recria:

```text
dashboard_sst_ilhas_1.html
```

## Dependências

O script usa:

```text
pandas
numpy
scipy
```

O dashboard e o mapa usam Plotly via CDN:

```html
https://cdn.plot.ly/plotly-2.35.2.min.js
```

## Como visualizar

Os produtos são arquivos HTML estáticos. Basta abrir:

```text
index.html
dashboard/painel_sst_florianopolis_plotly.html
webmap/webmap_sst_florianopolis.html
```

Para publicação no GitHub Pages, envie a pasta do repositório para o GitHub e configure Pages para servir a partir da branch principal.

## Fonte e autoria

Autoria: Caetano Ronan, UFSC, Pós-Graduação em Oceanografia.

Fonte de dados: Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI, banda SST.

Referência de apoio: Chin, T. M., Vazquez-Cuervo, J., & Armstrong, E. M. (2017). *A multi-scale high-resolution analysis of global sea surface temperature*. Remote Sensing of Environment. https://doi.org/10.1016/j.rse.2017.07.029
