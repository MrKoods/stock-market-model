# Phone alerts

When the daily run suggests a paper trade, it can send a message to your phone with a Yes and a No button.
This is optional. Without it, use `smm waiting` and `smm answer ID yes`.

```
daily run  ->  n8n "SMM alert"    ->  Telegram message with buttons
daily run  <-  n8n "SMM answers"  <-  your button press
```

n8n only carries messages. The Python code decides what an answer may do: turn one waiting suggestion into one
paper trade. It can't place a real order.

## Set it up

1. In Telegram, message `@BotFather`, send `/newbot`, and copy the bot token.
2. Send your new bot any message, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the number at
   `message.from.id`. That is your chat id.
3. Make up a key of at least 20 characters. The daily run uses it to prove who it is to n8n.
4. Create `n8n.env` **outside this repository**:

   ```
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...
   SMM_N8N_KEY=...
   N8N_BLOCK_ENV_ACCESS_IN_NODE=false
   ```

5. Start n8n, reachable from this computer only:

   ```
   docker run -d --name n8n --restart unless-stopped -p 127.0.0.1:5678:5678 --env-file n8n.env -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n:2.50.3
   ```

6. Open http://localhost:5678, create the owner account, import `workflows/alert.json` and `workflows/answers.json`,
   and publish both.
7. Add these to this project's `.env`:

   ```
   SMM_ALERT_URL=http://localhost:5678/webhook/smm-alert
   SMM_ANSWER_URL=http://localhost:5678/webhook/smm-answers
   SMM_N8N_KEY=the same key
   ```

## What protects it

- Both addresses refuse a request without the right key, and refuse everything if the key is missing or short.
- Only presses from your chat id count.
- Each suggestion can be answered once, and expires after three days.
- If n8n or Telegram is down, the alert is kept and sent on the next run.
- Setting `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` lets workflows read the token, so don't share this n8n with other people.
- Telegram keeps button presses for 24 hours. If the daily run is off for longer than that, answer with `smm answer`.

## What was tested

On 2026-12-29 both workflows ran on n8n 2.50.3 (installed with npm) against a stand-in for Telegram. One alert went
out once, a stranger's press was ignored, the owner's press recorded one paper trade, a repeat did nothing, a wrong key
was refused, and a Telegram outage was reported as an error. The real Telegram service and the Docker command above
have not been tested.
