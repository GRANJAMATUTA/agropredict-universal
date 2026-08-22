# Publicar o AgroPredict Universal sem custo

## Recomendação direta

Para o MVP atual, a combinação mais simples é **GitHub + Streamlit Community Cloud**. O código fica em um repositório GitHub e o arquivo `streamlit_app.py` é publicado diretamente como aplicativo Streamlit. A documentação oficial informa que o Community Cloud permite criar, publicar e gerenciar aplicativos gratuitamente e conectar repositórios públicos ou privados do GitHub [1].

A publicação gratuita é adequada para demonstração, validação com usuários e uso sob demanda. Ela não deve ser tratada como uma garantia de operação 24 horas, armazenamento persistente ou SLA. O painel começa em **Demonstração offline**; para dados reais, é necessário configurar os secrets das APIs no painel de configurações do aplicativo.

## Comparação das opções

| Opção | Custo dentro da faixa gratuita | Vantagens | Limitações | Veredito para este MVP |
|---|---|---|---|---|
| Streamlit Community Cloud | Zero para publicar e compartilhar o app | Integração nativa com GitHub, deploy simples e URL pública | Aplicativo gratuito é voltado a MVP/demonstração; o estado local não deve ser tratado como banco persistente | **Recomendado** |
| Hugging Face Spaces | CPU Basic aparece como custo horário zero, mas a documentação também informa restrições para Spaces que rodam com compute em contas pessoais | URL pública e ambiente com mais recursos | A disponibilidade do SDK gratuito precisa ser confirmada no momento da criação; Spaces públicos expõem o código | Alternativa, não primeira escolha |
| Render Free | Zero para determinados web services | Suporta Python e oferece URL pública | Suspende após 15 minutos sem tráfego, perde arquivos locais/SQLite ao suspender ou reiniciar e não é indicado para produção [3] | Bom para teste técnico, não para histórico diário |
| GitHub Actions | Workflows padrão são gratuitos em repositórios públicos; repositórios privados usam a quota do plano | Permite atualização diária com `schedule`/cron e pode regenerar arquivos | O workflow não é uma hospedagem web; precisa de um frontend como Streamlit Cloud | **Complemento recomendado para atualização diária** |

O [Hugging Face Spaces][2] informa que Spaces públicos são acessíveis por URL, que o CPU Basic é listado como gratuito e que secrets devem ser cadastrados no ambiente. A mesma documentação registra que Spaces que executam com compute podem exigir plano pago para contas pessoais; por isso não considero essa opção a rota mais previsível para o objetivo de custo zero.

O [Render Free][3] informa que web services gratuitos podem ser suspensos após 15 minutos sem tráfego e que alterações em arquivos locais, inclusive bancos SQLite, são perdidas quando o serviço reinicia, faz redeploy ou é suspenso. Por essa razão, ele não deve ser usado como armazenamento da carteira ou histórico do AgroPredict.

## Passo a passo recomendado

### 1. Criar o repositório

Crie um repositório no GitHub e envie o conteúdo do ZIP do projeto. Para dados comerciais reais, prefira um repositório **privado**. Nunca envie `data/clientes.json`, chaves de API, arquivos `.env` ou bancos SQLite para um repositório público.

Se o objetivo for somente demonstração, o repositório pode conter apenas `data/clientes.example.json`. Nesse caso, o aplicativo abrirá com a demonstração offline e o usuário poderá testar upload de uma carteira JSON pela barra lateral.

### 2. Conferir os arquivos essenciais

Na raiz do repositório precisam estar `streamlit_app.py`, `requirements.txt`, `config.json` e a pasta `agropredict/`. O pacote final já inclui `.streamlit/config.toml`, `.streamlit/secrets.toml.example`, `.github/workflows/ci.yml` e `.github/workflows/atualizacao-diaria.yml`. O `requirements.txt` já inclui `streamlit`, `pandas`, `requests` e `pytest`.

### 3. Publicar no Streamlit Community Cloud

Acesse [share.streamlit.io](https://share.streamlit.io), entre com a conta GitHub, escolha **Deploy an app**, selecione o repositório, a branch principal e o caminho `streamlit_app.py`. O serviço instalará automaticamente as dependências declaradas no `requirements.txt`.

Após a publicação, o aplicativo abrirá em uma URL `streamlit.app`. O painel já estará disponível em modo demonstração, com KPIs, ranking, filtros, abas de detalhe e relatório Markdown.

### 4. Cadastrar os secrets

Na configuração do aplicativo, abra **Settings → Secrets** e informe os tokens em formato TOML:

```toml
OPENWEATHER_API_KEY = "sua-chave-openweather"
BRAPI_TOKEN = "seu-token-brapi-se-houver"
AWESOMEAPI_KEY = "sua-chave-awesome-se-houver"
```

A documentação do Streamlit orienta usar secrets para tokens e chaves em vez de hard-code. Esses valores não devem ser colocados no `config.json`, no código ou em arquivos versionados [1].

Depois de salvar os secrets, reinicie o aplicativo. Na barra lateral, selecione **Carteira local** se o arquivo de clientes estiver no repositório privado, ou **Upload JSON** para carregar a carteira manualmente.

## Como manter os dados atualizados

### Opção A — atualização sob demanda, sem nenhum serviço adicional

O usuário abre o aplicativo e clica em **Atualizar dados agora**. O pipeline consulta as fontes configuradas, aplica o cache de 24 horas durante a vida da instância e recalcula score, temperatura, barter e relatório. Essa é a opção mais simples e não requer workflow adicional.

### Opção B — atualização automática diária com GitHub Actions

Para uma rotina diária sem manter um servidor ligado, use um workflow agendado no GitHub Actions. A documentação oficial informa que runners padrão são gratuitos para repositórios públicos; em repositórios privados, o GitHub Free inclui quota mensal de minutos [4]. O evento `schedule` usa sintaxe POSIX cron e os horários devem ser pensados em UTC [5].

O pacote final já contém `.github/workflows/atualizacao-diaria.yml`. Se preferir recriar o arquivo manualmente, use:


```yaml
name: Atualização diária AgroPredict

on:
  schedule:
    # 06:00 no horário de Brasília durante UTC-3.
    - cron: "0 9 * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  atualizar:
    runs-on: ubuntu-latest
    steps:
      - name: Baixar o código
        uses: actions/checkout@v4

      - name: Preparar Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Instalar dependências
        run: python -m pip install -r requirements.txt

      - name: Atualizar dados e gerar relatórios
        env:
          OPENWEATHER_API_KEY: ${{ secrets.OPENWEATHER_API_KEY }}
          BRAPI_TOKEN: ${{ secrets.BRAPI_TOKEN }}
          AWESOMEAPI_KEY: ${{ secrets.AWESOMEAPI_KEY }}
        run: |
          python -m agropredict validate-config
          python -m agropredict run \
            --config config.json \
            --clients data/clientes.json \
            --cache data/agropredict_cache.sqlite3 \
            --output output/reports

      - name: Publicar relatórios gerados
        run: |
          git config user.name "agropredict-bot"
          git config user.email "actions@users.noreply.github.com"
          git add -f output/reports
          git diff --cached --quiet && exit 0
          git commit -m "chore: atualização diária dos relatórios"
          git push
```

Esse workflow gera os arquivos Markdown diariamente. Para que o painel também mostre um **snapshot diário** sem consultar as APIs a cada abertura, será necessário acrescentar ao projeto um exportador JSON de oportunidades e fazer o Streamlit ler esse snapshot. A versão atual já oferece atualização sob demanda e geração de relatórios; o workflow acima é a base para automatizar a coleta.

## Cuidados com privacidade e confiabilidade

Dados de clientes, municípios associados a pessoas, preços negociados e informações comerciais não devem ser colocados em um repositório público. Se a carteira precisar ser privada, use repositório privado e controle o compartilhamento do aplicativo; alternativamente, mantenha a carteira fora do repositório e use o upload JSON da interface.

O SQLite incluído no projeto é um cache local, não um banco de produção. Em hospedagens gratuitas com filesystem efêmero, o cache pode desaparecer. Isso não impede o funcionamento do painel, mas reduz o benefício do cache e elimina histórico local. Para o MVP sem custo, trate os relatórios versionados no GitHub como artefatos e não como banco transacional.

As cotas das APIs externas continuam aplicáveis. Uma hospedagem gratuita não torna automaticamente ilimitadas as chamadas do OpenWeather, brapi.dev, AwesomeAPI, CPTEC/INPE ou feeds RSS. O próprio relatório marca fontes indisponíveis e evita fabricar cotações quando um conector falhar.

## Checklist final

| Item | Situação esperada |
|---|---|
| Código no GitHub | Repositório criado e branch principal definida |
| Dados comerciais | Fora de repositório público |
| Dependências | `requirements.txt` na raiz |
| App principal | `streamlit_app.py` |
| Secrets | Cadastrados nas configurações do Streamlit Cloud |
| Primeiro teste | Aplicativo abre em Demonstração offline |
| Dados reais | Carteira JSON e credenciais configuradas |
| Atualização diária | Manual ou workflow GitHub Actions |
| Persistência | Não depender de SQLite hospedado como banco definitivo |

## Referências

[1]: https://docs.streamlit.io/deploy/streamlit-community-cloud "Streamlit Community Cloud — documentação oficial"
[2]: https://huggingface.co/docs/hub/en/spaces-overview "Hugging Face Spaces — documentação oficial"
[3]: https://render.com/docs/free "Render — Deploy for Free"
[4]: https://docs.github.com/en/billing/concepts/product-billing/github-actions "GitHub Actions billing — documentação oficial"
[5]: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows "GitHub Actions events and schedule — documentação oficial"
