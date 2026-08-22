# Requisitos consolidados — AgroPredict Universal

## Objetivo
Construir um MVP modular em Python de inteligência comercial agnóstica a marcas para vendedores de máquinas agrícolas. O sistema deve gerar relatórios preditivos e regionalizados, identificar oportunidades quentes, mapear a cultura agrícola e recomendar uma estratégia de abordagem com argumentos e manejo de objeções por cenário.

## Execução e infraestrutura
- Código modular em Python, adequado para nuvem ou automações.
- Atualização automática de dados a cada 24 horas, com comando manual equivalente.
- Cache local em SQLite usando apenas a biblioteca padrão sempre que possível.
- Conectores resilientes, com timeout, retries, registro de status e fallback para dados em cache.

## Fontes de dados solicitadas
1. Clima e safra: OpenWeather e CPTEC/INPE XML.
2. Mercado e commodities: AwesomeAPI para USD/BRL e Brapi.dev para cotações B3 de soja e milho.
3. Geografia e estatística: API de Serviços do IBGE, especialmente Produção Agrícola Municipal.
4. Tendências: feeds RSS do Canal Rural, Agrolink e Embrapa para notícias sobre crédito e Plano Safra.

## Parametrização isolada
`config.json` deve concentrar, sem alteração do código principal:
- horas críticas por faixa de potência de trator;
- horas críticas para motor e trilha de colheitadeira;
- dias de antecipação de plantio e colheita;
- variações e limiares regionais de safra;
- parâmetros de temperatura da oportunidade;
- mapeamento de culturas, unidades de troca e equipamentos;
- URLs, campos e limites dos conectores;
- regras de relatório e formato monetário.

## Perfis e culturas
O motor cruza:
- Perfil: `pragmatico` ou `sistematico`.
- Cultura: `graos`, `cana`, `pecuaria`, `fruta` ou `cafe`.

Perfil pragmático: ganho financeiro por hectare, redução do custo operacional horário, diluição de custos fixos e ROI baseado no barter do dia.

Perfil sistemático: confiabilidade de engenharia, precisão tecnológica, telemetria, taxa variável, corte de seções, cumprimento das janelas operacionais e pós-venda.

## Objeções
O relatório deve escolher as duas objeções mais prováveis e gerar respostas baseadas nos dados disponíveis:
- custo/preço: converter o valor em sacas, arrobas, toneladas de ATR ou unidade da cultura e evidenciar o custo da inação;
- juros/financiamento: demonstrar economia imediata de insumos e risco de inflação do maquinário;
- clima/incerteza: posicionar capacidade e tecnologia como proteção para aproveitar janelas climáticas.

## Relatório final
O Markdown deve conter:
1. identificação do cliente, município/UF e perfil;
2. cultura principal e equipamento recomendado (`next best action`);
3. temperatura: quente, morna ou fria;
4. relação de troca atualizada na unidade da cultura;
5. script de abertura personalizado com dados locais de IBGE e clima;
6. três argumentos mais fortes, adaptados ao perfil;
7. guia com as duas objeções mais prováveis e respostas exatas apoiadas pelos dados reais;
8. indicação das fontes, carimbo temporal, qualidade dos dados e limitações.

## Entregáveis
- Estrutura completa de pastas.
- `config.json` parametrizado.
- Módulo de cache SQLite.
- `requirements.txt`.
- Código executável para ingestão, normalização, scoring, geração de relatório e atualização diária.
- Exemplo visualmente rico de relatório Markdown.
- Testes automatizados para regras de configuração, cache, normalização, scoring e geração do relatório.
