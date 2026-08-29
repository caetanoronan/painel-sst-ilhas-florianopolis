from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import linregress


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "dados" / "sst_pontos_ilhas_otimizado.csv"
HTML_PATH = ROOT / "dashboard_sst_ilhas_1.html"

MONTHS = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}

NAME_FIX = {
    "Reserva Biol�gica do Arvoredo": "Reserva Biológica do Arvoredo",
    "Reserva BiolÃ³gica do Arvoredo": "Reserva Biológica do Arvoredo",
    "Ilha Tr�s Irm�s (Irm� de Fora)": "Ilha Três Irmãs (Irmã de Fora)",
    "Ilha TrÃªs IrmÃ£s (IrmÃ£ de Fora)": "Ilha Três Irmãs (Irmã de Fora)",
}


def records(frame: pd.DataFrame) -> list[dict]:
    clean = frame.replace({np.nan: None})
    return json.loads(clean.to_json(orient="records", force_ascii=False))


def build_payload() -> dict:
    raw = pd.read_csv(CSV_PATH, parse_dates=["data"])
    raw["local"] = raw["local"].replace(NAME_FIX)
    raw["sst"] = pd.to_numeric(raw["sst"], errors="coerce")
    raw.loc[raw["sst"].eq(-9999), "sst"] = np.nan
    raw["year"] = raw["data"].dt.year
    raw["month"] = raw["data"].dt.month
    valid = raw.dropna(subset=["sst"]).copy()

    islands = sorted(raw["local"].unique())
    per_island = {}
    summary = []
    for island in islands:
        raw_i = raw[raw["local"].eq(island)].copy()
        valid_i = valid[valid["local"].eq(island)].copy()
        annual = (
            valid_i.groupby("year", as_index=False)
            .agg(sst=("sst", "mean"), n=("sst", "size"))
            .sort_values("year")
        )
        seasonal = (
            valid_i.groupby("month", as_index=False)
            .agg(sst=("sst", "mean"), n=("sst", "size"))
            .sort_values("month")
        )
        seasonal["mes"] = seasonal["month"].map(MONTHS)
        reg = linregress(annual["year"], annual["sst"]) if len(annual) > 1 else None
        stats = {
            "lat": round(float(raw_i["lat"].iloc[0]), 6),
            "lon": round(float(raw_i["lon"].iloc[0]), 6),
            "total": int(len(raw_i)),
            "validos": int(len(valid_i)),
            "ausentes": int(raw_i["sst"].isna().sum()),
            "cobertura": round(float(len(valid_i) / len(raw_i) * 100), 2),
            "media": round(float(valid_i["sst"].mean()), 2),
            "min": round(float(valid_i["sst"].min()), 2),
            "max": round(float(valid_i["sst"].max()), 2),
            "tendencia": round(float(reg.slope * 10), 3) if reg else None,
            "p": round(float(reg.pvalue), 5) if reg else None,
            "r2": round(float(reg.rvalue**2), 4) if reg else None,
        }
        per_island[island] = {
            "stats": stats,
            "annual": records(annual.round(4)),
            "seasonal": records(seasonal[["month", "mes", "sst", "n"]].round(4)),
        }
        summary.append({"local": island, **stats})

    annual_all = valid.groupby("year", as_index=False).agg(sst=("sst", "mean"))
    reg_all = linregress(annual_all["year"], annual_all["sst"])
    seasonal_all = valid.groupby("month")["sst"].mean()
    return {
        "meta": {
            "periodo_inicio": raw["data"].min().strftime("%Y-%m-%d"),
            "periodo_fim": raw["data"].max().strftime("%Y-%m-%d"),
            "periodo": f"{int(raw['year'].min())}-{int(raw['year'].max())}",
            "locais": len(islands),
            "registros": int(len(raw)),
            "validos": int(len(valid)),
            "ausentes": int(raw["sst"].isna().sum()),
            "cobertura": round(float(len(valid) / len(raw) * 100), 2),
            "media": round(float(valid["sst"].mean()), 2),
            "tendencia_anual": round(float(reg_all.slope * 10), 3),
            "p_anual": round(float(reg_all.pvalue), 5),
            "r2_anual": round(float(reg_all.rvalue**2), 4),
            "mes_frio": MONTHS[int(seasonal_all.idxmin())],
            "sst_mes_frio": round(float(seasonal_all.min()), 2),
            "mes_quente": MONTHS[int(seasonal_all.idxmax())],
            "sst_mes_quente": round(float(seasonal_all.max()), 2),
            "default": max(summary, key=lambda item: item["validos"])["local"],
        },
        "summary": summary,
        "per_island": per_island,
    }


def write_html(payload: dict) -> None:
    data = json.dumps(payload, ensure_ascii=False)
    options = "\n".join(
        f'<option value="{item["local"]}">{item["local"]}</option>' for item in payload["summary"]
    )
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard simples de SST - Ilhas de Florianópolis</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.heat/dist/leaflet-heat.js"></script>
<style>
* {{ box-sizing: border-box; }}
:root {{
  --bg: #f6f2ec;
  --panel: #ffffff;
  --ink: #10231f;
  --muted: #56665f;
  --grid: #ded8cf;
  --border: #d8cec2;
  --control: #fbf8f2;
  --shadow: rgba(72, 58, 44, .10);
  --teal: #2f8077;
  --hero-bg: linear-gradient(135deg, #c8eee8 0%, #c7dcf5 55%, #e7d8f0 100%);
  --metric-a: linear-gradient(135deg, #d8f3ef 0%, #edf8f6 100%);
  --metric-b: linear-gradient(135deg, #d9e9fb 0%, #f0f6ff 100%);
  --metric-c: linear-gradient(135deg, #d7f0fa 0%, #eefaff 100%);
  --metric-d: linear-gradient(135deg, #dff3e3 0%, #f2fbf4 100%);
  --metric-e: linear-gradient(135deg, #e7def7 0%, #f8f3ff 100%);
}}
body[data-theme="dark"] {{
  --bg: #121817;
  --panel: #1b2422;
  --ink: #eef7f3;
  --muted: #b6c6bf;
  --grid: #34423d;
  --border: #3d4d47;
  --control: #22302c;
  --shadow: rgba(0, 0, 0, .34);
  --teal: #84d8cc;
  --hero-bg: linear-gradient(135deg, #183a38 0%, #1b3552 58%, #2d2742 100%);
  --metric-a: linear-gradient(135deg, #1d3d3a 0%, #1b2c2a 100%);
  --metric-b: linear-gradient(135deg, #20344d 0%, #1b2530 100%);
  --metric-c: linear-gradient(135deg, #1c3b48 0%, #1a2a31 100%);
  --metric-d: linear-gradient(135deg, #213c2a 0%, #1b2a20 100%);
  --metric-e: linear-gradient(135deg, #302a49 0%, #252033 100%);
}}
body {{ margin: 0; font-family: Arial, sans-serif; background: var(--bg); color: var(--ink); }}
main {{ max-width: 1460px; margin: 0 auto; padding: 30px; }}
header {{ display: flex; justify-content: space-between; gap: 24px; align-items: end; margin-bottom: 18px; background: var(--hero-bg); border: 1px solid var(--border); border-radius: 18px; padding: 28px; box-shadow: 0 10px 28px var(--shadow); }}
h1 {{ margin: 0; font-size: clamp(32px, 4vw, 56px); line-height: 1.05; letter-spacing: 0; }}
.lead {{ margin: 12px 0 0; color: var(--muted); font-size: 20px; line-height: 1.45; max-width: 980px; }}
.header-actions {{ display: flex; gap: 12px; align-items: center; flex-wrap: wrap; justify-content: flex-end; }}
button, select, .link-button {{ font: inherit; border: 1px solid var(--border); background: var(--panel); color: var(--ink); border-radius: 999px; cursor: pointer; font-weight: 700; padding: 13px 18px; text-decoration: none; }}
.metrics {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 16px; }}
.metric {{ min-height: 148px; padding: 18px; border: 1px solid var(--border); border-radius: 10px; box-shadow: 0 10px 28px var(--shadow); }}
.metric:nth-child(5n+1) {{ background: var(--metric-a); }}
.metric:nth-child(5n+2) {{ background: var(--metric-b); }}
.metric:nth-child(5n+3) {{ background: var(--metric-c); }}
.metric:nth-child(5n+4) {{ background: var(--metric-d); }}
.metric:nth-child(5n+5) {{ background: var(--metric-e); }}
.metric span {{ display: block; color: var(--muted); font-size: 15px; margin-bottom: 8px; }}
.metric strong {{ display: block; font-size: 27px; line-height: 1.12; }}
.metric small {{ display: block; color: var(--muted); font-size: 14px; line-height: 1.35; margin-top: 10px; }}
.tabs {{ display: grid; gap: 12px; }}
.tab-list {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; }}
.tab-button {{ min-height: 46px; padding: 10px 12px; font-size: 15px; }}
.tab-button.active {{ background: var(--teal); color: #fff; border-color: var(--teal); }}
body[data-theme="dark"] .tab-button.active {{ color: #10231f; }}
.tab-panel {{ display: none; }}
.tab-panel.active {{ display: block; }}
.panel {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; box-shadow: 0 10px 28px var(--shadow); overflow: hidden; }}
.panel-head {{ margin: 20px 22px 0; padding: 18px; background: rgba(242, 235, 140, .28); border: 1px solid rgba(166, 153, 73, .18); border-radius: 10px; }}
.panel-title {{ margin: 0; font-size: 31px; line-height: 1.12; letter-spacing: 0; }}
.panel-note {{ margin: 9px 0 0; color: var(--muted); line-height: 1.45; font-size: 18px; }}
.plot-wrap {{ margin: 18px 22px 22px; padding: 16px; background: rgba(242, 235, 140, .22); border: 1px solid rgba(166, 153, 73, .16); border-radius: 10px; }}
.info-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
.info-card {{ padding: 20px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); color: var(--muted); box-shadow: 0 8px 22px var(--shadow); }}
.info-card:nth-child(5n+1) {{ background: var(--metric-a); }}
.info-card:nth-child(5n+2) {{ background: var(--metric-b); }}
.info-card:nth-child(5n+3) {{ background: var(--metric-c); }}
.info-card:nth-child(5n+4) {{ background: var(--metric-d); }}
.info-card h2, .info-card h3 {{ margin: 0 0 10px; color: var(--ink); line-height: 1.18; }}
.info-card p, .info-card li {{ font-size: 16px; line-height: 1.48; }}
.info-card ul {{ margin: 0; padding-left: 20px; }}
.wide {{ grid-column: 1 / -1; }}
.formula-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }}
.formula {{ padding: 14px; border: 1px solid var(--border); border-radius: 8px; background: var(--control); }}
.formula strong {{ display: block; margin-bottom: 8px; color: var(--ink); }}
.formula code {{ color: var(--ink); white-space: normal; }}
#map {{ width: 100%; min-height: 640px; border-radius: 10px; }}
.chart {{ width: 100%; min-height: 620px; }}
.map-shell {{ position: relative; }}
.map-credit {{ margin-top: 10px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--control); color: var(--muted); font-size: 13px; }}
.heat-legend {{ position: absolute; right: 14px; bottom: 28px; z-index: 500; width: 210px; padding: 10px; border-radius: 8px; background: rgba(255,255,255,.92); color: #10231f; border: 1px solid rgba(16, 35, 31, .16); font-size: 13px; font-weight: 700; box-shadow: 0 8px 20px rgba(0,0,0,.12); }}
.heat-bar {{ height: 12px; margin: 8px 0; border-radius: 999px; background: linear-gradient(90deg, #1f5fbf, #00856f, #e59b21, #c92832); }}
.heat-labels {{ display: flex; justify-content: space-between; font-weight: 700; }}
.footnote, .footer {{ margin-top: 18px; color: var(--muted); font-size: 15px; line-height: 1.5; }}
.footer {{ padding: 20px; background: var(--control); border: 1px solid var(--border); border-radius: 12px; }}
a {{ color: var(--teal); font-weight: 700; }}
@media (max-width: 980px) {{
  main {{ padding: 16px; }}
  header {{ flex-direction: column; align-items: stretch; }}
  .header-actions, button, select, .link-button {{ width: 100%; }}
  .metrics, .info-grid, .formula-grid, .tab-list {{ grid-template-columns: 1fr; }}
  #map, .chart {{ min-height: 520px; }}
}}
</style>
</head>
<body>
<main>
  <header>
    <div>
      <h1>Dashboard simples de SST das Ilhas</h1>
      <p class="lead">Versão compacta para consulta rápida das séries anuais, sazonalidade e mapa de calor das {payload["meta"]["locais"]} ilhas costeiras de Florianópolis.</p>
    </div>
    <div class="header-actions">
      <select id="island-select" aria-label="Selecionar ilha">{options}</select>
      <a class="link-button" href="dashboard/painel_sst_florianopolis_plotly.html">Dashboard completo</a>
      <a class="link-button" href="webmap/webmap_sst_florianopolis.html">Mapa completo</a>
      <button id="theme-toggle" type="button">Modo escuro</button>
    </div>
  </header>

  <section class="metrics" id="metrics"></section>

  <section class="tabs" aria-label="Visualizações ambientais">
    <div class="tab-list" role="tablist">
      <button class="tab-button active" type="button" role="tab" aria-selected="true" data-tab="intro">Introdução</button>
      <button class="tab-button" type="button" role="tab" aria-selected="false" data-tab="metodologia">Metodologia</button>
      <button class="tab-button" type="button" role="tab" aria-selected="false" data-tab="glossario">Glossário</button>
      <button class="tab-button" type="button" role="tab" aria-selected="false" data-tab="webmap">Mapa de calor</button>
      <button class="tab-button" type="button" role="tab" aria-selected="false" data-tab="anual">SST anual</button>
      <button class="tab-button" type="button" role="tab" aria-selected="false" data-tab="sazonal">Sazonalidade</button>
    </div>

    <div id="intro" class="tab-panel active" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Introdução</h2>
          <p class="panel-note">Leitura rápida da série MODIS-Aqua L3SMI para ilhas costeiras de Florianópolis, com foco em diferenças espaciais, sazonalidade e tendência térmica.</p>
        </div>
        <div class="plot-wrap">
          <div class="info-grid">
            <article class="info-card"><h2>Base de trabalho</h2><p>O painel usa `dados/sst_pontos_ilhas_otimizado.csv`, com {payload["meta"]["registros"]:,} registros totais e {payload["meta"]["validos"]:,} valores válidos de SST entre {payload["meta"]["periodo_inicio"]} e {payload["meta"]["periodo_fim"]}.</p></article>
            <article class="info-card"><h3>Resultado geral</h3><p>A SST média geral foi {payload["meta"]["media"]:.2f} °C, com tendência anual de {payload["meta"]["tendencia_anual"]:+.2f} °C por década, p = {payload["meta"]["p_anual"]:.5f} e R² = {payload["meta"]["r2_anual"]:.4f}.</p></article>
            <article class="info-card"><h3>Ciclo sazonal</h3><p>O mês mais quente da climatologia foi {payload["meta"]["mes_quente"]}, com {payload["meta"]["sst_mes_quente"]:.2f} °C. O mês mais frio foi {payload["meta"]["mes_frio"]}, com {payload["meta"]["sst_mes_frio"]:.2f} °C.</p></article>
          </div>
        </div>
      </div>
    </div>

    <div id="metodologia" class="tab-panel" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Metodologia</h2>
          <p class="panel-note">Os cálculos deste dashboard são derivados diretamente do CSV consolidado e seguem o mesmo procedimento documentado no README.</p>
        </div>
        <div class="plot-wrap">
          <div class="info-grid">
            <article class="info-card wide">
              <h2>Passo a passo</h2>
              <p>Primeiro, `sst = -9999` é tratado como ausência de dado. Depois, os registros válidos são agrupados por ilha, ano e mês. Por fim, aplica-se regressão linear simples para estimar a tendência anual por década.</p>
              <div class="formula-grid">
                <div class="formula"><strong>Cobertura</strong><code>Cobertura (%) = (N_validos / N_total) * 100</code></div>
                <div class="formula"><strong>Média</strong><code>SST_media = soma(SST_i) / n</code></div>
                <div class="formula"><strong>Climatologia mensal</strong><code>SST_clim(m) = media(SST no mês m em todos os anos)</code></div>
                <div class="formula"><strong>Tendência anual</strong><code>SST = a + b * ano; tendência = b * 10</code></div>
              </div>
            </article>
          </div>
        </div>
      </div>
    </div>

    <div id="glossario" class="tab-panel" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Glossário</h2>
          <p class="panel-note">Termos essenciais para leitura física e ecológica do painel.</p>
        </div>
        <div class="plot-wrap">
          <div class="info-grid">
            <article class="info-card"><h3>SST</h3><p>Temperatura da Superfície do Mar, estimada para a camada superficial oceânica e expressa em °C.</p></article>
            <article class="info-card"><h3>Cobertura válida</h3><p>Percentual de registros com temperatura disponível após remoção dos valores sentinela `-9999`.</p></article>
            <article class="info-card"><h3>Tendência</h3><p>Inclinação da regressão linear ao longo do tempo, convertida para °C por década para facilitar a interpretação.</p></article>
          </div>
        </div>
      </div>
    </div>

    <div id="webmap" class="tab-panel" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Mapa de calor das ilhas</h2>
          <p class="panel-note">A camada térmica usa a SST média por ilha. O ponto selecionado no filtro ganha destaque e centralização.</p>
        </div>
        <div class="plot-wrap">
          <div class="map-shell">
            <div id="map"></div>
            <div class="heat-legend"><span>SST média</span><div class="heat-bar"></div><div class="heat-labels"><span>menor</span><span>maior</span></div></div>
            <div class="map-credit">Fonte: Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI. Base: sst_pontos_ilhas_otimizado.csv.</div>
          </div>
        </div>
      </div>
    </div>

    <div id="anual" class="tab-panel" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">SST média anual</h2>
          <p class="panel-note">A linha mostra a média anual da ilha selecionada; a linha tracejada mostra a tendência linear estimada.</p>
        </div>
        <div class="plot-wrap"><div id="annualChart" class="chart"></div></div>
      </div>
    </div>

    <div id="sazonal" class="tab-panel" role="tabpanel">
      <div class="panel">
        <div class="panel-head">
          <h2 class="panel-title">Climatologia sazonal</h2>
          <p class="panel-note">Média histórica por mês, útil para observar o ciclo anual de aquecimento e resfriamento.</p>
        </div>
        <div class="plot-wrap"><div id="seasonalChart" class="chart"></div></div>
      </div>
    </div>
  </section>

  <p class="footnote">Checklist técnico: base atualizada, nomes corrigidos, abas conferidas, mapa de calor aplicado, links para produtos completos e metodologia adicionados.</p>
  <footer class="footer"><strong>Autoria:</strong> Caetano Ronan - UFSC, Pós-Graduação em Oceanografia. Produto estático com HTML, CSS, Leaflet, Leaflet.heat, Plotly e Python.</footer>
</main>

<script>
const DATA = {data};
const fmt = new Intl.NumberFormat('pt-BR', {{ maximumFractionDigits: 2 }});
const state = {{
  theme: localStorage.getItem('sst-ilhas-simple-theme') || 'light',
  currentIsland: DATA.meta.default,
}};
let map;
let heatLayer;
const markers = new Map();

function cssVar(name) {{ return getComputedStyle(document.body).getPropertyValue(name).trim(); }}
function islandData() {{ return DATA.per_island[state.currentIsland]; }}
function signed(value) {{ return `${{Number(value) >= 0 ? '+' : ''}}${{fmt.format(value)}}`; }}

function updateMetrics() {{
  const stats = islandData().stats;
  document.getElementById('metrics').innerHTML = [
    ['SST média', `${{fmt.format(stats.media)}} °C`, `${{state.currentIsland}} no período ${{DATA.meta.periodo}}.`],
    ['Faixa observada', `${{fmt.format(stats.min)}} a ${{fmt.format(stats.max)}} °C`, 'Mínimo e máximo dos registros válidos.'],
    ['Cobertura válida', `${{fmt.format(stats.cobertura)}}%`, `${{stats.validos.toLocaleString('pt-BR')}} de ${{stats.total.toLocaleString('pt-BR')}} registros.`],
    ['Tendência anual', `${{signed(stats.tendencia)}} °C/déc.`, `p = ${{stats.p}}; R² = ${{stats.r2}}.`],
    ['Coordenadas', `${{Math.abs(stats.lat).toFixed(3)}}°S`, `${{Math.abs(stats.lon).toFixed(3)}}°O.`],
  ].map(([label, value, sub]) => `<div class="metric"><span>${{label}}</span><strong>${{value}}</strong><small>${{sub}}</small></div>`).join('');
}}

function plotLayout(title, extra = {{}}) {{
  return {{
    title: {{ text: title, x: 0, font: {{ size: 22 }} }},
    margin: {{ l: 68, r: 24, t: 70, b: 68 }},
    paper_bgcolor: cssVar('--panel'),
    plot_bgcolor: cssVar('--panel'),
    font: {{ family: 'Arial, sans-serif', color: cssVar('--ink') }},
    xaxis: {{ gridcolor: cssVar('--grid') }},
    yaxis: {{ gridcolor: cssVar('--grid') }},
    ...extra,
  }};
}}

function drawAnnual() {{
  const rows = islandData().annual;
  const years = rows.map(d => d.year);
  const values = rows.map(d => d.sst);
  const n = years.length;
  const xMean = years.reduce((a,b) => a+b, 0) / n;
  const yMean = values.reduce((a,b) => a+b, 0) / n;
  const slope = years.reduce((acc, x, i) => acc + (x - xMean) * (values[i] - yMean), 0) / years.reduce((acc, x) => acc + (x - xMean) ** 2, 0);
  const intercept = yMean - slope * xMean;
  const trend = years.map(x => intercept + slope * x);
  Plotly.react('annualChart', [
    {{ type: 'scatter', mode: 'lines+markers', name: state.currentIsland, x: years, y: values, line: {{ color: '#2f8077', width: 4 }}, marker: {{ size: 9, color: '#e59b21' }}, hovertemplate: '<b>%{{x}}</b><br>SST: %{{y:.2f}} °C<extra></extra>' }},
    {{ type: 'scatter', mode: 'lines', name: 'Tendência', x: years, y: trend, line: {{ color: '#c92832', width: 3, dash: 'dash' }}, hovertemplate: '<b>%{{x}}</b><br>Tendência: %{{y:.2f}} °C<extra></extra>' }},
  ], plotLayout(`SST média anual - ${{state.currentIsland}}`, {{ yaxis: {{ title: 'SST (°C)', gridcolor: cssVar('--grid') }}, xaxis: {{ title: 'Ano', gridcolor: cssVar('--grid') }}, legend: {{ orientation: 'h', y: -0.18 }} }}), {{ responsive: true, displaylogo: false }});
}}

function drawSeasonal() {{
  const rows = islandData().seasonal;
  Plotly.react('seasonalChart', [{{
    type: 'bar',
    x: rows.map(d => d.mes),
    y: rows.map(d => d.sst),
    marker: {{ color: rows.map(d => d.sst), colorscale: [[0, '#1f5fbf'], [.45, '#00856f'], [.75, '#e59b21'], [1, '#c92832']], line: {{ color: '#fff', width: 1 }} }},
    customdata: rows.map(d => d.n),
    hovertemplate: '<b>%{{x}}</b><br>SST: %{{y:.2f}} °C<br>Observações: %{{customdata}}<extra></extra>',
  }}], plotLayout(`Climatologia mensal - ${{state.currentIsland}}`, {{ yaxis: {{ title: 'SST (°C)', gridcolor: cssVar('--grid') }}, xaxis: {{ title: 'Mês', gridcolor: cssVar('--grid') }} }}), {{ responsive: true, displaylogo: false }});
}}

function heatPoints() {{
  const values = DATA.summary.map(d => d.media);
  const min = Math.min(...values);
  const max = Math.max(...values);
  return DATA.summary.map(d => [d.lat, d.lon, (d.media - min) / (max - min || 1) + 0.2]);
}}

function initMap() {{
  map = L.map('map', {{ minZoom: 8, maxZoom: 13 }}).setView([-27.61, -48.45], 9);
  L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{ maxZoom: 19, attribution: '&copy; OpenStreetMap' }}).addTo(map);
  heatLayer = L.heatLayer(heatPoints(), {{
    radius: 48,
    blur: 34,
    maxZoom: 12,
    gradient: {{ 0.0: '#1f5fbf', 0.45: '#00856f', 0.75: '#e59b21', 1.0: '#c92832' }},
  }}).addTo(map);
  DATA.summary.forEach(item => {{
    const marker = L.circleMarker([item.lat, item.lon], {{
      radius: item.local === state.currentIsland ? 12 : 8,
      color: item.local === state.currentIsland ? '#000000' : '#10231f',
      weight: item.local === state.currentIsland ? 4 : 2,
      fillColor: '#ffffff',
      fillOpacity: .92,
    }}).bindPopup(`<b>${{item.local}}</b><br>SST média: ${{fmt.format(item.media)}} °C<br>Cobertura: ${{fmt.format(item.cobertura)}}%`).addTo(map);
    marker.on('click', () => {{
      state.currentIsland = item.local;
      document.getElementById('island-select').value = item.local;
      render();
    }});
    markers.set(item.local, marker);
  }});
}}

function updateMapSelection() {{
  const item = DATA.summary.find(d => d.local === state.currentIsland);
  markers.forEach((marker, local) => {{
    const active = local === state.currentIsland;
    marker.setStyle({{ radius: active ? 12 : 8, color: active ? '#000000' : '#10231f', weight: active ? 4 : 2 }});
  }});
  if (map && item) map.setView([item.lat, item.lon], 10);
}}

function applyTheme(theme) {{
  state.theme = theme;
  document.body.dataset.theme = theme;
  document.getElementById('theme-toggle').textContent = theme === 'dark' ? 'Modo claro' : 'Modo escuro';
  localStorage.setItem('sst-ilhas-simple-theme', theme);
  window.setTimeout(() => {{ drawAnnual(); drawSeasonal(); }}, 60);
}}

function render() {{
  updateMetrics();
  drawAnnual();
  drawSeasonal();
  updateMapSelection();
}}

document.getElementById('island-select').value = state.currentIsland;
document.getElementById('island-select').addEventListener('change', event => {{
  state.currentIsland = event.target.value;
  render();
}});
document.getElementById('theme-toggle').addEventListener('click', () => applyTheme(state.theme === 'dark' ? 'light' : 'dark'));
document.querySelectorAll('.tab-button').forEach(button => {{
  button.addEventListener('click', () => {{
    document.querySelectorAll('.tab-button').forEach(item => {{
      const active = item === button;
      item.classList.toggle('active', active);
      item.setAttribute('aria-selected', active ? 'true' : 'false');
    }});
    document.querySelectorAll('.tab-panel').forEach(panel => panel.classList.toggle('active', panel.id === button.dataset.tab));
    window.setTimeout(() => {{ if (map) map.invalidateSize(); Plotly.Plots.resize('annualChart'); Plotly.Plots.resize('seasonalChart'); }}, 80);
  }});
}});

initMap();
applyTheme(state.theme);
render();
</script>
</body>
</html>
"""
    html = html.replace("59,059", "59.059").replace("28,682", "28.682")
    HTML_PATH.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    write_html(build_payload())
    print(HTML_PATH)
