# Mafia Bot 🎭

Telegram-бот «Мафия» для групповых чатов. Python + aiogram 3.

## Файлы

```
main.py            — Telegram-часть (команды, кнопки, таймеры)
game.py            — правила игры (без Telegram)
stats.py           — статистика и рейтинг (SQLite)
settings.py        — настройки чатов (SQLite)
webapp/            — Mini App с играми (index.html, games.js)
tests/             — прогон сотен партий с подставным ботом
requirements.txt
assets/day.mp4     — ролик дня
assets/night.mp4   — ролик ночи
```

## Запуск

1. В @BotFather: `/newbot` → получи токен.
   Group Privacy отключать не нужно: боту хватает команд и кнопок.
2. Установи зависимости и запусти:

```bash
pip install -r requirements.txt
BOT_TOKEN=123:ABC python main.py
```

3. Добавь бота в группу и начни игру командой `/game`.

## Настройки (переменные окружения)

| Переменная | По умолчанию | Что делает |
|---|---|---|
