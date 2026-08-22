# AgroPredict Universal — Relatório Comercial

> **Uso interno de vendas.** Este documento é uma recomendação determinística baseada nos dados coletados, no cadastro do cliente e nos parâmetros de `config.json`. Valores ausentes estão marcados como **N/D** e devem ser confirmados antes de uma proposta.

## 1. Identificação

| Campo | Valor |
|---|---|
| Cliente | **João Ribeiro** |
| Município/UF | **Sorriso/MT** |
| Perfil | **Pragmático** |
| ID | `cliente-demo-001` |
| Área cadastrada | 2.400 ha |
| Equipamento atual | tractor |

## 2. Segmentação e próxima ação

| Campo | Recomendação |
|---|---|
| Cultura principal | **Grãos** |
| Produto considerado | soja |
| Equipamento recomendado | **Plantadeira de alta capacidade e precisão** |
| Next Best Action | **Diagnosticar capacidade de plantio, janela operacional e custo de parada** |
| Fase operacional | plantio |

## 3. Temperatura da oportunidade

# Quente · 94,6/100

**Leitura executiva:** a oportunidade foi classificada como **quente** pelo cruzamento dos sinais de vida útil, produção regional, clima, mercado e proximidade da janela operacional.

### Sinais usados no score

- trator de 250 cv com 9.400 h frente a 10.000 h críticas
- PAM/IBGE registra 2.788.000 t de soja em 820.000 ha
- chuva observada de 7,2 mm/h e umidade de 72%
- contrato SJCQ26 a 137,40 (+1.20% no período)
- faltam 14 dias para a janela de plantio, abaixo do alerta configurado de 21 dias

| Componente | Score ponderado |
|---|---:|
| Vida útil / horas críticas | 28,2 |
| Produção regional | 16,4 |
| Janela climática | 20,0 |
| Mercado | 15,0 |
| Timing de plantio/colheita | 15,0 |
| **Total** | **94,6** |

## 4. Relação de troca atualizada — Barter

| Indicador | Valor |
|---|---:|
| Unidade da cultura | **sacas** |
| Cotação de referência | **R$ 137,40 por unidade** |
| Fonte da cotação | demonstração ilustrativa |
| Preço do equipamento informado | R$ 2.100.000,00 |
| Investimento equivalente | **15.283,8 sacas** |
| Economia anual estimada | R$ 350.000,00 |
| Economia anual equivalente | 2.547,3 sacas |
| Payback simples | 6,0 anos |

> **Nota de precisão:** contratos B3 de commodities podem exigir token/plano e podem ser cotados em preço de contrato. O sistema só converte para a unidade de barter quando existe uma referência monetária configurada ou retornada pela fonte; caso contrário, mantém **N/D** em vez de fabricar uma equivalência.

## 5. 🚀 Script de abordagem — o que falar na ligação

> Bom dia, João Ribeiro. Eu estou acompanhando os dados de Sorriso/MT: a PAM do IBGE indica 2.788.000 toneladas produzidas, 820.000 ha colhidos no período 2024 e o clima local está chuva moderada, 28,4 °C, chuva de 7,2 mm/h e umidade de 72%. Como faltam 14 dias para a janela de plantio, quero comparar em poucos minutos o custo de manter a máquina atual com o ganho de capacidade e disponibilidade de uma solução de Grãos. Se os números não fecharem, paramos por aqui; se fecharem, o senhor terá uma decisão baseada em dados.

**Pergunta de diagnóstico para avançar:** “Quantas horas e hectares o senhor precisa cobrir na janela crítica, e qual foi o custo real da última parada ou perda de capacidade?”

## 6. 🎯 Os 3 argumentos mais fortes

1. **Converter a economia operacional em sacas por hectare usando o barter do dia.**
2. **Reduzir combustível e manutenção por hectare ao fazer mais área dentro da janela.**
3. **Diluir o custo fixo da fazenda em mais hectares produtivos e medir o payback.**

## 7. 🛡️ Guia de objeções — como rebater

### 1. Clima/Incerteza

> **Cliente:** “O tempo está instável; não vou investir agora.”

**Resposta exata sugerida:** A instabilidade aumenta o valor de uma máquina com capacidade e disponibilidade. Os dados locais indicam chuva moderada. Quando a janela abrir, a capacidade adicional permite executar mais área em menos tempo e reduzir o risco de perder o momento agronômico.

### 2. Custo/Preço

> **Cliente:** “A máquina está muito cara.”

**Resposta exata sugerida:** Vamos tirar a conversa do preço nominal e converter o investimento em sacas. Com a referência de R$ 137,40 por sacas, o valor equivale a aproximadamente 15.283,8 sacas. A pergunta decisiva é quanto a máquina atual continua custando em horas improdutivas, combustível e perdas de capacidade por safra, além do valor deixado no campo por perda de capacidade.

## 8. Checklist de manejo e próximos passos

| Ordem | Ação do vendedor | Evidência a confirmar |
|---:|---|---|
| 1 | Confirmar horas reais, potência e tipo de máquina | Horímetro, motor e trilha quando aplicável |
| 2 | Validar área e janela de plantio/colheita | Calendário do cliente e dias restantes |
| 3 | Substituir referências N/D por cotação e proposta do dia | Barter, preço, financiamento e condição comercial |
| 4 | Quantificar custo da inação | Combustível, manutenção, perdas, terceirização e parada |
| 5 | Agendar demonstração ou visita técnica | Área, talhão e condição operacional |

## 9. Qualidade e rastreabilidade dos dados

| Fonte | Status | Cache | Evidência principal |
|---|---|---:|---|
| openweather | OK | não | chuva moderada |
| cptec | OK | não | dados coletados |
| awesomeapi | OK | não | dados coletados |
| brapi | OK | não | SJC SJCQ26 |
| ibge_pam | OK | não | período 2024 |
| rss | OK | não | 3 itens filtrados |

**Gerado em:** 22/08/2026 19:54 UTC  
**Configuração:** `config.json`  
**Versão do projeto:** AgroPredict Universal 0.1.0

### Referências técnicas

[1]: https://openweathermap.org/current "OpenWeather Current Weather Data"
[2]: https://servicos.cptec.inpe.br/XML/ "CPTEC/INPE Web Service XML"
[3]: https://docs.awesomeapi.com.br/api-de-moedas "AwesomeAPI — API de Cotações"
[4]: https://brapi.dev/docs/futuros "brapi.dev — Futuros"
[5]: https://apisidra.ibge.gov.br/ "API SIDRA/IBGE"
[6]: https://www.embrapa.br/en/noticias-rss "Embrapa RSS"
