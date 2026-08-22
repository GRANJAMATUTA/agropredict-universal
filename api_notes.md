# Notas de APIs verificadas

## OpenWeather Current Weather API
Fonte consultada: https://openweathermap.org/current

A documentação oficial informa o endpoint JSON `https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={API key}`. O código deve enviar `lat`, `lon`, `appid`, `units=metric` e `lang=pt_br` quando disponíveis. O payload inclui `main.temp`, `main.humidity`, `wind.speed`, `clouds.all`, `rain.1h` quando houver, `weather[0].description`, `dt`, `timezone`, `name` e `sys.country`. A geocodificação embutida por nome foi marcada como depreciada; por isso o projeto deve preferir coordenadas presentes no perfil do cliente ou um geocoder separado.

A implementação deve tratar campos opcionais de precipitação e preservar a marca temporal da coleta, o status da fonte e o payload bruto em cache.

## CPTEC/INPE XML
Fonte consultada: https://servicos.cptec.inpe.br/XML/

A documentação informa a busca de localidades em `http://servicos.cptec.inpe.br/XML/listaCidades?city={nome_sem_acentos}`. A previsão de quatro dias usa `http://servicos.cptec.inpe.br/XML/cidade/{codigo}/previsao.xml`. Há também previsão de sete dias por código e por latitude/longitude. O projeto deve resolver o código CPTEC por nome quando o perfil não o fornecer, fazer URL-encoding do parâmetro `city`, parsear XML com `xml.etree.ElementTree`, e tratar indisponibilidade sem interromper a geração do relatório quando OpenWeather ou o cache oferecerem dados.

## AwesomeAPI
Fonte consultada: https://docs.awesomeapi.com.br/api-de-moedas

A documentação mostra respostas JSON por conversão com campos `code`, `codein`, `name`, `high`, `low`, `varBid`, `pctChange`, `bid`, `ask`, `timestamp` e `create_date`. O projeto adotará como padrão `https://economia.awesomeapi.com.br/json/last/USD-BRL`, com suporte opcional a uma chave via cabeçalho/configuração e validação numérica dos campos.

## brapi.dev
Fonte consultada: https://brapi.dev/docs

A documentação atual apresenta API REST com exemplo sem token para `https://brapi.dev/api/v2/stocks/quote?symbols=PETR4`, e lista uma área específica de Futuros com endpoints de contratos, cotação EOD, especificações, histórico e curva de vencimentos. Como os símbolos e contratos de commodities podem variar, o conector será configurável por URL/símbolo em `config.json`, tentará o endpoint de futuros documentado e retornará status `unavailable`/cache sem quebrar o pipeline quando o contrato não estiver disponível.

## brapi.dev — Futuros
Fonte consultada: https://brapi.dev/docs/futuros

A área de futuros documenta `https://brapi.dev/api/v2/futures/term-structure?asset=WIN` como exemplo sem token. Endpoints: `/api/v2/futures/list`, `/api/v2/futures/quote`, `/api/v2/futures/term-structure`, `/api/v2/futures/specs` e `/api/v2/futures/historical`. A cobertura declarada inclui BGI (boi gordo), ICF (café), CCM (milho) e SJC (soja). A documentação ressalta que os futuros agrícolas exigem plano Pro/token, enquanto sem token apenas WIN/WDO respondem. O conector, portanto, deve ser operacional mesmo com token ausente: marcar a fonte como indisponível, usar cache/valor manual configurado e jamais inventar cotação. Quando houver dados, deve preferir `settlement`, respeitar `quotationType` e guardar o contrato/símbolo e data.

## IBGE SIDRA / PAM
Fontes consultadas: https://apisidra.ibge.gov.br/ e https://apisidra.ibge.gov.br/DescritoresTabela/t/5457

A API SIDRA oferece consultas em `/values/t/{tabela}/...` e descritores em `/DescritoresTabela/t/{tabela}`. A tabela 5457 é `Área plantada ou destinada à colheita, área colhida, quantidade produzida, rendimento médio e valor da produção das lavouras temporárias e permanentes`. O descritor confirma medidas como área plantada (ID 8331), área colhida (ID 216), quantidade produzida (ID 214), rendimento médio (ID 215) e valor da produção (ID 217), além de categorias de produtos, incluindo milho, soja, café e cana-de-açúcar. A implementação deve permitir sobrescrever tabela/variáveis em `config.json`, consultar o último período disponível e armazenar o retorno bruto e o ano efetivamente retornado.
