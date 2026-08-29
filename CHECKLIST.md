# Checklist do Repositório SST das Ilhas

## Conteúdo e dados

- [x] CSV principal copiado para `dados/sst_pontos_ilhas_otimizado.csv`.
- [x] Dados legados preservados em `dados/dados_dashboard_legacy.json`.
- [x] Produtos antigos preservados em `legacy/`.
- [x] Script original de filtragem copiado para `scripts/Filtro_ilhas.py`.
- [x] Nomes com acentos corrigidos no pipeline estatístico.
- [x] Valores `sst = -9999` tratados como ausência de dado.

## Produtos HTML

- [x] `index.html` atualizado com resultados das 7 ilhas.
- [x] Link para dashboard completo no `index.html`.
- [x] Link para dashboard simples no `index.html`.
- [x] Link para mapa de calor no `index.html`.
- [x] Link para download do CSV no `index.html`.
- [x] Dashboard completo regenerado com a base das ilhas.
- [x] Webmap regenerado como mapa de calor.
- [x] Dashboard simples regenerado com dados reais por ilha.
- [x] Dashboard simples atualizado com mapa de calor no padrão do webmap.

## Estatística documentada

- [x] README com resumo dos dados.
- [x] README com estatísticas por ilha.
- [x] README com descrição das colunas da base.
- [x] README com fórmulas de cobertura, média, climatologia mensal, média móvel e regressão.
- [x] README com passo a passo de execução.
- [x] README com dependências.

## Conferência antes da publicação

- [x] Conferir se o dashboard completo abre em `dashboard/painel_sst_florianopolis_plotly.html`.
- [x] Conferir se o dashboard simples abre em `dashboard_sst_ilhas_1.html`.
- [x] Conferir se o mapa de calor abre em `webmap/webmap_sst_florianopolis.html`.
- [x] Conferir se os links do `index.html` apontam para os arquivos corretos.
- [x] Rodar `python scripts\gerar_dashboard_sst_ilhas_florianopolis_plotly.py`.
- [x] Rodar `python scripts\gerar_dashboard_simples_sst_ilhas.py`.

## GitHub e GitHub Pages

- [x] Inicializar Git dentro de `repositorio_sst_ilhas_florianopolis`.
- [x] Criar commit inicial.
- [x] Criar repositório remoto no GitHub.
- [x] Adicionar o remote local.
- [x] Fazer push para a branch principal.
- [x] Ativar GitHub Pages.
- [x] URL pública principal configurada: `https://caetanoronan.github.io/painel-sst-ilhas-florianopolis/`.
- [ ] Conferir publicação final do Pages após o build.
- [ ] Conferir URL pública do `index.html`.
- [ ] Conferir URL pública do dashboard completo.
- [ ] Conferir URL pública do dashboard simples.
- [ ] Conferir URL pública do mapa de calor.
