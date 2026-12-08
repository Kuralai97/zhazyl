# Иесіне Telegram хабарламасы

Жаңа жазылу, ауыстыру не бас тарту болғанда иесінің Telegram-ына хабар келеді. Telegram Bot API тегін.

## Қосу

1. Telegram-да @BotFather ботына `/newbot` деп жазып, бот жасау. Ол токен береді.
2. Жаңа ботқа кез келген хабарлама жазу.
3. Браузерде `https://api.telegram.org/bot<ТОКЕН>/getUpdates` ашу, `"chat":{"id":...}` санын көшіру.
4. GitHub: репо → Settings → Secrets and variables → Codespaces → New repository secret:
   `TELEGRAM_BOT_TOKEN` және `TELEGRAM_CHAT_ID`.
5. Codespace-ті қайта іске қосу.

Айнымалылар жоқ болса, сайт хабарламасыз жұмыс істей береді. Хабарлама жетпей қалса да, жазылу сақталады.
