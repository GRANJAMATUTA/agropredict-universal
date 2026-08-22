# Hospedagem gratuita consultada

## Streamlit Community Cloud
Fonte: https://docs.streamlit.io/deploy/streamlit-community-cloud

A documentação oficial informa que é possível criar, publicar e gerenciar aplicativos Streamlit gratuitamente, conectando a conta diretamente a repositórios GitHub públicos ou privados. O fluxo recomendado é publicar o arquivo principal do aplicativo a partir de um repositório GitHub e configurar dependências no repositório.

## Hugging Face Spaces
Fonte: https://huggingface.co/docs/hub/en/spaces-overview

A documentação atual informa que Spaces públicos podem ser acessados por URL e que o hardware CPU Basic tem custo horário zero, mas também registra que Spaces que rodam com compute, incluindo Docker, podem exigir plano pago para contas pessoais; a disponibilidade do SDK e da conta precisa ser confirmada no momento da criação. A documentação também recomenda cadastrar tokens como Secrets/variáveis e não hard-code.

## Render
Fonte: https://render.com/docs/free

O plano Free é relevante como alternativa, mas o serviço pode suspender instâncias inativas e não deve ser tratado como armazenamento persistente. Para o AgroPredict, isso significa que o SQLite local pode ser perdido após redeploy/suspensão e não é apropriado para persistir histórico crítico. O custo zero é mais adequado para demonstração do que para garantir uma rotina diária confiável.

## GitHub Actions
Fontes: https://docs.github.com/en/billing/concepts/product-billing/github-actions e https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows

A documentação informa que o uso de runners padrão hospedados pelo GitHub é gratuito em repositórios públicos. Em repositórios privados, o GitHub Free inclui uma quota mensal de minutos; uso acima da quota pode ser cobrado. O evento `schedule` permite executar workflows com sintaxe POSIX cron, e os horários dos workflows devem ser definidos considerando UTC.
