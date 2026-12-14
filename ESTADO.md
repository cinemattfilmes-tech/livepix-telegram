# Aviso de Pix LivePix → Telegram

## O que é
Um servidor pequeno (Python, sem bibliotecas extras) no Render. **Principal:** a cada 3 segundos ele
pergunta à LivePix se chegou Pix novo (mensagens e pagamentos) e avisa no Telegram. **Extra:** a LivePix também pode chamar
`/webhook/<WEBHOOK_SECRET>` quando chega um Pix. O servidor busca o nome, o valor e a mensagem
na API da LivePix e manda tudo no Telegram na mesma hora.

## Onde fica
- Render: workspace **LIVEPIX**, serviço `livepix-telegram`, região Virginia (mais perto do Brasil) — https://livepix-telegram.onrender.com
- Código: `bot.py`
- Ficar acordado: o próprio servidor visita `/` a cada 10 min (desde 14/12/2026). UptimeRobot em `https://livepix-telegram.onrender.com/` é reforço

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
- Nunca avisa Pix com mais de 30 min, e a memória de Pix avisados não vence por tempo (bug corrigido em 13/12/2026: antes ela vencia em 24h e repetia Pix antigos).
- Se a API da LivePix falhar, ele avisa mesmo assim ("Pix recebido, veja no painel").
- Se o Telegram falhar, ele devolve erro e a LivePix tenta de novo (de 10 em 10 min).

## Onde parou
- [x] Código escrito e testado no PC (12/12/2026)
- [x] Repositório no GitHub: https://github.com/cinemattfilmes-tech/livepix-telegram
- [x] Serviço criado no Render (12/12/2026)
- [x] Variáveis secretas colocadas no Render (TELEGRAM_CHAT_ID=8441312863 do chat CINEMATT)
- [x] Troquei pra consulta a cada 3s, porque a LivePix devolve 429 ao cadastrar webhook (limite 10/hora). WEBHOOK_ID=manual no Render faz o servidor não tentar cadastrar. Script `registrar_webhook.py` cadastra do PC se quiser
- [x] Pix de teste real em 12/12/2026: aviso chegou na hora, sem duplicar (webhook continua não cadastrado; não precisa)
- [ ] UptimeRobot configurado
- [x] 14/12/2026: Pix de R$12 às 15:57 não foi avisado. O servidor estava dormindo (levou 22s pra acordar). Correção: auto-visita a cada 10 min + ao ligar avisa Pix dos últimos 15 min com "⏰ aviso atrasado"
- [x] 14/12/2026: monitores do UptimeRobot usavam HEAD, e o Render não acordava os servidores com isso (LivePix fora 13:30–16:07, cinemattybot 15:24–16:13). Trocados para GET (livepix, cinemattybot, post-bot, animes). UptimeRobot conectado como MCP no app.
