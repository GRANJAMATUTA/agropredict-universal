# AgroPredict Universal

MVP modular em Python para inteligência comercial agnóstica a marcas aplicada à venda de máquinas agrícolas. O pipeline recebe uma carteira de clientes, consulta clima, produção municipal, câmbio, contratos agrícolas e notícias filtradas, calcula uma temperatura de oportunidade e gera um relatório Markdown por cliente.

## Decisão de arquitetura

O núcleo é **determinístico e configurável**. O cruzamento entre perfil, cultura e dados regionais não depende de uma resposta textual opaca: pesos, limites, horários críticos, janelas de plantio/colheita, unidades de barter, equipamentos, argumentos e respostas a objeções ficam no `config.json`. Isso permite auditar por que uma oportunidade foi classificada como quente, morna ou fria e ajustar o comportamento sem alterar o código.

O cache local é SQLite, com TTL padrão de 24 horas. Cada resposta bem-sucedida é armazenada com URL, parâmetros, status HTTP, payload bruto, horário de coleta e expiração. Se a fonte falhar, o pipeline tenta usar cache expirado e registra a limitação no relatório; ele nunca fabrica cotações ausentes.

A consulta de clima atual usa o contrato documentado do [OpenWeather][1]. A previsão complementar utiliza o serviço XML do [CPTEC/INPE][2], primeiro resolvendo a localidade pelo nome quando o código CPTEC não estiver cadastrado. A cotação USD/BRL usa o formato da [AwesomeAPI][3]. Para contratos agrícolas, o conector usa a área de futuros da [brapi.dev][4], cujos endpoints de commodities podem exigir token/plano; sem acesso, a fonte permanece identificada como indisponível. A produção agrícola municipal é consultada na tabela PAM 5457 via [API SIDRA/IBGE][5]. Os feeds RSS são configuráveis e o exemplo inclui Canal Rural, Agrolink e Embrapa.

## Estrutura

```text
agropredict_universal/
├── agropredict/
│   ├── __init__.py       # API pública do pacote
│   ├── __main__.py       # python -m agropredict
│   ├── cache.py          # SQLiteCache, TTL e run_log
│   ├── cli.py            # validate-config, run e sample
│   ├── dashboard.py      # estado, filtros e linhas do painel
│   ├── config.py         # carga e validação de config.json
│   ├── culture.py        # score, barter, regras por cultura/perfil
│   ├── http.py           # HTTP resiliente e cache
│   ├── models.py         # dataclasses de domínio
│   ├── pipeline.py       # orquestração por carteira
│   ├── reports.py        # relatório Markdown comercial
│   ├── sample.py         # demonstração offline
│   └── sources.py        # OpenWeather, CPTEC, Awesome, brapi, IBGE, RSS
├── streamlit_app.py      # painel web interativo
├── .streamlit/
│   ├── config.toml       # tema e opções seguras do Streamlit
│   └── secrets.toml.example
├── .github/workflows/
│   ├── ci.yml            # validação automática
│   └── atualizacao-diaria.yml
├── config.json           # todos os parâmetros editáveis
├── data/
│   └── clientes.example.json
├── examples/
│   └── relatorio_joao.md # gerado pelo comando sample
├── output/reports/       # relatórios da execução real
├── scripts/
│   └── update_daily.sh   # execução idempotente para cron
├── tests/
│   └── test_agropredict.py
└── requirements.txt
```

## Instalação

```bash
cd agropredict_universal
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp data/clientes.example.json data/clientes.json
```

As chaves são lidas somente de variáveis de ambiente. Para obter dados meteorológicos atuais, configure `OPENWEATHER_API_KEY`. Para contratos B3 agrícolas, configure `BRAPI_TOKEN` quando o plano da conta exigir. `AWESOMEAPI_KEY` é opcional conforme o plano da fonte.

```bash
export OPENWEATHER_API_KEY="sua-chave"
export BRAPI_TOKEN="seu-token-se-houver"
export AWESOMEAPI_KEY="sua-chave-se-houver"
```

## Execução

### Interface web em Streamlit

O painel pode ser aberto localmente com:

```bash
streamlit run streamlit_app.py
```

A interface inicia em modo **Demonstração offline**, permitindo explorar ranking, KPIs e relatório sem chamadas externas. Pela barra lateral, é possível alternar para uma carteira local JSON ou fazer upload de uma carteira, aplicar filtros por temperatura/cultura/perfil, pesquisar por cliente ou município, abrir o relatório completo e baixar um Markdown individual ou um ZIP com os relatórios filtrados. O formulário **Novo diagnóstico** permite informar um cliente de forma interativa e gerar o relatório na mesma sessão.

As credenciais podem ser inseridas na barra lateral como campos protegidos. Elas são aplicadas somente às variáveis do processo e não são gravadas em `config.json`. O botão **Atualizar dados agora** reavalia a carteira usando o pipeline e o cache SQLite existentes. Para publicação no Streamlit Community Cloud, use `Settings → Secrets`; o arquivo `.streamlit/secrets.toml.example` contém apenas os nomes das variáveis.

O repositório inclui `.github/workflows/ci.yml` para validar cada alteração e `.github/workflows/atualizacao-diaria.yml` para atualizar diariamente os relatórios da carteira de demonstração. Para uma carteira real, substitua o arquivo de exemplo por uma fonte privada e ajuste o workflow antes de ativá-lo.

### CLI e relatórios Markdown

Primeiro valide a parametrização:

```bash
python -m agropredict validate-config
```

Para gerar uma demonstração offline, sem nenhuma chamada externa:

```bash
python -m agropredict sample --output examples/relatorio_joao.md
```

Para executar a carteira real e gerar um arquivo por cliente:

```bash
python -m agropredict run \
  --clients data/clientes.json \
  --cache data/agropredict_cache.sqlite3 \
  --output output/reports
```

O arquivo de entrada pode ser uma lista JSON ou um objeto com a chave `clients`. Campos mínimos: `client_id`, `name`, `city`, `state`, `profile` e `culture`. Para melhor regionalização, informe latitude/longitude, código municipal IBGE, código CPTEC, área, tipo de máquina, horas, potência e dias até plantio/colheita.

## Atualização a cada 24 horas

A forma mais simples e observável é usar o agendador da hospedagem ou um cron do sistema. O script abaixo executa uma atualização única; o agendamento externo é que garante a periodicidade.

```bash
chmod +x scripts/update_daily.sh
crontab -e
```

Linha de exemplo para executar às 06:00 no fuso da máquina:

```cron
0 6 * * * cd /caminho/agropredict_universal && /caminho/agropredict_universal/.venv/bin/bash scripts/update_daily.sh >> /caminho/agropredict_universal/output/daily.log 2>&1
```

Em Render ou Railway, configure um serviço de tarefa agendada com o comando `python -m agropredict run --clients data/clientes.json --output output/reports` e periodicidade diária. Em Make.com, o cenário pode iniciar o mesmo comando em uma etapa de execução ou chamar um endpoint de wrapper hospedado; o MVP deliberadamente mantém os conectores e as regras dentro do pacote Python.

Quando a hospedagem já mantiver um worker contínuo, também é possível usar o intervalo definido em `runtime.daily_interval_seconds`:

```bash
python -m agropredict.scheduler --clients data/clientes.json --output output/reports
```

Esse modo é opcional; para serviços que oferecem tarefas agendadas, a execução única diária é preferível porque simplifica observabilidade e reinício.

## O que o relatório entrega

Cada cliente recebe uma saída com identificação, cultura, equipamento recomendado, `Next Best Action`, score de 0 a 100, temperatura, sinais componentes, relação de troca na unidade da cultura, script de abertura, três argumentos fortes por perfil, duas objeções priorizadas com resposta exata, checklist de diagnóstico e tabela de qualidade das fontes.

A relação de troca só é calculada quando há preço de equipamento e referência monetária por unidade. Para grãos e café, a unidade padrão é saca de 60 kg; para pecuária, arroba de 15 kg; para frutas, caixa de 20 kg; e para cana, toneladas de ATR. Esses fatores são parâmetros editáveis e devem ser substituídos pela convenção comercial usada pela operação.

## Testes

```bash
pytest -q
```

Os testes cobrem validação de configuração, round-trip do cache, aliases de cultura/perfil, escolha de `settlement` na resposta de futuros, parsing XML do CPTEC e presença das seções comerciais obrigatórias.

## Limitações importantes do MVP

A API de futuros da brapi.dev pode limitar contratos agrícolas a contas autenticadas. Nesse caso, o relatório marca a cotação como indisponível e mantém a referência manual do cadastro, se fornecida. A PAM do IBGE é anual e pode não refletir a safra corrente. Os feeds RSS podem mudar seus caminhos, por isso suas URLs e palavras-chave ficam em `config.json`. O resultado é uma ferramenta de priorização comercial, não uma recomendação agronômica, financeira ou de crédito.

## Referências

[1]: https://openweathermap.org/current "OpenWeather Current Weather Data"
[2]: https://servicos.cptec.inpe.br/XML/ "CPTEC/INPE Web Service XML"
[3]: https://docs.awesomeapi.com.br/api-de-moedas "AwesomeAPI — API de Cotações"
[4]: https://brapi.dev/docs/futuros "brapi.dev — Futuros"
[5]: https://apisidra.ibge.gov.br/ "API SIDRA/IBGE"
[6]: https://www.embrapa.br/en/noticias-rss "Embrapa RSS"
