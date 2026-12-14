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
   Group Privacy отключать не нужно: боту хватает мафия и кнопкидля дрля.
