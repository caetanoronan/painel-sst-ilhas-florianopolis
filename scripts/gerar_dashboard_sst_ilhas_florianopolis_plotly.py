from __future__ import annotations

import json
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import linregress


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "dados" / "sst_pontos_ilhas_otimizado.csv"
OUT = ROOT / "dashboard"
HTML_PATH = OUT / "painel_sst_florianopolis_plotly.html"
WEBMAP_OUT = ROOT / "webmap"
WEBMAP_PATH = WEBMAP_OUT / "webmap_sst_florianopolis.html"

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
    "Arma��o": "Armação",
    "Armaï¿½ï¿½o": "Armação",
    "Gravat�": "Gravatá",
    "Gravatï¿½": "Gravatá",
    "Ribeir�o da Ilha": "Ribeirão da Ilha",
    "Ribeirï¿½o da Ilha": "Ribeirão da Ilha",
    "Saco dos Lim�es": "Saco dos Limões",
    "Saco dos Limï¿½es": "Saco dos Limões",
    "Reserva Biol�gica do Arvoredo": "Reserva Biológica do Arvoredo",
    "Reserva BiolÃ³gica do Arvoredo": "Reserva Biológica do Arvoredo",
    "Ilha Tr�s Irm�s (Irm� de Fora)": "Ilha Três Irmãs (Irmã de Fora)",
    "Ilha TrÃªs IrmÃ£s (IrmÃ£ de Fora)": "Ilha Três Irmãs (Irmã de Fora)",
}


def as_records(frame: pd.DataFrame) -> list[dict]:
    clean = frame.replace({np.nan: None})
    return json.loads(clean.to_json(orient="records", force_ascii=False))


def clean_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = pd.read_csv(CSV_PATH, parse_dates=["data"])
    raw["local"] = raw["local"].replace(NAME_FIX)
    raw["sst"] = pd.to_numeric(raw["sst"], errors="coerce")
    raw.loc[raw["sst"].eq(-9999), "sst"] = np.nan
    raw["year"] = raw["data"].dt.year
    raw["month"] = raw["data"].dt.month
    raw["year_month"] = raw["data"].dt.to_period("M").astype(str)
    valid = raw.dropna(subset=["sst"]).copy()
    return raw, valid


def regression_stats(valid: pd.DataFrame, annual: pd.DataFrame) -> dict:
    daily = valid.copy()
    daily["ordinal"] = daily["data"].map(pd.Timestamp.toordinal)

    daily_reg = linregress(daily["ordinal"], daily["sst"]) if len(daily) > 1 else None
    annual_reg = linregress(annual["year"], annual["sst_media"]) if len(annual) > 1 else None

    return {
        "tendencia_diaria_decada": round(float(daily_reg.slope * 3652.5), 3) if daily_reg else None,
        "tendencia_diaria_p": round(float(daily_reg.pvalue), 5) if daily_reg else None,
        "tendencia_diaria_r2": round(float(daily_reg.rvalue**2), 4) if daily_reg else None,
        "tendencia_anual_decada": round(float(annual_reg.slope * 10), 3) if annual_reg else None,
        "tendencia_anual_p": round(float(annual_reg.pvalue), 5) if annual_reg else None,
        "tendencia_anual_r2": round(float(annual_reg.rvalue**2), 4) if annual_reg else None,
    }


def summarize_local(raw_local: pd.DataFrame, valid_local: pd.DataFrame) -> dict:
    monthly = (
        valid_local.groupby("year_month", as_index=False)
        .agg(sst_media=("sst", "mean"), n_observacoes=("sst", "size"))
        .sort_values("year_month")
    )
    monthly["date"] = pd.to_datetime(monthly["year_month"] + "-01")
    monthly["year"] = monthly["date"].dt.year
    monthly["month"] = monthly["date"].dt.month
    monthly["x"] = monthly["year"] + (monthly["month"] - 1) / 12
    monthly["media_movel_12m"] = monthly["sst_media"].rolling(12, min_periods=6, center=True).mean()

    annual = (
        valid_local.groupby("year", as_index=False)
        .agg(
            sst_media=("sst", "mean"),
            sst_min=("sst", "min"),
            sst_max=("sst", "max"),
            n_observacoes=("sst", "size"),
        )
        .sort_values("year")
    )
    if len(annual) > 1:
        slope, intercept = np.polyfit(annual["year"], annual["sst_media"], 1)
        annual["tendencia"] = slope * annual["year"] + intercept
    else:
        annual["tendencia"] = np.nan

    seasonal = (
        valid_local.groupby("month", as_index=False)
        .agg(sst_media=("sst", "mean"), n_observacoes=("sst", "size"))
        .sort_values("month")
    )
    seasonal["mes"] = seasonal["month"].map(MONTHS)

    coverage = (
        raw_local.assign(valido=raw_local["sst"].notna())
        .groupby("year", as_index=False)
        .agg(total=("sst", "size"), validos=("valido", "sum"))
        .sort_values("year")
    )
    coverage["cobertura_pct"] = coverage["validos"] / coverage["total"] * 100

    reg = regression_stats(valid_local, annual)
    return {
        "monthly": as_records(
            monthly[["year_month", "year", "month", "x", "sst_media", "media_movel_12m", "n_observacoes"]].round(4)
        ),
        "annual": as_records(
            annual[["year", "sst_media", "sst_min", "sst_max", "n_observacoes", "tendencia"]].round(4)
        ),
        "seasonal": as_records(seasonal[["month", "mes", "sst_media", "n_observacoes"]].round(4)),
        "coverage": as_records(coverage[["year", "total", "validos", "cobertura_pct"]].round(4)),
        "stats": {
            "registros": int(len(raw_local)),
            "validos": int(len(valid_local)),
            "ausentes": int(raw_local["sst"].isna().sum()),
            "cobertura_pct": round(float(len(valid_local) / len(raw_local) * 100), 2),
            "sst_media": round(float(valid_local["sst"].mean()), 2),
            "sst_min": round(float(valid_local["sst"].min()), 2),
            "sst_max": round(float(valid_local["sst"].max()), 2),
            "lat": round(float(raw_local["lat"].iloc[0]), 6),
            "lon": round(float(raw_local["lon"].iloc[0]), 6),
            **reg,
        },
    }


def build_payload() -> dict:
    raw, valid = clean_data()
    locals_sorted = sorted(raw["local"].unique())

    per_local = {
        local: summarize_local(raw[raw["local"].eq(local)].copy(), valid[valid["local"].eq(local)].copy())
        for local in locals_sorted
    }

    local_summary = []
    for local in locals_sorted:
        item = per_local[local]["stats"]
        local_summary.append(
            {
                "local": local,
                "lat": item["lat"],
                "lon": item["lon"],
                "sst_media": item["sst_media"],
                "sst_min": item["sst_min"],
                "sst_max": item["sst_max"],
                "validos": item["validos"],
                "total": item["registros"],
                "cobertura_pct": item["cobertura_pct"],
                "tendencia_diaria_decada": item["tendencia_diaria_decada"],
            }
        )

    default_local = max(local_summary, key=lambda item: item["validos"])["local"]
    return {
        "meta": {
            "periodo": f"{int(raw['year'].min())}-{int(raw['year'].max())}",
            "locais": len(locals_sorted),
            "registros": int(len(raw)),
            "validos": int(len(valid)),
            "cobertura_pct": round(float(len(valid) / len(raw) * 100), 2),
            "default_local": default_local,
        },
        "local_summary": local_summary,
        "per_local": per_local,
    }


def write_html(payload: dict) -> None:
    data_json = json.dumps(payload, ensure_ascii=False)
    registros_fmt = f"{payload['meta']['registros']:,}".replace(",", ".")
    validos_fmt = f"{payload['meta']['validos']:,}".replace(",", ".")
    earth_engine_script = escape(
        """
var locais = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Point([-48.374590, -27.271903]), {local: 'Reserva Biológica do Arvoredo'}),
  ee.Feature(ee.Geometry.Point([-48.360200, -27.481945]), {local: 'Ilha das Aranhas'}),
  ee.Feature(ee.Geometry.Point([-48.387684, -27.607156]), {local: 'Ilha do Xavier'}),
  ee.Feature(ee.Geometry.Point([-48.464781, -27.689537]), {local: 'Ilha do Campeche'}),
  ee.Feature(ee.Geometry.Point([-48.428131, -27.839051]), {local: 'Ilha dos Moleques do Sul'}),
  ee.Feature(ee.Geometry.Point([-48.506116, -27.846138]), {local: 'Ilha Três Irmãs (Irmã de Fora)'}),
  ee.Feature(ee.Geometry.Point([-48.538180, -27.942707]), {local: 'Ilha do Coral'})
]);

var dataInicio = '2002-01-01';
var dataFim = '2026-01-01';

var sstCollection = ee.ImageCollection('NASA/OCEANDATA/MODIS-Aqua/L3SMI')
  .filterDate(dataInicio, dataFim)
  .select('sst');

var raioAmostragem = 8000;
var semValor = -9999;

var extracaoTabela = sstCollection.map(function(image) {
  var data = image.date().format('yyyy-MM-dd', 'UTC');
  var imageId = image.get('system:index');

  return locais.map(function(ponto) {
    var geom = ponto.geometry();
    var coords = geom.coordinates();

    var stats = image.reduceRegion({
      reducer: ee.Reducer.mean()
        .combine({
          reducer2: ee.Reducer.count(),
          sharedInputs: true
        }),
      geometry: geom.buffer(raioAmostragem),
      scale: 4616,
      bestEffort: true,
      maxPixels: 1e6
    });

    var sst = stats.get('sst_mean');
    var nPixels = stats.get('sst_count');

    return ee.Feature(geom, {
      data: data,
      image_id: imageId,
      local: ponto.get('local'),
      lon: coords.get(0),
      lat: coords.get(1),
      sst: ee.Algorithms.If(sst, sst, semValor),
      pixels_validos: ee.Algorithms.If(nPixels, nPixels, 0)
    });
  });
}).flatten();

Export.table.toDrive({
  collection: extracaoTabela,
  description: 'SST_Ilhas_Florianopolis_2002_2026_otimizado',
  fileFormat: 'CSV',
  fileNamePrefix: 'sst_pontos_ilhas_otimizado'
});

Map.centerObject(locais, 11);
Map.addLayer(locais, {color: 'red'}, 'Locais');
""".strip()
    )
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Temperatura da Superfície do Mar (SST) - Ilhas de Florianópolis</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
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
  --orange: #c87549;
  --blue: #6f88b7;
  --red: #d07a78;
  --tab-ink: #253832;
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
  --orange: #f0ae7e;
  --blue: #a7bceb;
  --red: #efa09d;
  --tab-ink: #eef7f3;
  --hero-bg: linear-gradient(135deg, #183a38 0%, #1b3552 58%, #2d2742 100%);
  --metric-a: linear-gradient(135deg, #1d3d3a 0%, #1b2c2a 100%);
  --metric-b: linear-gradient(135deg, #20344d 0%, #1b2530 100%);
  --metric-c: linear-gradient(135deg, #1c3b48 0%, #1a2a31 100%);
  --metric-d: linear-gradient(135deg, #213c2a 0%, #1b2a20 100%);
  --metric-e: linear-gradient(135deg, #302a49 0%, #252033 100%);
}}
body {{ margin: 0; font-family: Arial, sans-serif; background: var(--bg); color: var(--ink); }}
main {{ max-width: 1480px; margin: 0 auto; padding: 34px; }}
header {{ display: flex; justify-content: space-between; gap: 24px; align-items: end; margin-bottom: 22px; background: var(--hero-bg); border: 1px solid var(--border); border-radius: 22px; padding: 32px; box-shadow: 0 10px 28px var(--shadow); }}
h1 {{ margin: 0; font-size: clamp(34px, 3.6vw, 56px); line-height: 1.05; letter-spacing: 0; }}
.sub {{ margin: 12px 0 0; color: var(--muted); font-size: 22px; line-height: 1.45; max-width: 1040px; }}
.header-actions {{ display: flex; align-items: end; gap: 16px; flex-shrink: 0; }}
button {{ font: inherit; }}
.theme-toggle, .presentation-toggle, .presentation-nav button {{ border: 1px solid var(--border); background: var(--panel); color: var(--ink); border-radius: 999px; cursor: pointer; font-weight: 700; padding: 15px 22px; white-space: nowrap; font-size: 19px; }}
.presentation-nav {{ display: none; position: fixed; top: 14px; right: 14px; z-index: 30; align-items: center; gap: 8px; padding: 8px; border: 1px solid var(--border); border-radius: 999px; background: rgba(255, 255, 255, .86); box-shadow: 0 10px 28px var(--shadow); backdrop-filter: blur(10px); }}
body[data-theme="dark"] .presentation-nav {{ background: rgba(27, 36, 34, .88); }}
.presentation-nav button {{ padding: 10px 15px; font-size: 16px; }}
.presentation-label {{ max-width: 190px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--muted); font-size: 15px; font-weight: 700; }}
.summary {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 16px; margin-bottom: 18px; }}
.metric {{ padding: 22px; min-height: 178px; border: 1px solid var(--border); border-radius: 12px; box-shadow: 0 10px 28px var(--shadow); }}
.metric-a {{ background: var(--metric-a); }}
.metric-b {{ background: var(--metric-b); }}
.metric-c {{ background: var(--metric-c); }}
.metric-d {{ background: var(--metric-d); }}
.metric-e {{ background: var(--metric-e); }}
.metric span {{ display: block; color: var(--muted); font-size: 17px; margin-bottom: 10px; }}
.metric strong {{ display: block; font-size: 34px; line-height: 1.08; }}
.metric small {{ display: block; color: var(--muted); font-size: 16px; line-height: 1.38; margin-top: 12px; }}
.tabs {{ display: grid; grid-template-columns: repeat(5, minmax(150px, 1fr)); gap: 10px; padding: 10px 0 16px; background: var(--bg); z-index: 5; }}
.tab {{ border: 1px solid var(--border); padding: 11px 16px; border-radius: 999px; cursor: pointer; font-weight: 700; color: var(--tab-ink); min-height: 48px; font-size: 18px; line-height: 1.12; box-shadow: 0 8px 22px var(--shadow); }}
.tab:nth-child(5n+1) {{ background: var(--metric-a); }}
.tab:nth-child(5n+2) {{ background: var(--metric-b); }}
.tab:nth-child(5n+3) {{ background: var(--metric-c); }}
.tab:nth-child(5n+4) {{ background: var(--metric-d); }}
.tab:nth-child(5n+5) {{ background: var(--metric-e); }}
.tab.active {{ color: var(--ink); border-color: var(--teal); box-shadow: 0 0 0 3px rgba(47, 128, 119, .22), 0 10px 28px var(--shadow); }}
.panel {{ display: none; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; box-shadow: 0 10px 28px var(--shadow); }}
.panel.active {{ display: block; }}
.panel-head {{ display: flex; align-items: start; justify-content: space-between; gap: 22px; margin: 20px 24px 0; padding: 18px; background: rgba(242, 235, 140, .22); border: 1px solid rgba(166, 153, 73, .16); border-radius: 12px; }}
h2 {{ margin: 0; font-size: 36px; line-height: 1.12; letter-spacing: 0; }}
.hint {{ margin: 10px 0 0; color: var(--muted); line-height: 1.45; font-size: 20px; }}
.controls {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
.control {{ display: inline-flex; align-items: center; gap: 10px; background: var(--control); border: 1px solid var(--border); border-radius: 999px; padding: 11px 16px; color: var(--muted); font-size: 18px; }}
.control-link {{ color: var(--teal); font-weight: 700; text-decoration: none; }}
.control-link:hover {{ text-decoration: underline; }}
select {{ border: 0; background: transparent; color: var(--ink); font-weight: 700; outline: none; max-width: 260px; }}
option {{ color: #10231f; background: #fff; }}
.plot-wrap {{ margin: 20px 24px 24px; padding: 18px; background: rgba(242, 235, 140, .22); border: 1px solid rgba(166, 153, 73, .16); border-radius: 12px; }}
.plot {{ width: 100%; min-height: 650px; }}
.result-note {{ margin: 16px 24px 0; padding: 20px 22px; border: 1px solid var(--border); border-radius: 12px; background: var(--metric-d); color: var(--muted); font-size: 18px; line-height: 1.5; }}
.result-note h3 {{ margin: 0 0 10px; color: var(--ink); font-size: 23px; line-height: 1.2; }}
.result-note p {{ margin: 0; }}
.result-note strong {{ color: var(--ink); }}
.intro-wrap {{ padding: 24px; }}
.intro-lead {{ margin: 0 0 22px; color: var(--muted); font-size: 21px; line-height: 1.5; max-width: 1120px; }}
.intro-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
.intro-card {{ min-height: 230px; padding: 22px; border: 1px solid var(--border); border-radius: 12px; }}
.intro-card:nth-child(1) {{ background: var(--metric-a); }}
.intro-card:nth-child(2) {{ background: var(--metric-b); }}
.intro-card:nth-child(3) {{ background: var(--metric-c); }}
.intro-card:nth-child(4) {{ background: var(--metric-d); }}
.intro-card:nth-child(5) {{ background: var(--metric-e); }}
.intro-card:nth-child(6) {{ background: var(--metric-b); }}
.intro-card:nth-child(7) {{ background: var(--metric-c); }}
.intro-card h3 {{ margin: 0 0 12px; font-size: 24px; line-height: 1.2; }}
.intro-card p {{ margin: 0; color: var(--muted); font-size: 18px; line-height: 1.48; }}
.intro-card ul {{ margin: 0; padding-left: 20px; color: var(--muted); font-size: 18px; line-height: 1.5; }}
.intro-card a {{ color: var(--teal); font-weight: 700; }}
.method-wrap {{ padding: 24px; }}
.method-lead {{ margin: 0 0 22px; color: var(--muted); font-size: 21px; line-height: 1.5; max-width: 1160px; }}
.method-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }}
.method-card {{ min-height: 250px; padding: 22px; border: 1px solid var(--border); border-radius: 12px; }}
.method-card:nth-child(5n+1) {{ background: var(--metric-a); }}
.method-card:nth-child(5n+2) {{ background: var(--metric-b); }}
.method-card:nth-child(5n+3) {{ background: var(--metric-c); }}
.method-card:nth-child(5n+4) {{ background: var(--metric-d); }}
.method-card:nth-child(5n+5) {{ background: var(--metric-e); }}
.method-card h3 {{ margin: 0 0 12px; font-size: 24px; line-height: 1.2; }}
.method-card p {{ margin: 0; color: var(--muted); font-size: 18px; line-height: 1.48; }}
.method-card ul, .method-card ol {{ margin: 0; padding-left: 22px; color: var(--muted); font-size: 18px; line-height: 1.5; }}
.method-card a {{ color: var(--teal); font-weight: 700; }}
.method-code-card {{ grid-column: 1 / -1; }}
.code-block {{ max-height: 520px; overflow: auto; margin: 16px 0 0; padding: 18px; border: 1px solid var(--border); border-radius: 10px; background: rgba(255, 255, 255, .58); color: var(--ink); font-family: Consolas, monospace; font-size: 15px; line-height: 1.45; white-space: pre; }}
body[data-theme="dark"] .code-block {{ background: rgba(255, 255, 255, .08); }}
.formula {{ display: block; margin: 14px 0 0; padding: 12px 14px; border: 1px solid var(--border); border-radius: 10px; background: rgba(255, 255, 255, .42); color: var(--ink); font-family: Consolas, monospace; font-size: 16px; line-height: 1.45; }}
.glossary-wrap {{ padding: 24px; }}
.glossary-lead {{ margin: 0 0 22px; color: var(--muted); font-size: 21px; line-height: 1.5; max-width: 1160px; }}
.glossary-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
.glossary-card {{ min-height: 190px; padding: 20px; border: 1px solid var(--border); border-radius: 12px; }}
.glossary-card:nth-child(5n+1) {{ background: var(--metric-a); }}
.glossary-card:nth-child(5n+2) {{ background: var(--metric-b); }}
.glossary-card:nth-child(5n+3) {{ background: var(--metric-c); }}
.glossary-card:nth-child(5n+4) {{ background: var(--metric-d); }}
.glossary-card:nth-child(5n+5) {{ background: var(--metric-e); }}
.glossary-card h3 {{ margin: 0 0 10px; font-size: 22px; line-height: 1.2; }}
.glossary-card p {{ margin: 0; color: var(--muted); font-size: 17px; line-height: 1.46; }}
.footer p {{ margin: 0 0 10px; }}
.footer p:last-child {{ margin-bottom: 0; }}
.footer strong {{ color: var(--ink); }}
.footer a {{ color: var(--teal); font-weight: 700; }}
.grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
.grid-2 .plot {{ min-height: 560px; }}
.compare-grid {{ grid-template-columns: 1fr; }}
.compare-grid .plot {{ min-height: 620px; }}
.note {{ color: var(--muted); margin: 20px 0 0; font-size: 17px; line-height: 1.45; }}
.footer {{ margin: 28px 0 0; padding: 24px; border: 1px solid var(--border); border-radius: 16px; background: var(--control); color: var(--muted); font-size: 16px; line-height: 1.55; }}
body.presentation main {{ max-width: none; padding: 12px; }}
body.presentation header,
body.presentation .summary,
body.presentation .tabs,
body.presentation .result-note,
body.presentation .note,
body.presentation .footer {{ display: none; }}
body.presentation .presentation-nav {{ display: inline-flex; }}
body.presentation .panel {{ border: 0; border-radius: 0; box-shadow: none; background: transparent; }}
body.presentation .panel-head {{ margin: 0 64px 10px 0; padding: 12px 16px; }}
body.presentation .panel-head h2 {{ font-size: 25px; }}
body.presentation .panel-head .hint {{ font-size: 16px; margin-top: 4px; }}
body.presentation .panel-head .controls {{ display: none; }}
body.presentation .plot-wrap {{ margin: 0; padding: 8px; }}
body.presentation .plot {{ min-height: calc(100vh - 112px); }}
body.presentation .grid-2 .plot,
body.presentation .compare-grid .plot {{ min-height: calc(50vh - 70px); }}
@media (max-width: 920px) {{
  main {{ padding: 20px; }}
  header, .panel-head, .header-actions {{ flex-direction: column; align-items: stretch; }}
  .tabs {{ grid-template-columns: repeat(2, minmax(0, 1fr)); position: static; }}
  .tab {{ min-height: 54px; padding: 12px 10px; font-size: 16px; }}
  .summary, .intro-grid, .method-grid, .glossary-grid, .grid-2 {{ grid-template-columns: 1fr; }}
  .panel-head, .plot-wrap, .result-note {{ margin: 18px; padding: 12px; }}
  .plot, .grid-2 .plot {{ min-height: 520px; }}
  .compare-grid .plot {{ min-height: 640px; }}
}}
@media print {{
  body {{ background: #ffffff; }}
  .tabs, .theme-toggle {{ display: none; }}
  .panel {{ display: block; break-inside: avoid; margin-bottom: 24px; }}
  .plot-wrap, .panel-head, .intro-card, .method-card, .glossary-card, .result-note {{ print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
}}
</style>
</head>
<body>
<div class="presentation-nav" aria-label="Controles do modo apresentação">
  <button id="presentation-prev" type="button" aria-label="Aba anterior">Anterior</button>
  <span class="presentation-label" id="presentation-label">Introdução</span>
  <button id="presentation-next" type="button" aria-label="Próxima aba">Próxima</button>
  <button id="presentation-exit" type="button" aria-label="Sair do modo apresentação">Sair</button>
</div>
<main>
  <header>
    <div>
      <h1>Temperatura da Superfície do Mar (SST)</h1>
      <p class="sub">Ilhas costeiras de Florianópolis - série efetiva {payload["meta"]["periodo"]}. Escolha uma ilha para ver estatísticas, tendência, sazonalidade e cobertura calculadas separadamente.</p>
    </div>
    <div class="header-actions">
      <button class="presentation-toggle" id="presentation-toggle" type="button" aria-label="Ativar modo apresentação">Modo apresentação</button>
      <button class="theme-toggle" id="theme-toggle" type="button" aria-label="Alternar modo escuro">Modo escuro</button>
    </div>
  </header>

  <section class="summary">
    <div class="metric metric-a"><span>Local selecionado</span><strong id="card-local">-</strong><small id="card-coords">Selecione um ponto no filtro.</small></div>
    <div class="metric metric-b"><span>SST média</span><strong id="card-mean">-</strong><small id="card-range">Faixa observada no ponto.</small></div>
    <div class="metric metric-c"><span>Cobertura válida</span><strong id="card-coverage">-</strong><small id="card-valid">Registros com SST após máscara.</small></div>
    <div class="metric metric-d"><span>Tendência diária</span><strong id="card-daily-trend">-</strong><small id="card-daily-p">Regressão dos registros diários válidos.</small></div>
    <div class="metric metric-e"><span>Tendência anual</span><strong id="card-annual-trend">-</strong><small id="card-annual-p">Regressão das médias anuais do ponto.</small></div>
  </section>

  <nav class="tabs" role="tablist">
    <button class="tab active" data-view="intro">Introdução</button>
    <button class="tab" data-view="methods">Metodologia</button>
    <button class="tab" data-view="glossary">Glossário</button>
    <button class="tab" data-view="map">Mapa</button>
    <button class="tab" data-view="monthly">Série mensal</button>
    <button class="tab" data-view="annual">Tendência anual</button>
    <button class="tab" data-view="seasonal">Sazonalidade</button>
    <button class="tab" data-view="coverage">Cobertura</button>
    <button class="tab" data-view="compare">Comparar locais</button>
  </nav>

  <section class="panel active" id="intro">
    <div class="panel-head"><div><h2>Introdução</h2><p class="hint">Este produto organiza a série de SST das ilhas de Florianópolis em um painel único para consulta, comparação e apresentação.</p></div><div class="controls"><span class="control">Base otimizada</span><span class="control">{payload["meta"]["periodo"]}</span></div></div>
    <div class="intro-wrap">
      <p class="intro-lead">O dashboard reúne dados de Temperatura da Superfície do Mar extraídos do MODIS-Aqua para {payload["meta"]["locais"]} ilhas costeiras. A ideia é permitir uma leitura rápida da variabilidade térmica, da cobertura dos dados e das diferenças entre ilhas, mantendo cada análise vinculada ao local escolhido no filtro.</p>
      <div class="intro-grid">
        <article class="intro-card"><h3>O que você encontra</h3><ul><li>Mapa com os pontos de amostragem.</li><li>Série mensal com média móvel de 12 meses.</li><li>Tendência anual exploratória por local.</li><li>Sazonalidade média mensal e comparação entre locais.</li><li>Cobertura anual e comparação geral dos pontos.</li></ul></article>
        <article class="intro-card"><h3>Como usar</h3><p>Escolha um local no filtro para atualizar os cartões, o mapa e os gráficos. Na série mensal, use Início e Fim para recortar o período. Na sazonalidade, use os campos Comparar para colocar até quatro locais no mesmo gráfico.</p></article>
        <article class="intro-card"><h3>Dados</h3><p>A base usada é o arquivo otimizado, com {registros_fmt} registros e {validos_fmt} valores válidos de SST. Valores -9999 foram tratados como ausência de dado antes das estatísticas.</p></article>
        <article class="intro-card"><h3>Mapa</h3><p>O mapa mostra todos os pontos e destaca o local selecionado. A abertura foi ajustada para incluir Governador Celso Ramos ao norte e os pontos do sul da ilha no mesmo enquadramento inicial.</p></article>
        <article class="intro-card"><h3>Sazonalidade</h3><p>A sazonalidade é uma média climatológica do período completo: todos os janeiros válidos entram na média de janeiro, todos os fevereiros na média de fevereiro, e assim por diante.</p></article>
        <article class="intro-card"><h3>Exportação</h3><p>Os gráficos são feitos em Plotly. Use o botão de câmera na barra do gráfico para baixar imagens em PNG para apresentações, relatórios ou qualificação.</p></article>
        <article class="intro-card"><h3>Bases e código</h3><p>O material completo está organizado no repositório, incluindo <a href="../dados/sst_pontos_ilhas_otimizado.csv" download>base CSV</a>, <a href="../scripts/gerar_dashboard_sst_ilhas_florianopolis_plotly.py" target="_blank" rel="noopener">script estatístico</a>, dashboard e webmap para reprodução dos resultados.</p></article>
      </div>
    </div>
  </section>

  <section class="panel" id="methods">
    <div class="panel-head"><div><h2>Metodologia e estatísticas</h2><p class="hint">Resumo detalhado dos tratamentos e cálculos usados para transformar os registros de SST em indicadores, gráficos e comparações.</p></div><div class="controls"><span class="control">SST em °C</span><span class="control">Cálculos por local</span></div></div>
    <div class="method-wrap">
      <p class="method-lead">Todas as estatísticas do painel são calculadas separadamente para cada ilha. Isso evita misturar locais diferentes em uma única média e permite comparar a resposta térmica de cada área insular de Florianópolis.</p>
      <div class="method-grid">
        <article class="method-card"><h3>1. Limpeza da base</h3><ol><li>O arquivo CSV otimizado é lido com a coluna de data.</li><li>A coluna SST é convertida para número.</li><li>Valores -9999 são tratados como ausência de dado.</li><li>Somente valores válidos entram nas médias e regressões.</li></ol></article>
        <article class="method-card"><h3>2. Estatísticas do topo</h3><p>Os cartões-resumo mostram o local selecionado, coordenadas, SST média, mínimo, máximo, cobertura válida e tendências. Esses valores são recalculados quando outro ponto é escolhido no filtro.</p><span class="formula">cobertura (%) = registros válidos / registros totais x 100</span></article>
        <article class="method-card"><h3>3. Série mensal</h3><p>A série mensal usa a média dos registros válidos de cada mês em cada local. O eixo temporal é contínuo, por isso a curva cresce ao longo dos anos sem sobrepor os meses de anos diferentes.</p><span class="formula">SST mensal = média dos valores válidos no mês</span></article>
        <article class="method-card"><h3>4. Média móvel de 12 meses</h3><p>A média móvel suaviza oscilações de curto prazo e ajuda a observar variações persistentes. Ela é calculada sobre a série mensal, com janela centralizada de 12 meses e mínimo de 6 meses válidos.</p></article>
        <article class="method-card"><h3>5. Tendência anual</h3><p>Primeiro é calculada a média anual de SST para cada local. Depois é aplicada uma regressão linear simples entre ano e média anual. O resultado é apresentado em °C por década.</p><span class="formula">tendência anual = inclinação da regressão x 10</span></article>
        <article class="method-card"><h3>6. Tendência diária</h3><p>A tendência diária usa todos os registros válidos de SST do local, convertendo a data em número ordinal. Ela também é convertida para °C por década para facilitar a comparação.</p><span class="formula">tendência diária = inclinação x 3652,5 dias</span></article>
        <article class="method-card"><h3>7. Sazonalidade</h3><p>A sazonalidade é uma média climatológica mensal do período completo. Todos os janeiros válidos entram na média de janeiro, todos os fevereiros na média de fevereiro, e assim por diante.</p></article>
        <article class="method-card"><h3>8. Cobertura anual</h3><p>A cobertura anual mede a proporção de registros com SST válida em cada ano. Ela ajuda a identificar anos com maior ausência de dados, nuvens, falhas de observação ou limitações de extração.</p></article>
        <article class="method-card"><h3>9. Comparação entre locais</h3><p>A aba de comparação reúne as médias, cobertura e tendências por ponto. Ela serve para leitura espacial exploratória, destacando diferenças entre áreas abrigadas, abertas, norte, centro e sul da ilha.</p></article>
        <article class="method-card"><h3>10. Interpretação</h3><p>As tendências são exploratórias e não substituem uma análise climática completa. Para inferência robusta, recomenda-se avaliar autocorrelação temporal, sazonalidade, lacunas, incerteza do sensor e características oceanográficas locais.</p></article>
        <article class="method-card"><h3>11. Bases estatísticas</h3><p>Para conferir ou reproduzir os cálculos, acesse a <a href="../dados/sst_pontos_ilhas_otimizado.csv" download>base otimizada em CSV</a>, o <a href="../scripts/gerar_dashboard_sst_ilhas_florianopolis_plotly.py" target="_blank" rel="noopener">script Python</a> e o <a href="https://github.com/caetanoronan/painel-sst-florianopolis" target="_blank" rel="noopener">repositório no GitHub</a>. O README descreve o passo a passo estatístico usado no painel.</p></article>
        <article class="method-card method-code-card"><h3>12. Coleta no Google Earth Engine</h3><p>A tabela original foi exportada pelo <a href="https://code.earthengine.google.com/" target="_blank" rel="noopener">Google Earth Engine Code Editor</a>. O script abaixo define as {payload["meta"]["locais"]} ilhas, filtra a coleção MODIS-Aqua L3SMI, aplica buffer de 8 km, calcula média e contagem de pixels válidos e exporta o CSV otimizado para o Google Drive.</p><pre class="code-block"><code>{earth_engine_script}</code></pre></article>
      </div>
    </div>
  </section>

  <section class="panel" id="glossary">
    <div class="panel-head"><div><h2>Glossário</h2><p class="hint">Termos técnicos usados no painel, explicados de forma direta para apoiar a leitura dos mapas, gráficos e estatísticas.</p></div><div class="controls"><span class="control">Oceanografia</span><span class="control">Estatística</span><span class="control">Sensoriamento remoto</span></div></div>
    <div class="glossary-wrap">
      <p class="glossary-lead">Este glossário foi pensado para acompanhar a apresentação e o repositório. Ele ajuda a diferenciar o que é dado observado, o que é síntese estatística e o que é interpretação exploratória.</p>
      <div class="glossary-grid">
        <article class="glossary-card"><h3>SST</h3><p>Sigla de Sea Surface Temperature, ou Temperatura da Superfície do Mar. Representa a temperatura estimada na camada superficial do oceano.</p></article>
        <article class="glossary-card"><h3>MODIS-Aqua</h3><p>Sensor orbital a bordo do satélite Aqua, usado para observar propriedades da superfície terrestre e oceânica, incluindo produtos relacionados à temperatura da superfície do mar.</p></article>
        <article class="glossary-card"><h3>L3SMI</h3><p>Produto de nível 3 em grade espacial padronizada. No painel, foi usado para extrair a banda SST nos pontos costeiros analisados.</p></article>
        <article class="glossary-card"><h3>Banda SST</h3><p>Camada do produto MODIS-Aqua que contém os valores de temperatura da superfície do mar usados como base para as estatísticas.</p></article>
        <article class="glossary-card"><h3>Ponto de amostragem</h3><p>Coordenada geográfica usada para representar um local costeiro. Cada ponto tem latitude, longitude, nome e série temporal própria.</p></article>
        <article class="glossary-card"><h3>Buffer espacial</h3><p>Área ao redor do ponto usada na extração para reduzir ruído de pixel individual e representar melhor o entorno imediato do local.</p></article>
        <article class="glossary-card"><h3>Raio de amostragem</h3><p>Distância usada para criar o buffer ao redor de cada ponto. Neste produto, foi usado raio de 8 km para captar melhor a água no entorno costeiro.</p></article>
        <article class="glossary-card"><h3>Pixels válidos</h3><p>Quantidade de pixels com valor de SST disponível dentro do buffer em cada imagem. Ajuda a avaliar se a média foi calculada com boa disponibilidade espacial.</p></article>
        <article class="glossary-card"><h3>Registro válido</h3><p>Observação com valor numérico de SST disponível após a limpeza da base. Esses registros entram nas médias, tendências e gráficos.</p></article>
        <article class="glossary-card"><h3>Valor ausente</h3><p>Registro sem SST válida. No arquivo, valores -9999 foram interpretados como ausência de dado e excluídos dos cálculos de temperatura.</p></article>
        <article class="glossary-card"><h3>Cobertura válida</h3><p>Percentual de registros que possuem SST válida em relação ao total de registros. Ajuda a avaliar a consistência da série.</p></article>
        <article class="glossary-card"><h3>Média mensal</h3><p>Valor médio da SST calculado para um mês específico em um local. É a base da série temporal mensal exibida no painel.</p></article>
        <article class="glossary-card"><h3>Média anual</h3><p>Valor médio da SST calculado para cada ano em um local. Resume a variabilidade mensal em um indicador anual.</p></article>
        <article class="glossary-card"><h3>Média móvel</h3><p>Suavização da série temporal. No painel, usa janela de 12 meses para destacar variações persistentes e reduzir oscilações de curto prazo.</p></article>
        <article class="glossary-card"><h3>Sazonalidade</h3><p>Padrão médio ao longo dos meses do ano. Mostra o ciclo típico de aquecimento e resfriamento da SST durante o período completo.</p></article>
        <article class="glossary-card"><h3>Média climatológica mensal</h3><p>Média de todos os valores válidos de um mesmo mês ao longo dos anos. Todos os janeiros formam janeiro, todos os fevereiros formam fevereiro, e assim por diante.</p></article>
        <article class="glossary-card"><h3>Tendência exploratória</h3><p>Estimativa simples da direção da série no tempo. Indica aumento ou redução média, mas deve ser interpretada com cautela metodológica.</p></article>
        <article class="glossary-card"><h3>Regressão linear simples</h3><p>Método estatístico que ajusta uma reta entre tempo e SST. A inclinação dessa reta é usada como indicador de tendência.</p></article>
        <article class="glossary-card"><h3>°C por década</h3><p>Unidade usada para expressar a tendência. Mostra quanto a SST variaria, em média, ao longo de dez anos segundo a regressão.</p></article>
        <article class="glossary-card"><h3>Valor-p</h3><p>Indicador estatístico associado à regressão. Valores menores sugerem maior evidência estatística da tendência, mas não eliminam a necessidade de avaliar a qualidade da série.</p></article>
        <article class="glossary-card"><h3>R²</h3><p>Medida de ajuste da regressão. Indica a proporção da variação explicada pela reta; em séries ambientais, valores baixos são comuns por causa da variabilidade natural.</p></article>
        <article class="glossary-card"><h3>Amplitude térmica</h3><p>Diferença entre valores mais quentes e mais frios. Pode ser observada na sazonalidade, nas médias anuais e na faixa mínima-máxima.</p></article>
        <article class="glossary-card"><h3>Escala de cores</h3><p>Representação visual dos valores de SST ou cobertura. No mapa e nos gráficos, a cor ajuda a identificar rapidamente valores baixos, intermediários e altos.</p></article>
        <article class="glossary-card"><h3>GitHub Pages</h3><p>Serviço usado para publicar o painel como página web a partir de um repositório GitHub, permitindo acesso por link público.</p></article>
        <article class="glossary-card"><h3>Plotly</h3><p>Biblioteca usada para gerar os gráficos interativos. Permite zoom, inspeção dos valores e exportação das figuras em PNG.</p></article>
        <article class="glossary-card"><h3>Google Earth Engine</h3><p>Plataforma usada para acessar, processar e exportar dados geoespaciais e produtos de sensoriamento remoto em escala temporal ampla.</p></article>
        <article class="glossary-card"><h3>reduceRegion</h3><p>Função do Earth Engine usada para resumir pixels dentro de uma geometria. No script, calcula média de SST e contagem de pixels válidos no buffer.</p></article>
        <article class="glossary-card"><h3>bestEffort</h3><p>Parâmetro do Earth Engine que permite ajustar o processamento quando a região ou escala tornam a operação pesada, evitando falhas por limite computacional.</p></article>
        <article class="glossary-card"><h3>Export.table.toDrive</h3><p>Comando do Earth Engine usado para exportar a tabela final para o Google Drive em formato CSV.</p></article>
      </div>
    </div>
  </section>

  <section class="panel" id="map">
    <div class="panel-head"><div><h2>Mapa dos pontos</h2><p class="hint">Todos os pontos aparecem no mapa; o local filtrado fica destacado.</p></div><div class="controls"><label class="control">Local <select class="local-select"></select></label><span class="control">SST média por cor</span><a class="control control-link" href="../webmap/webmap_sst_florianopolis.html" target="_blank" rel="noopener">Abrir webmap externo</a></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>O mapa localiza as {payload["meta"]["locais"]} ilhas de amostragem e usa a cor para representar a <strong>SST média de cada local</strong>. Cores mais frias indicam médias menores e cores mais quentes indicam médias maiores. O ponto selecionado no filtro aparece maior e com contorno mais forte. O zoom tem limite de extensão e aproximação para manter a consulta focada na área costeira analisada.</p></article>
    <div class="plot-wrap"><div class="plot" id="plot-map"></div></div>
  </section>

  <section class="panel" id="monthly">
    <div class="panel-head"><div><h2>Série mensal por local</h2><p class="hint">Média mensal contínua com cores alternadas por ano e média móvel de 12 meses opcional.</p></div><div class="controls"><label class="control">Local <select class="local-select"></select></label><label class="control">Início <select class="year-start-select"></select></label><label class="control">Fim <select class="year-end-select"></select></label><label class="control"><input id="monthly-smooth" type="checkbox" checked> média móvel</label></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>A linha mostra a <strong>média mensal da SST no local selecionado</strong> ao longo do tempo. As cores ajudam a separar os anos, enquanto a média móvel de 12 meses suaviza a variabilidade mensal e destaca oscilações mais persistentes. Use os filtros Início e Fim para comparar recortes temporais sem misturar locais diferentes.</p></article>
    <div class="plot-wrap"><div class="plot" id="plot-monthly"></div></div>
  </section>

  <section class="panel" id="annual">
    <div class="panel-head"><div><h2>Tendência anual por local</h2><p class="hint">Média anual, mínimo, máximo e linha de tendência do ponto selecionado.</p></div><div class="controls"><label class="control">Local <select class="local-select"></select></label></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>Este gráfico resume cada ano em uma <strong>média anual de SST</strong>, com indicação da faixa anual observada. A linha tracejada mostra uma tendência linear exploratória em °C por década. Uma inclinação positiva sugere aumento médio no período analisado; uma inclinação negativa sugere redução, sempre considerando a cobertura e as lacunas da série.</p></article>
    <div class="plot-wrap"><div class="plot" id="plot-annual"></div></div>
  </section>

  <section class="panel" id="seasonal">
    <div class="panel-head"><div><h2>Sazonalidade por local</h2><p class="hint">Média climatológica mensal calculada com todos os anos disponíveis, de 2002 a 2025, com comparação opcional entre locais.</p></div><div class="controls"><label class="control">Local <select class="local-select"></select></label><label class="control">Comparar <select class="seasonal-compare-select" data-index="0"></select></label><label class="control">Comparar <select class="seasonal-compare-select" data-index="1"></select></label><label class="control">Comparar <select class="seasonal-compare-select" data-index="2"></select></label></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>A sazonalidade mostra o <strong>ciclo médio mensal</strong> da SST no período completo. Ela permite observar meses mais quentes, meses mais frios e a amplitude sazonal de cada ponto. Ao adicionar locais em Comparar, o gráfico revela diferenças entre áreas costeiras, como pontos mais abrigados ou mais expostos à dinâmica oceânica.</p></article>
    <div class="plot-wrap"><div class="plot" id="plot-seasonal"></div></div>
  </section>

  <section class="panel" id="coverage">
    <div class="panel-head"><div><h2>Cobertura por local</h2><p class="hint">Percentual anual de registros válidos no ponto selecionado.</p></div><div class="controls"><label class="control">Local <select class="local-select"></select></label></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>A cobertura anual indica a <strong>proporção de registros válidos de SST</strong> em cada ano. Valores mais altos aumentam a confiança na média anual; valores baixos pedem cautela, pois podem refletir muitas ausências por nuvens, máscara de qualidade, falhas de observação ou limitações da extração costeira.</p></article>
    <div class="plot-wrap"><div class="plot" id="plot-coverage"></div></div>
  </section>

  <section class="panel" id="compare">
    <div class="panel-head"><div><h2>Comparação entre locais</h2><p class="hint">Resumo espacial para comparar médias, cobertura e tendência diária entre as {payload["meta"]["locais"]} ilhas.</p></div><div class="controls"><span class="control">Resumo dos pontos</span></div></div>
    <article class="result-note"><h3>Como ler este resultado</h3><p>A comparação reúne as {payload["meta"]["locais"]} ilhas em gráficos de ranking. A primeira leitura mostra quais locais apresentam <strong>SST média mais alta ou mais baixa</strong>; a segunda mostra onde a tendência diária estimada é maior ou menor. Use esse resultado como triagem espacial para escolher pontos que merecem análise mais detalhada.</p></article>
    <div class="plot-wrap"><div class="grid-2 compare-grid"><div class="plot" id="plot-local"></div><div class="plot" id="plot-trends"></div></div></div>
  </section>

  <p class="note">Nota metodológica: valores -9999 foram tratados como ausência de dado. O botão de câmera da barra Plotly baixa cada gráfico como PNG.</p>
  <footer class="footer">
    <p><strong>Autoria:</strong> Caetano Ronan - UFSC, Pós-Graduação em Oceanografia.</p>
    <p><strong>Produto:</strong> painel interativo de apoio à Qualificação 1 do projeto sobre macrófitas marinhas das ilhas costeiras de Santa Catarina.</p>
    <p><strong>Dados e ferramentas:</strong> Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI, banda SST; série consolidada para {payload["meta"]["locais"]} ilhas costeiras de Florianópolis; scripts locais de organização, agregação mensal/anual e regressão linear simples.</p>
    <p><strong>Repositório:</strong> <a href="https://github.com/caetanoronan/painel-sst-florianopolis">github.com/caetanoronan/painel-sst-florianopolis</a></p>
    <p><strong>Referências de apoio:</strong> documentação do Google Earth Engine; documentação do produto MODIS-Aqua L3SMI; Chin, T. M., Vazquez-Cuervo, J., & Armstrong, E. M. (2017). A multi-scale high-resolution analysis of global sea surface temperature. <em>Remote Sensing of Environment</em>. <a href="https://doi.org/10.1016/j.rse.2017.07.029">https://doi.org/10.1016/j.rse.2017.07.029</a>; projeto “Macrófitas marinhas da Ilhas Costeiras de Santa Catarina”.</p>
  </footer>
</main>

<script>
const DATA = {data_json};
const state = {{ local: DATA.meta.default_local, yearStart: 'all', yearEnd: 'all', smoothMonthly: true, seasonalCompare: [], theme: localStorage.getItem('sst-theme-floripa') || 'light', presentation: false }};
const CONFIG = {{ responsive: true, scrollZoom: true, displayModeBar: true, displaylogo: false, toImageButtonOptions: {{ format: 'png', filename: 'grafico_sst_florianopolis', height: 900, width: 1400, scale: 2 }} }};
const MONTHS = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'];
const PASTEL_COLORS = ['#75b7a8', '#f2b479', '#94aee6', '#df8f99', '#b6d98b', '#c9a6e8', '#88c9df', '#e8cf75', '#d79fbd', '#9bd0b4', '#d7b38c'];
const SST_SCALE = [[0, '#9fb8e8'], [.45, '#7fc7b5'], [.75, '#f0c47d'], [1, '#e6a0a6']];
const MAP_SST_SCALE = [[0, '#1f5fbf'], [.45, '#00856f'], [.75, '#e59b21'], [1, '#c92832']];
const MAP_MIN_ZOOM = 8.2;
const MAP_MAX_ZOOM = 13.2;

function cssVar(name) {{ return getComputedStyle(document.body).getPropertyValue(name).trim(); }}
function fmt(value, digits = 2) {{ return Number(value).toFixed(digits).replace('.', ','); }}
function signed(value, digits = 2) {{ return `${{Number(value) >= 0 ? '+' : ''}}${{fmt(value, digits)}}`; }}
function activeData() {{ return DATA.per_local[state.local]; }}
function monthlyYears() {{ return [...new Set(activeData().monthly.map(d => d.year))].sort((a, b) => a - b); }}
function uniqueSeasonalLocals() {{
  return [state.local, ...state.seasonalCompare].filter((local, index, arr) => local && arr.indexOf(local) === index).slice(0, 4);
}}
function selectedYearRange() {{
  const years = monthlyYears();
  const minYear = years[0];
  const maxYear = years[years.length - 1];
  let start = state.yearStart === 'all' ? minYear : Number(state.yearStart);
  let end = state.yearEnd === 'all' ? maxYear : Number(state.yearEnd);
  if (start > end) [start, end] = [end, start];
  return {{ start, end, isAll: start === minYear && end === maxYear, isSingle: start === end }};
}}
function yearColor(year) {{ return PASTEL_COLORS[Math.abs(Number(year) - 2002) % PASTEL_COLORS.length]; }}
function niceScaleKm(value) {{
  if (!Number.isFinite(value) || value <= 0) return 1;
  const exponent = Math.floor(Math.log10(value));
  const fraction = value / Math.pow(10, exponent);
  const nice = fraction < 1.5 ? 1 : fraction < 3.5 ? 2 : fraction < 7.5 ? 5 : 10;
  return nice * Math.pow(10, exponent);
}}
function clampMapZoom(plot, zoom) {{
  if (!Number.isFinite(zoom)) return false;
  const clamped = Math.min(MAP_MAX_ZOOM, Math.max(MAP_MIN_ZOOM, zoom));
  if (Math.abs(clamped - zoom) < .001) return false;
  Plotly.relayout(plot, {{ 'mapbox.zoom': clamped }});
  return true;
}}
function updateMapScale(event = {{}}) {{
  const plot = document.getElementById('plot-map');
  const width = Math.max(1, plot.getBoundingClientRect().width || 900);
  const layout = plot.layout || {{}};
  const currentMap = layout.mapbox || {{}};
  const zoom = Math.min(MAP_MAX_ZOOM, Math.max(MAP_MIN_ZOOM, event['mapbox.zoom'] ?? currentMap.zoom ?? 8.65));
  const center = event['mapbox.center'] ?? currentMap.center ?? {{ lat: -27.59, lon: -48.50 }};
  const lat = Number(center.lat ?? -27.59);
  const metersPerPixel = 156543.03392 * Math.cos(lat * Math.PI / 180) / Math.pow(2, zoom);
  const targetPixels = Math.min(180, Math.max(110, width * .16));
  const km = niceScaleKm((metersPerPixel * targetPixels) / 1000);
  const px = (km * 1000) / metersPerPixel;
  const start = .055;
  const end = Math.min(.32, start + px / width);
  Plotly.relayout(plot, {{
    'annotations[1].text': `<b>Escala aprox.</b> ${{km >= 1 ? fmt(km, km < 10 ? 1 : 0) : fmt(km * 1000, 0)}} ${{km >= 1 ? 'km' : 'm'}}`,
    'shapes[0].x1': end,
    'shapes[2].x0': end,
    'shapes[2].x1': end
  }});
}}

function plotLayout(title, extra = {{}}) {{
  const dark = state.theme === 'dark';
  return {{
    title: {{ text: title, x: 0, font: {{ size: 22 }} }},
    paper_bgcolor: cssVar('--panel'),
    plot_bgcolor: cssVar('--panel'),
    font: {{ family: 'Arial, sans-serif', color: cssVar('--ink') }},
    margin: {{ l: 74, r: 34, t: 74, b: 70 }},
    hoverlabel: {{ bgcolor: dark ? '#f7fbf9' : '#10231f', font: {{ color: dark ? '#10231f' : '#ffffff' }} }},
    xaxis: {{ gridcolor: cssVar('--grid'), zerolinecolor: cssVar('--grid') }},
    yaxis: {{ gridcolor: cssVar('--grid'), zerolinecolor: cssVar('--grid') }},
    ...extra
  }};
}}

function updateCards() {{
  const stats = activeData().stats;
  document.getElementById('card-local').textContent = state.local;
  document.getElementById('card-coords').textContent = `${{fmt(Math.abs(stats.lat), 3)}}°S; ${{fmt(Math.abs(stats.lon), 3)}}°O`;
  document.getElementById('card-mean').textContent = `${{fmt(stats.sst_media, 2)}} °C`;
  document.getElementById('card-range').textContent = `Mín-máx: ${{fmt(stats.sst_min, 1)}} a ${{fmt(stats.sst_max, 1)}} °C`;
  document.getElementById('card-coverage').textContent = `${{fmt(stats.cobertura_pct, 1)}}%`;
  document.getElementById('card-valid').textContent = `${{stats.validos.toLocaleString('pt-BR')}} de ${{stats.registros.toLocaleString('pt-BR')}} registros`;
  document.getElementById('card-daily-trend').textContent = `${{signed(stats.tendencia_diaria_decada, 2)}} °C/déc.`;
  document.getElementById('card-daily-p').textContent = `p = ${{fmt(stats.tendencia_diaria_p, 4)}}; R² = ${{fmt(stats.tendencia_diaria_r2, 4)}}`;
  document.getElementById('card-annual-trend').textContent = `${{signed(stats.tendencia_anual_decada, 2)}} °C/déc.`;
  document.getElementById('card-annual-p').textContent = `p = ${{fmt(stats.tendencia_anual_p, 4)}}; R² = ${{fmt(stats.tendencia_anual_r2, 3)}}`;
}}

function fillSelects() {{
  document.querySelectorAll('.local-select').forEach(select => {{
    select.innerHTML = DATA.local_summary.map(item => `<option value="${{item.local}}">${{item.local}}</option>`).join('');
    select.value = state.local;
    select.addEventListener('change', event => {{
      state.local = event.target.value;
      document.querySelectorAll('.local-select').forEach(other => other.value = state.local);
      fillYearSelects();
      fillSeasonalCompareSelects();
      renderAll();
    }});
  }});
}}

function fillYearSelects() {{
  const years = monthlyYears();
  if (state.yearStart !== 'all' && !years.includes(Number(state.yearStart))) {{
    state.yearStart = 'all';
  }}
  if (state.yearEnd !== 'all' && !years.includes(Number(state.yearEnd))) {{
    state.yearEnd = 'all';
  }}
  const options = '<option value="all">Todos</option>' + years.map(year => `<option value="${{year}}">${{year}}</option>`).join('');
  document.querySelectorAll('.year-start-select').forEach(select => {{
    select.innerHTML = options;
    select.value = state.yearStart;
    select.onchange = event => {{
      state.yearStart = event.target.value;
      document.querySelectorAll('.year-start-select').forEach(other => other.value = state.yearStart);
      renderAll();
    }};
  }});
  document.querySelectorAll('.year-end-select').forEach(select => {{
    select.innerHTML = options;
    select.value = state.yearEnd;
    select.onchange = event => {{
      state.yearEnd = event.target.value;
      document.querySelectorAll('.year-end-select').forEach(other => other.value = state.yearEnd);
      renderAll();
    }};
  }});
}}

function fillSeasonalCompareSelects() {{
  state.seasonalCompare = state.seasonalCompare.filter(local => local && local !== state.local && DATA.per_local[local]).slice(0, 3);
  const options = '<option value="">Nenhum</option>' + DATA.local_summary
    .filter(item => item.local !== state.local)
    .map(item => `<option value="${{item.local}}">${{item.local}}</option>`)
    .join('');
  document.querySelectorAll('.seasonal-compare-select').forEach(select => {{
    const index = Number(select.dataset.index);
    select.innerHTML = options;
    select.value = state.seasonalCompare[index] || '';
    select.onchange = event => {{
      state.seasonalCompare[index] = event.target.value;
      state.seasonalCompare = state.seasonalCompare.filter(Boolean);
      fillSeasonalCompareSelects();
      drawSeasonal();
    }};
  }});
}}

function setView(view) {{
  document.querySelectorAll('.tab').forEach(btn => btn.classList.toggle('active', btn.dataset.view === view));
  document.querySelectorAll('.panel').forEach(panel => panel.classList.toggle('active', panel.id === view));
  updatePresentationLabel();
  setTimeout(() => {{
    window.dispatchEvent(new Event('resize'));
    document.querySelectorAll('.panel.active .plot').forEach(plot => Plotly.Plots.resize(plot));
    if (view === 'map') drawMap();
  }}, 80);
}}

function activeView() {{
  const panel = document.querySelector('.panel.active');
  return panel ? panel.id : 'intro';
}}

function presentationViews() {{
  return [...document.querySelectorAll('.tab')].map(btn => btn.dataset.view);
}}

function updatePresentationLabel() {{
  const activeTab = document.querySelector(`.tab[data-view="${{activeView()}}"]`);
  const label = document.getElementById('presentation-label');
  if (label && activeTab) label.textContent = activeTab.textContent;
}}

function stepPresentation(direction) {{
  const views = presentationViews();
  const current = views.indexOf(activeView());
  const next = (current + direction + views.length) % views.length;
  setView(views[next]);
}}

function resizeActivePlot() {{
  window.dispatchEvent(new Event('resize'));
  document.querySelectorAll('.panel.active .plot').forEach(plot => Plotly.Plots.resize(plot));
  if (activeView() === 'map') drawMap();
}}

function applyPresentation(enabled) {{
  state.presentation = enabled;
  document.body.classList.toggle('presentation', enabled);
  document.getElementById('presentation-toggle').textContent = enabled ? 'Sair da apresentação' : 'Modo apresentação';
  updatePresentationLabel();
  setTimeout(resizeActivePlot, 120);
}}

function applyTheme(theme) {{
  state.theme = theme;
  document.body.dataset.theme = theme;
  document.getElementById('theme-toggle').textContent = theme === 'dark' ? 'Modo claro' : 'Modo escuro';
  localStorage.setItem('sst-theme-floripa', theme);
  renderAll();
}}

document.querySelectorAll('.tab').forEach(btn => btn.addEventListener('click', () => setView(btn.dataset.view)));
document.getElementById('theme-toggle').addEventListener('click', () => applyTheme(state.theme === 'dark' ? 'light' : 'dark'));
document.getElementById('presentation-toggle').addEventListener('click', () => applyPresentation(!state.presentation));
document.getElementById('presentation-prev').addEventListener('click', () => stepPresentation(-1));
document.getElementById('presentation-next').addEventListener('click', () => stepPresentation(1));
document.getElementById('presentation-exit').addEventListener('click', () => applyPresentation(false));
document.addEventListener('keydown', event => {{
  if (event.key === 'Escape' && state.presentation) applyPresentation(false);
  if (event.key === 'ArrowLeft' && state.presentation) stepPresentation(-1);
  if (event.key === 'ArrowRight' && state.presentation) stepPresentation(1);
}});
document.getElementById('monthly-smooth').addEventListener('change', event => {{
  state.smoothMonthly = event.target.checked;
  drawMonthly();
}});

function drawMap() {{
  const points = DATA.local_summary;
  Plotly.react('plot-map', [{{
    type: 'scattermapbox',
    mode: 'markers+text',
    lat: points.map(d => d.lat),
    lon: points.map(d => d.lon),
    text: points.map(d => d.local),
    textposition: 'top right',
    marker: {{
      size: points.map(d => d.local === state.local ? 38 : 28),
      color: points.map(d => d.sst_media),
      colorscale: MAP_SST_SCALE,
      colorbar: {{
        title: {{ text: '<b>SST média</b><br>(°C)', side: 'right', font: {{ size: 20 }} }},
        x: .93,
        y: .54,
        len: .72,
        thickness: 30,
        tickfont: {{ size: 17 }},
        ticklen: 7,
        tickwidth: 2,
        outlinecolor: cssVar('--ink'),
        outlinewidth: 2,
        bgcolor: 'rgba(255,255,255,.86)'
      }},
      cmin: Math.min(...points.map(d => d.sst_media)),
      cmax: Math.max(...points.map(d => d.sst_media)),
      opacity: 1,
      line: {{ color: points.map(d => d.local === state.local ? '#000000' : '#10231f'), width: points.map(d => d.local === state.local ? 5 : 3) }}
    }},
    customdata: points.map(d => [d.sst_min, d.sst_max, d.validos, d.total, d.cobertura_pct, d.tendencia_diaria_decada]),
    hovertemplate: '<b>%{{text}}</b><br>SST média: %{{marker.color:.2f}} °C<br>Mín-máx: %{{customdata[0]:.2f}} a %{{customdata[1]:.2f}} °C<br>Válidos: %{{customdata[2]}} / %{{customdata[3]}}<br>Cobertura: %{{customdata[4]:.1f}}%<br>Tendência diária: %{{customdata[5]:+.2f}} °C/déc.<extra></extra>'
  }}], plotLayout('Mapa dos pontos de amostragem da SST - Florianópolis', {{
    dragmode: 'pan',
    mapbox: {{ style: state.theme === 'dark' ? 'carto-darkmatter' : 'open-street-map', center: {{ lat: -27.59, lon: -48.50 }}, zoom: 8.65 }},
    margin: {{ l: 18, r: 30, t: 86, b: 92 }},
    annotations: [
      {{
        text: '<b>N</b><br>▲',
        xref: 'paper',
        yref: 'paper',
        x: .055,
        y: .91,
        showarrow: false,
        align: 'center',
        font: {{ size: 24, color: '#10231f' }},
        bgcolor: 'rgba(255,255,255,.86)',
        bordercolor: '#10231f',
        borderwidth: 1,
        borderpad: 8
      }},
      {{
        text: '<b>Escala aprox.</b>',
        xref: 'paper',
        yref: 'paper',
        x: .15,
        y: .075,
        showarrow: false,
        xanchor: 'left',
        font: {{ size: 15, color: '#10231f' }},
        bgcolor: 'rgba(255,255,255,.86)',
        bordercolor: '#10231f',
        borderwidth: 1,
        borderpad: 8
      }},
      {{
        text: 'Autor: Caetano Ronan | Fonte: Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI, banda SST | Base: sst_pontos_ilhas_otimizado.csv',
        xref: 'paper',
        yref: 'paper',
        x: .5,
        y: -.045,
        showarrow: false,
        xanchor: 'center',
        font: {{ size: 13, color: cssVar('--muted') }}
      }}
    ],
    shapes: [
      {{
        type: 'line',
        xref: 'paper',
        yref: 'paper',
        x0: .055,
        x1: .145,
        y0: .095,
        y1: .095,
        line: {{ color: '#10231f', width: 7 }}
      }},
      {{
        type: 'line',
        xref: 'paper',
        yref: 'paper',
        x0: .055,
        x1: .055,
        y0: .083,
        y1: .108,
        line: {{ color: '#10231f', width: 3 }}
      }},
      {{
        type: 'line',
        xref: 'paper',
        yref: 'paper',
        x0: .145,
        x1: .145,
        y0: .083,
        y1: .108,
        line: {{ color: '#10231f', width: 3 }}
      }}
    ]
  }}), CONFIG).then(() => {{
    const plot = document.getElementById('plot-map');
    if (!plot.dataset.scaleListener) {{
      plot.on('plotly_relayout', event => {{
        if (event['mapbox.zoom'] !== undefined && clampMapZoom(plot, event['mapbox.zoom'])) return;
        if (event['mapbox.zoom'] !== undefined || event['mapbox.center'] !== undefined) updateMapScale(event);
      }});
      plot.dataset.scaleListener = 'true';
    }}
    updateMapScale();
  }});
}}

function drawMonthly() {{
  const allRows = activeData().monthly;
  const range = selectedYearRange();
  const rows = allRows.filter(d => d.year >= range.start && d.year <= range.end);
  const periodLabel = range.isAll ? '' : range.isSingle ? ` (${{range.start}})` : ` (${{range.start}}-${{range.end}})`;
  const years = [...new Set(rows.map(d => d.year))].sort((a, b) => a - b);
  const traces = years.map(year => {{
    const yearRows = rows.filter(d => d.year === year);
    return {{
      type: 'scatter',
      mode: 'lines+markers',
      name: String(year),
      legendgroup: 'monthly',
      showlegend: years.length <= 12,
      x: yearRows.map(d => d.x),
      y: yearRows.map(d => d.sst_media),
      line: {{ color: yearColor(year), width: 3.4, shape: 'linear' }},
      marker: {{ size: 6, color: yearColor(year), opacity: .88 }},
      customdata: yearRows.map(d => [d.year_month, d.n_observacoes]),
      hovertemplate: '<b>%{{customdata[0]}}</b><br>SST: %{{y:.2f}} °C<br>Observações: %{{customdata[1]}}<extra></extra>'
    }};
  }});
  if (state.smoothMonthly) {{
    traces.push({{
      type: 'scatter',
      mode: 'lines',
      name: 'Média móvel 12m',
      x: rows.map(d => d.x),
      y: rows.map(d => d.media_movel_12m),
      line: {{ color: PASTEL_COLORS[1], width: 4 }},
      hovertemplate: '%{{x}}<br>Média móvel: %{{y:.2f}} °C<extra></extra>'
    }});
  }}
  const tickYears = years.filter(year => year % 2 === 1 || years.length <= 8);
  Plotly.react('plot-monthly', traces, plotLayout(`Série mensal - ${{state.local}}${{periodLabel}}`, {{
    xaxis: {{ title: 'Ano', tickmode: 'array', tickvals: tickYears, ticktext: tickYears.map(String), gridcolor: cssVar('--grid') }},
    yaxis: {{ title: 'SST (°C)', range: [13, 34], gridcolor: cssVar('--grid') }},
    legend: {{ orientation: 'h', y: -0.18 }},
  }}), CONFIG);
}}

function drawAnnual() {{
  const rows = activeData().annual;
  const trend = activeData().stats.tendencia_anual_decada;
  const segmentTraces = rows.slice(0, -1).map((row, index) => ({{
    type: 'scatter',
    mode: 'lines',
    name: 'Média anual',
    showlegend: index === 0,
    x: [row.year, rows[index + 1].year],
    y: [row.sst_media, rows[index + 1].sst_media],
    line: {{ color: PASTEL_COLORS[index % PASTEL_COLORS.length], width: 5 }},
    hoverinfo: 'skip'
  }}));
  const pointTrace = {{
    type: 'scatter',
    mode: 'markers',
    name: 'Valores anuais',
    x: rows.map(d => d.year),
    y: rows.map(d => d.sst_media),
    marker: {{ color: rows.map((_, i) => PASTEL_COLORS[i % PASTEL_COLORS.length]), size: 12, line: {{ color: cssVar('--panel'), width: 2 }} }},
    customdata: rows.map(d => [d.sst_min, d.sst_max, d.n_observacoes]),
    hovertemplate: '<b>%{{x}}</b><br>Média: %{{y:.2f}} °C<br>Mín-máx: %{{customdata[0]:.2f}} a %{{customdata[1]:.2f}} °C<br>n: %{{customdata[2]}}<extra></extra>'
  }};
  const trendTrace = {{
    type: 'scatter',
    mode: 'lines',
    name: 'Tendência',
    x: rows.map(d => d.year),
    y: rows.map(d => d.tendencia),
    line: {{ color: PASTEL_COLORS[1], width: 5, dash: 'dash' }},
    hovertemplate: '%{{x}}<br>Tendência: %{{y:.2f}} °C<extra></extra>'
  }};
  const yValues = rows.flatMap(d => [d.sst_media, d.tendencia]);
  const yMin = Math.floor(Math.min(...yValues) - .8);
  const yMax = Math.ceil(Math.max(...yValues) + .8);
  Plotly.react('plot-annual', [...segmentTraces, pointTrace, trendTrace], plotLayout(`Tendência anual - ${{state.local}} (${{signed(trend, 2)}} °C/déc.)`, {{
    xaxis: {{ title: 'Ano', tickmode: 'array', tickvals: rows.filter((_, i) => i % 2 === 1).map(d => d.year), gridcolor: cssVar('--grid') }},
    yaxis: {{ title: 'SST (°C)', range: [yMin, yMax], gridcolor: cssVar('--grid') }},
    legend: {{ orientation: 'h', y: -0.18 }}
  }}), CONFIG);
}}

function drawSeasonal() {{
  const locals = uniqueSeasonalLocals();
  const traces = locals.map((local, index) => {{
    const rows = DATA.per_local[local].seasonal;
    return {{
      type: locals.length === 1 ? 'bar' : 'scatter',
      mode: locals.length === 1 ? undefined : 'lines+markers',
      name: local,
      x: rows.map(d => d.mes),
      y: rows.map(d => d.sst_media),
      marker: locals.length === 1
        ? {{ color: rows.map(d => d.sst_media), colorscale: SST_SCALE, line: {{ color: '#ffffff', width: 1 }} }}
        : {{ color: PASTEL_COLORS[index], size: 10, line: {{ color: '#ffffff', width: 1 }} }},
      line: locals.length === 1 ? undefined : {{ color: PASTEL_COLORS[index], width: local === state.local ? 4 : 3 }},
      customdata: rows.map(d => d.n_observacoes),
      hovertemplate: '<b>%{{fullData.name}}</b><br>%{{x}}<br>SST média: %{{y:.2f}} °C<br>Observações: %{{customdata}}<extra></extra>'
    }};
  }});
  Plotly.react('plot-seasonal', traces, plotLayout(`Sazonalidade - ${{locals.join(' x ')}}`, {{ xaxis: {{ title: 'Mês', categoryorder: 'array', categoryarray: MONTHS, gridcolor: cssVar('--grid') }}, yaxis: {{ title: 'SST (°C)', gridcolor: cssVar('--grid') }}, legend: {{ orientation: 'h', y: -0.18 }} }}), CONFIG);
}}

function drawCoverage() {{
  const rows = activeData().coverage;
  Plotly.react('plot-coverage', [{{
    type: 'bar',
    x: rows.map(d => d.year),
    y: rows.map(d => d.cobertura_pct),
    marker: {{ color: rows.map(d => d.cobertura_pct), colorscale: [[0, '#e9b5b5'], [.5, '#f1d98f'], [1, '#8dcfb5']], line: {{ color: '#ffffff', width: 1 }} }},
    customdata: rows.map(d => [d.validos, d.total]),
    hovertemplate: '<b>%{{x}}</b><br>Cobertura: %{{y:.1f}}%<br>Válidos: %{{customdata[0]}} / %{{customdata[1]}}<extra></extra>'
  }}], plotLayout(`Cobertura anual - ${{state.local}}`, {{ xaxis: {{ title: 'Ano', dtick: 2, gridcolor: cssVar('--grid') }}, yaxis: {{ title: 'Cobertura (%)', range: [0, 70], gridcolor: cssVar('--grid') }} }}), CONFIG);
}}

function drawCompare() {{
  const sortedMean = [...DATA.local_summary].sort((a, b) => a.sst_media - b.sst_media);
  Plotly.react('plot-local', [{{
    type: 'bar',
    orientation: 'h',
    x: sortedMean.map(d => d.sst_media),
    y: sortedMean.map(d => d.local),
    marker: {{ color: sortedMean.map(d => d.sst_media), colorscale: SST_SCALE, line: {{ color: '#ffffff', width: 1 }} }},
    customdata: sortedMean.map(d => [d.cobertura_pct, d.validos]),
    hovertemplate: '<b>%{{y}}</b><br>SST média: %{{x:.2f}} °C<br>Cobertura: %{{customdata[0]:.1f}}%<br>Válidos: %{{customdata[1]}}<extra></extra>'
  }}], plotLayout('SST média por local', {{ height: 620, margin: {{ l: 190, r: 52, t: 76, b: 76 }}, xaxis: {{ title: 'SST média (°C)', gridcolor: cssVar('--grid'), automargin: true, fixedrange: false }}, yaxis: {{ automargin: true, gridcolor: cssVar('--grid'), tickfont: {{ size: 15 }} }} }}), CONFIG);

  const sortedTrend = [...DATA.local_summary].sort((a, b) => a.tendencia_diaria_decada - b.tendencia_diaria_decada);
  Plotly.react('plot-trends', [{{
    type: 'bar',
    orientation: 'h',
    x: sortedTrend.map(d => d.tendencia_diaria_decada),
    y: sortedTrend.map(d => d.local),
    marker: {{ color: sortedTrend.map(d => d.tendencia_diaria_decada), colorscale: [[0, '#94aee6'], [.5, '#dbe7e2'], [1, '#f2b479']], line: {{ color: '#ffffff', width: 1 }} }},
    customdata: sortedTrend.map(d => [d.cobertura_pct, d.validos]),
    hovertemplate: '<b>%{{y}}</b><br>Tendência diária: %{{x:+.2f}} °C/déc.<br>Cobertura: %{{customdata[0]:.1f}}%<extra></extra>'
  }}], plotLayout('Tendência diária por local', {{ height: 620, margin: {{ l: 190, r: 52, t: 76, b: 76 }}, xaxis: {{ title: '°C/década', gridcolor: cssVar('--grid'), zeroline: true, zerolinecolor: cssVar('--ink'), automargin: true, fixedrange: false }}, yaxis: {{ automargin: true, gridcolor: cssVar('--grid'), tickfont: {{ size: 15 }} }} }}), CONFIG);
}}

function renderAll() {{
  updateCards();
  drawMap();
  drawMonthly();
  drawAnnual();
  drawSeasonal();
  drawCoverage();
  drawCompare();
}}

fillSelects();
fillYearSelects();
fillSeasonalCompareSelects();
applyTheme(state.theme);
</script>
</body>
</html>
"""
    HTML_PATH.write_text(html, encoding="utf-8")


def write_webmap(payload: dict) -> None:
    data_json = json.dumps(
        {
            "meta": payload["meta"],
            "local_summary": payload["local_summary"],
        },
        ensure_ascii=False,
    )
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mapa de calor SST - Ilhas de Florianópolis</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
* {{ box-sizing: border-box; }}
:root {{
  --bg: #f6f2ec;
  --panel: #ffffff;
  --ink: #10231f;
  --muted: #56665f;
  --border: #d8cec2;
  --shadow: rgba(72, 58, 44, .12);
  --teal: #2f8077;
  --map-paper: #ffffff;
  --metric-a: linear-gradient(135deg, #d8f3ef 0%, #edf8f6 100%);
  --metric-b: linear-gradient(135deg, #d9e9fb 0%, #f0f6ff 100%);
  --metric-c: linear-gradient(135deg, #d7f0fa 0%, #eefaff 100%);
  --metric-d: linear-gradient(135deg, #dff3e3 0%, #f2fbf4 100%);
}}
body[data-theme="dark"] {{
  --bg: #121817;
  --panel: #1b2422;
  --ink: #eef7f3;
  --muted: #b6c6bf;
  --border: #3d4d47;
  --shadow: rgba(0, 0, 0, .34);
  --teal: #84d8cc;
  --map-paper: #1b2422;
  --metric-a: linear-gradient(135deg, #1d3d3a 0%, #1b2c2a 100%);
  --metric-b: linear-gradient(135deg, #20344d 0%, #1b2530 100%);
  --metric-c: linear-gradient(135deg, #1c3b48 0%, #1a2a31 100%);
  --metric-d: linear-gradient(135deg, #213c2a 0%, #1b2a20 100%);
}}
body {{ margin: 0; font-family: Arial, sans-serif; color: var(--ink); background: var(--bg); }}
main {{ max-width: 1320px; margin: 0 auto; padding: 24px; }}
header {{ display: flex; justify-content: space-between; gap: 18px; align-items: end; margin-bottom: 16px; padding: 24px; border: 1px solid var(--border); border-radius: 18px; background: linear-gradient(135deg, #c8eee8 0%, #c7dcf5 58%, #e7d8f0 100%); box-shadow: 0 10px 28px var(--shadow); }}
body[data-theme="dark"] header {{ background: linear-gradient(135deg, #183a38 0%, #1b3552 58%, #2d2742 100%); }}
h1 {{ margin: 0; font-size: clamp(30px, 4vw, 50px); line-height: 1.06; letter-spacing: 0; }}
.sub {{ margin: 10px 0 0; color: var(--muted); font-size: 19px; line-height: 1.45; max-width: 900px; }}
.actions {{ display: flex; align-items: end; gap: 12px; flex-wrap: wrap; justify-content: flex-end; }}
.control {{ display: inline-flex; align-items: center; gap: 10px; padding: 12px 16px; border: 1px solid var(--border); border-radius: 999px; background: var(--panel); color: var(--muted); font-size: 17px; }}
.theme-toggle {{ border: 1px solid var(--border); background: var(--panel); color: var(--ink); border-radius: 999px; cursor: pointer; font-weight: 700; padding: 13px 18px; white-space: nowrap; font-size: 17px; }}
select {{ border: 0; outline: none; background: transparent; color: var(--ink); font-weight: 700; max-width: 260px; }}
option {{ color: #10231f; background: #ffffff; }}
.summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 16px; }}
.metric {{ min-height: 132px; padding: 18px; border: 1px solid var(--border); border-radius: 12px; box-shadow: 0 8px 22px var(--shadow); }}
.metric:nth-child(1) {{ background: var(--metric-a); }}
.metric:nth-child(2) {{ background: var(--metric-b); }}
.metric:nth-child(3) {{ background: var(--metric-c); }}
.metric:nth-child(4) {{ background: var(--metric-d); }}
.metric span {{ display: block; color: var(--muted); font-size: 15px; margin-bottom: 8px; }}
.metric strong {{ display: block; font-size: 28px; line-height: 1.1; }}
.metric small {{ display: block; color: var(--muted); font-size: 14px; line-height: 1.35; margin-top: 10px; }}
.map-card {{ padding: 16px; border: 1px solid rgba(166, 153, 73, .16); border-radius: 12px; background: rgba(242, 235, 140, .22); box-shadow: 0 10px 28px var(--shadow); }}
#map {{ width: 100%; min-height: 720px; }}
.footer {{ margin-top: 16px; padding: 18px; border: 1px solid var(--border); border-radius: 14px; background: var(--panel); color: var(--muted); font-size: 14px; line-height: 1.5; }}
.footer p {{ margin: 0 0 8px; }}
.footer strong {{ color: var(--ink); }}
.footer a {{ color: var(--teal); font-weight: 700; }}
@media (max-width: 860px) {{
  main {{ padding: 16px; }}
  header {{ flex-direction: column; align-items: stretch; }}
  .actions {{ justify-content: stretch; }}
  .theme-toggle, .control {{ width: 100%; justify-content: center; }}
  .summary {{ grid-template-columns: 1fr; }}
  #map {{ min-height: 620px; }}
}}
@media print {{
  .map-card, .metric, header, .footer {{ print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
}}
</style>
</head>
<body>
<main>
  <header>
    <div>
      <h1>Mapa de calor da Temperatura da Superfície do Mar (SST)</h1>
      <p class="sub">Consulta espacial das {payload["meta"]["locais"]} ilhas costeiras de Florianópolis. A intensidade representa a SST média por local, o ponto selecionado fica destacado e o zoom é limitado à área de interesse.</p>
    </div>
    <div class="actions">
      <label class="control">Local <select id="local-select"></select></label>
      <button class="theme-toggle" id="theme-toggle" type="button">Modo escuro</button>
    </div>
  </header>
  <section class="summary">
    <div class="metric"><span>Local selecionado</span><strong id="card-local">-</strong><small id="card-coords">Coordenadas do ponto.</small></div>
    <div class="metric"><span>SST média</span><strong id="card-mean">-</strong><small id="card-range">Mínimo e máximo observados.</small></div>
    <div class="metric"><span>Cobertura válida</span><strong id="card-coverage">-</strong><small id="card-valid">Registros válidos no local.</small></div>
    <div class="metric"><span>Tendência diária</span><strong id="card-trend">-</strong><small>Estimativa exploratória em °C por década.</small></div>
  </section>
  <section class="map-card">
    <div id="map"></div>
  </section>
  <footer class="footer">
    <p><strong>Autoria:</strong> Caetano Ronan - UFSC, Pós-Graduação em Oceanografia.</p>
    <p><strong>Dados e ferramentas:</strong> Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI, banda SST; série consolidada para {payload["meta"]["locais"]} ilhas costeiras de Florianópolis.</p>
    <p><strong>Referência de apoio:</strong> Chin, T. M., Vazquez-Cuervo, J., & Armstrong, E. M. (2017). A multi-scale high-resolution analysis of global sea surface temperature. <em>Remote Sensing of Environment</em>. <a href="https://doi.org/10.1016/j.rse.2017.07.029">https://doi.org/10.1016/j.rse.2017.07.029</a>.</p>
  </footer>
</main>
<script>
const DATA = {data_json};
const MAP_SST_SCALE = [[0, '#1f5fbf'], [.45, '#00856f'], [.75, '#e59b21'], [1, '#c92832']];
let selected = DATA.meta.default_local;
let theme = localStorage.getItem('sst-webmap-theme') || 'light';
const MAP_MIN_ZOOM = 8.2;
const MAP_MAX_ZOOM = 13.2;
const CONFIG = {{ responsive: true, scrollZoom: true, displayModeBar: true, displaylogo: false, toImageButtonOptions: {{ format: 'png', filename: 'webmap_sst_florianopolis', height: 900, width: 1400, scale: 2 }} }};

function cssVar(name) {{ return getComputedStyle(document.body).getPropertyValue(name).trim(); }}
function fmt(value, digits = 2) {{ return Number(value).toFixed(digits).replace('.', ','); }}
function signed(value, digits = 2) {{ return `${{Number(value) >= 0 ? '+' : ''}}${{fmt(value, digits)}}`; }}
function activePoint() {{ return DATA.local_summary.find(item => item.local === selected); }}
function clampMapZoom(plot, zoom) {{
  if (!Number.isFinite(zoom)) return false;
  const clamped = Math.min(MAP_MAX_ZOOM, Math.max(MAP_MIN_ZOOM, zoom));
  if (Math.abs(clamped - zoom) < .001) return false;
  Plotly.relayout(plot, {{ 'mapbox.zoom': clamped }});
  return true;
}}
function applyTheme(nextTheme) {{
  theme = nextTheme;
  document.body.dataset.theme = theme;
  document.getElementById('theme-toggle').textContent = theme === 'dark' ? 'Modo claro' : 'Modo escuro';
  localStorage.setItem('sst-webmap-theme', theme);
  drawMap();
}}

function fillSelect() {{
  const select = document.getElementById('local-select');
  select.innerHTML = DATA.local_summary.map(item => `<option value="${{item.local}}">${{item.local}}</option>`).join('');
  select.value = selected;
  select.addEventListener('change', event => {{
    selected = event.target.value;
    render();
  }});
}}

function updateCards() {{
  const point = activePoint();
  document.getElementById('card-local').textContent = point.local;
  document.getElementById('card-coords').textContent = `${{fmt(Math.abs(point.lat), 3)}}°S; ${{fmt(Math.abs(point.lon), 3)}}°O`;
  document.getElementById('card-mean').textContent = `${{fmt(point.sst_media, 2)}} °C`;
  document.getElementById('card-range').textContent = `Mín-máx: ${{fmt(point.sst_min, 1)}} a ${{fmt(point.sst_max, 1)}} °C`;
  document.getElementById('card-coverage').textContent = `${{fmt(point.cobertura_pct, 1)}}%`;
  document.getElementById('card-valid').textContent = `${{point.validos.toLocaleString('pt-BR')}} de ${{point.total.toLocaleString('pt-BR')}} registros`;
  document.getElementById('card-trend').textContent = `${{signed(point.tendencia_diaria_decada, 2)}} °C/déc.`;
}}

function drawMap() {{
  const points = DATA.local_summary;
  Plotly.react('map', [{{
    type: 'densitymapbox',
    lat: points.map(d => d.lat),
    lon: points.map(d => d.lon),
    z: points.map(d => d.sst_media),
    radius: 42,
    colorscale: MAP_SST_SCALE,
    opacity: .62,
    showscale: false,
    hoverinfo: 'skip'
  }}, {{
    type: 'scattermapbox',
    mode: 'markers+text',
    lat: points.map(d => d.lat),
    lon: points.map(d => d.lon),
    text: points.map(d => d.local),
    textposition: 'top right',
    marker: {{
      size: points.map(d => d.local === selected ? 38 : 28),
      color: points.map(d => d.sst_media),
      colorscale: MAP_SST_SCALE,
      cmin: Math.min(...points.map(d => d.sst_media)),
      cmax: Math.max(...points.map(d => d.sst_media)),
      opacity: points.map(d => d.local === selected ? 1 : .9),
      line: {{ color: points.map(d => d.local === selected ? '#000000' : '#10231f'), width: points.map(d => d.local === selected ? 5 : 3) }},
      colorbar: {{ title: {{ text: '<b>SST média</b><br>(°C)', side: 'right', font: {{ size: 18 }} }}, thickness: 28, tickfont: {{ size: 15 }} }}
    }},
    customdata: points.map(d => [d.sst_min, d.sst_max, d.validos, d.total, d.cobertura_pct, d.tendencia_diaria_decada]),
    hovertemplate: '<b>%{{text}}</b><br>SST média: %{{marker.color:.2f}} °C<br>Mín-máx: %{{customdata[0]:.2f}} a %{{customdata[1]:.2f}} °C<br>Válidos: %{{customdata[2]}} / %{{customdata[3]}}<br>Cobertura: %{{customdata[4]:.1f}}%<br>Tendência diária: %{{customdata[5]:+.2f}} °C/déc.<extra></extra>'
  }}], {{
    title: {{ text: 'Mapa de calor da SST média - Ilhas de Florianópolis', x: 0, font: {{ size: 24 }} }},
    mapbox: {{ style: theme === 'dark' ? 'carto-darkmatter' : 'open-street-map', center: {{ lat: -27.59, lon: -48.50 }}, zoom: 8.65 }},
    margin: {{ l: 10, r: 10, t: 62, b: 10 }},
    paper_bgcolor: cssVar('--map-paper'),
    font: {{ family: 'Arial, sans-serif', color: cssVar('--ink') }},
    annotations: [
      {{ x: .02, y: .04, xref: 'paper', yref: 'paper', text: 'Fonte: Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI', showarrow: false, bgcolor: 'rgba(255,255,255,.86)', bordercolor: '#d8cec2', borderwidth: 1, align: 'left', font: {{ size: 13 }} }},
      {{ x: .05, y: .92, xref: 'paper', yref: 'paper', text: '<b>N</b><br>↑', showarrow: false, bgcolor: 'rgba(255,255,255,.86)', bordercolor: '#d8cec2', borderwidth: 1, font: {{ size: 18 }} }}
    ]
  }}, CONFIG).then(() => {{
    const plot = document.getElementById('map');
    if (!plot.dataset.zoomListener) {{
      plot.on('plotly_relayout', event => {{
        if (event['mapbox.zoom'] !== undefined) clampMapZoom(plot, event['mapbox.zoom']);
      }});
      plot.dataset.zoomListener = 'true';
    }}
  }});
}}

function render() {{
  updateCards();
  drawMap();
}}

fillSelect();
document.getElementById('theme-toggle').addEventListener('click', () => applyTheme(theme === 'dark' ? 'light' : 'dark'));
applyTheme(theme);
render();
</script>
</body>
</html>
"""
    WEBMAP_OUT.mkdir(parents=True, exist_ok=True)
    WEBMAP_PATH.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    payload = build_payload()
    write_html(payload)
    write_webmap(payload)
    print(HTML_PATH)
    print(WEBMAP_PATH)

