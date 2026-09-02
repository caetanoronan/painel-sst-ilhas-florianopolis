from __future__ import annotations

from html import escape
import re

import gerar_dashboard_sst_ilhas_florianopolis_plotly as base


base.CSV_PATH = base.ROOT / "sst_pontos_ilhas_noaa_oisst.csv"
base.HTML_PATH = base.OUT / "painel_sst_florianopolis_noaa_oisst_plotly.html"
base.WEBMAP_PATH = base.WEBMAP_OUT / "webmap_sst_florianopolis_noaa_oisst.html"

NOAA_EARTH_ENGINE_SCRIPT = """
var locais = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Point([-48.374590, -27.271903]), {local: 'Reserva Biologica do Arvoredo'}),
  ee.Feature(ee.Geometry.Point([-48.360200, -27.481945]), {local: 'Ilha das Aranhas'}),
  ee.Feature(ee.Geometry.Point([-48.387684, -27.607156]), {local: 'Ilha do Xavier'}),
  ee.Feature(ee.Geometry.Point([-48.464781, -27.689537]), {local: 'Ilha do Campeche'}),
  ee.Feature(ee.Geometry.Point([-48.428131, -27.839051]), {local: 'Ilha dos Moleques do Sul'}),
  ee.Feature(ee.Geometry.Point([-48.506116, -27.846138]), {local: 'Ilha Tres Irmas (Irma de Fora)'}),
  ee.Feature(ee.Geometry.Point([-48.538180, -27.942707]), {local: 'Ilha do Coral'})
]);

// Ampliando a janela temporal para pegar desde o inicio do NOAA OISST v2.1
var dataInicio = '1981-09-01';
var dataFim = '2026-09-01'; // Atualizado para o mes atual

// Nova colecao NOAA OISST com aplicacao do fator de conversao (x 0.01) para Celsius
var sstCollection = ee.ImageCollection('NOAA/CDR/OISST/V2_1')
  .filterDate(dataInicio, dataFim)
  .select('sst')
  .map(function(img) {
    var sst_celsius = img.multiply(0.01)
      .copyProperties(img, ['system:time_start', 'system:index']);
    return sst_celsius;
  });

var raioAmostragem = 8000;
var semValor = -9999;

var extracaoTabela = sstCollection.map(function(image) {
  // Chamada de data ajustada para compatibilidade com o formato temporal da NOAA
  var data = ee.Date(image.get('system:time_start')).format('yyyy-MM-dd', 'UTC');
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
      scale: 27830, // Ajustado para a resolucao espacial do OISST (~27.8 km)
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
  description: 'SST_Ilhas_Florianopolis_1981_2026_NOAA',
  fileFormat: 'CSV',
  fileNamePrefix: 'sst_pontos_ilhas_noaa_oisst'
});

Map.centerObject(locais, 11);
Map.addLayer(locais, {color: 'red'}, 'Locais');
"""


def ajustar_textos_noaa(path) -> None:
    html = path.read_text(encoding="utf-8")
    noaa_earth_engine_script = escape(NOAA_EARTH_ENGINE_SCRIPT.strip())
    html = html.replace(
        "Temperatura da Superfície do Mar (SST) - Ilhas de Florianópolis",
        "Temperatura da Superfície do Mar (SST) - NOAA/OISST - Ilhas de Florianópolis",
    )
    html = html.replace(
        "Temperatura da Superfície do Mar (SST)</h1>",
        "Temperatura da Superfície do Mar (SST) - NOAA/OISST</h1>",
    )
    html = html.replace("Base otimizada", "Base NOAA/OISST")
    html = html.replace("arquivo otimizado", "arquivo NOAA/OISST")
    html = html.replace("de 2002 a 2025", "de 1981 a 2026")
    html = html.replace(
        "sst_pontos_ilhas_otimizado.csv",
        "sst_pontos_ilhas_noaa_oisst.csv",
    )
    html = html.replace(
        "../dados/sst_pontos_ilhas_noaa_oisst.csv",
        "../sst_pontos_ilhas_noaa_oisst.csv",
    )
    html = html.replace(
        "../webmap/webmap_sst_florianopolis.html",
        "../webmap/webmap_sst_florianopolis_noaa_oisst.html",
    )
    html = html.replace(
        "gerar_dashboard_sst_ilhas_florianopolis_plotly.py",
        "gerar_dashboard_sst_ilhas_noaa_oisst_plotly.py",
    )
    html = html.replace(
        "extraídos do MODIS-Aqua",
        "extraídos da base NOAA/OISST",
    )
    html = html.replace(
        "Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI, banda SST",
        "NOAA Optimum Interpolation Sea Surface Temperature (OISST)",
    )
    html = html.replace(
        "Fonte: Google Earth Engine; NASA OceanColor / MODIS-Aqua L3SMI",
        "Fonte: NOAA Optimum Interpolation Sea Surface Temperature (OISST)",
    )
    html = html.replace(
        "documentação do produto MODIS-Aqua L3SMI",
        "documentação do produto NOAA/OISST",
    )
    html = html.replace(
        "MODIS-Aqua</h3><p>Sensor orbital a bordo do satélite Aqua, usado para observar propriedades da superfície terrestre e oceânica, incluindo produtos relacionados à temperatura da superfície do mar.</p>",
        "NOAA/OISST</h3><p>Produto global de temperatura da superfície do mar com interpolação ótima, adequado para séries temporais longas e comparação climática regional.</p>",
    )
    html = html.replace(
        "Banda SST</h3><p>Camada do produto MODIS-Aqua que contém os valores de temperatura da superfície do mar usados como base para as estatísticas.</p>",
        "SST interpolada</h3><p>Valores de temperatura da superfície do mar extraídos nos pontos das ilhas e organizados para estatísticas temporais, sazonais e espaciais.</p>",
    )
    html = re.sub(
        r'<article class="method-card method-code-card"><h3>12\. Coleta no Google Earth Engine</h3>.*?</article>',
        (
            '<article class="method-card method-code-card"><h3>12. Coleta no Google Earth Engine</h3>'
            '<p>A tabela original foi exportada pelo <a href="https://code.earthengine.google.com/" target="_blank" rel="noopener">'
            'Google Earth Engine Code Editor</a>. O script abaixo define as 7 ilhas, filtra a colecao NOAA/OISST v2.1, '
            'aplica o fator de conversao para Celsius, usa buffer de 8 km, calcula media e contagem de pixels validos '
            'e exporta o CSV <a href="../sst_pontos_ilhas_noaa_oisst.csv" download>sst_pontos_ilhas_noaa_oisst.csv</a> '
            'para o Google Drive.</p>'
            f'<pre class="code-block"><code>{noaa_earth_engine_script}</code></pre></article>'
        ),
        html,
        flags=re.S,
    )
    html = html.replace(
        "As tendências são exploratórias e não substituem uma análise climática completa. Para inferência robusta, recomenda-se avaliar autocorrelação temporal, sazonalidade, lacunas, incerteza do sensor e características oceanográficas locais.",
        "As tendências são exploratórias e não substituem uma análise climática completa. Para inferência robusta, recomenda-se avaliar autocorrelação temporal, sazonalidade, incerteza do produto, resolução espacial da grade NOAA/OISST e características oceanográficas locais.",
    )
    html = html.replace(
        "A aba de comparação reúne as médias, cobertura e tendências por ponto. Ela serve para leitura espacial exploratória, destacando diferenças entre áreas abrigadas, abertas, norte, centro e sul da ilha.",
        "A aba de comparação reúne as médias, cobertura e tendências por ponto. Ela serve para leitura espacial exploratória, mas deve considerar que ilhas próximas podem cair no mesmo pixel da grade NOAA/OISST e, portanto, apresentar séries idênticas.",
    )
    path.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    base.OUT.mkdir(parents=True, exist_ok=True)
    base.WEBMAP_OUT.mkdir(parents=True, exist_ok=True)
    payload = base.build_payload()
    base.write_html(payload)
    base.write_webmap(payload)
    ajustar_textos_noaa(base.HTML_PATH)
    ajustar_textos_noaa(base.WEBMAP_PATH)
    print(base.HTML_PATH)
    print(base.WEBMAP_PATH)
