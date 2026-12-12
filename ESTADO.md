# Aviso de Pix LivePix → Telegram

## O que é
Um servidor pequeno (Python, sem bibliotecas extras) no Render. A LivePix chama
`/webhook/<WEBHOOK_SECRET>` quando chega um Pix. O servidor busca o nome, o valor e a mensagem
na API da LivePix e manda tudo no Telegram na mesma hora.

## Onde fica
- Render: workspace **LIVEPIX**, serviço `livepix-telegram`, região Virginia (mais perto do Brasil) — https://livepix-telegram.onrender.com
- Código: `bot.py`
- UptimeRobot: ping em `https://<url-do-render>/` a cada 5 min, pra ele não dormir

## Variáveis no Render (Environment)
| Nome | O que é |
|---|---|
| LIVEPIX_CLIENT_ID | client_id do app da LivePix |
| LIVEPIX_CLIENT_SECRET | client_secret do app da LivePix (secreto) |
| TELEGRAM_TOKEN | token do @BotFather (secreto) |
| TELEGRAM_CHAT_ID | id do seu chat (se vazio, aparece no log como "CHAT ENCONTRADO") |
| WEBHOOK_SECRET | texto aleatório que faz parte do link do webhook |

## Links úteis
- `/` → responde "ok" (é o que o UptimeRobot usa)
- `/teste/<WEBHOOK_SECRET>` → manda uma mensagem de teste no Telegram

## Como funciona por dentro
- Ao ligar, o servidor cadastra o próprio webhook na LivePix (se ainda não estiver cadastrado).
- Não repete o aviso quando chegam juntos um evento de "pagamento" e um de "mensagem" do mesmo Pix.
- Se a API da LivePix falhar, ele avisa mesmo assim ("Pix recebido, veja no painel").
- Se o Telegram falhar, ele devolve erro e a LivePix tenta de novo (de 10 em 10 min).

## Onde parou
- [x] Código escrito e testado no PC (12/12/2026)
- [x] Repositório no GitHub: https://github.com/cinemattfilmes-tech/livepix-telegram
- [x] Serviço criado no Render (12/12/2026)
- [ ] Variáveis secretas colocadas no Render
- [ ] Webhook cadastrado e Pix de teste
- [ ] UptimeRobot configurado
