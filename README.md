# LYXITER-VENDAS-BOT

Bot de vendas para Discord, feito em Python com `discord.py` e banco SQLite local.

## O que já está preparado

- Quatro produtos separados: Proxy Android, Remote Android, Proxy iPhone e Remote iPhone.
- Um painel de compra por canal, publicado pelo comando `/painel`.
- Cliente escolhe duração e quantidade.
- O bot calcula o total e cria um canal privado para o pedido.
- O bot mostra a chave Pix configurada e recebe comprovantes enviados no canal.
- A administração confere o pagamento no aplicativo/extrato bancário e aprova manualmente.
- A entrega da key/licença continua manual, feita pelo administrador.

## Importante sobre pagamentos

Este bot **não confirma Pix automaticamente** e não acessa sua conta bancária. Um comprovante enviado pelo cliente não prova que o dinheiro caiu. Confira o recebimento no aplicativo do banco antes de usar `/aprovar_pagamento`.

Nunca coloque senha bancária, código de autenticação ou token privado do banco no bot.

## 1. Criar o bot no Discord

1. Entre em https://discord.com/developers/applications
2. Crie uma aplicação e adicione um Bot.
3. Copie o token do bot e guarde em local seguro.
4. Em OAuth2 > URL Generator, selecione `bot` e `applications.commands`.
5. Permissões recomendadas: View Channels, Send Messages, Embed Links, Attach Files, Read Message History, Manage Channels.
6. Abra o link gerado e convide o bot para seu servidor.

Não publique o token e não envie o token para ninguém.

## 2. Preparar no computador ou hospedagem

Requer Python 3.10 ou superior.

```bash
python -m pip install -r requirements.txt
```

Faça uma cópia de `.env.example` com o nome `.env` e preencha:

- `DISCORD_TOKEN`: token do bot.
- `ADMIN_USER_IDS`: seu ID numérico do Discord. Para mais de um, separe por vírgula.
- `DATABASE_PATH`: pode manter `lyxiter.db`.

Para descobrir seu ID do Discord, ative o Modo Desenvolvedor nas configurações do Discord, toque no seu perfil e escolha Copiar ID.

Inicie:

```bash
python bot.py
```

Mantenha o processo rodando para o bot ficar online.

## 3. Configurar no servidor

Use os comandos de barra (slash commands):

1. `/configurar_pix` — informe a chave Pix e o nome do recebedor.
2. `/preco` — defina o preço de cada produto e duração. Faça isso para os 12 planos (4 produtos x 3 durações).
3. Em cada canal de vendas, use `/painel` e escolha o produto daquele canal.

Durações disponíveis nesta versão: 7 dias, 15 dias e 30 dias.

## 4. Atender um pedido

- O cliente clica no botão do painel, escolhe duração e quantidade.
- O bot cria um canal privado e mostra os dados do pedido e a chave Pix.
- O cliente envia o comprovante nesse canal.
- Confira o pagamento no extrato do banco.
- Só depois use `/aprovar_pagamento` dentro do canal do pedido.
- Entregue a key manualmente e use `/fechar_pedido` quando terminar.

## Observações

- O banco SQLite fica no arquivo `lyxiter.db`. Faça backup dele.
- Para hospedagem 24 horas, use uma máquina/serviço que mantenha o processo ativo e reinicie após falhas.
- Não apague o banco de dados se quiser preservar preços e histórico de pedidos.
- Esta é uma primeira versão funcional de base. Teste em um servidor privado antes de usar com clientes.
