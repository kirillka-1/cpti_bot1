# CPTI Quiz & Vectoring Bot

Telegram-бот для квизов и векторинга сотрудников ЦПТИ.

## Структура проекта

```
cpti_bot/
├── bot/                    # Telegram бот (aiogram 3)
│   ├── config.py           # Конфигурация
│   ├── db.py               # Работа с БД
│   ├── keyboards.py        # Клавиатуры
│   ├── handlers.py         # Обработчики
│   ├── main.py             # Точка входа
│   └── .env.example        # Пример .env
├── admin_panel/            # Админ-панель (FastAPI)
│   ├── admin.py            # API и логика
│   └── templates/          # HTML шаблоны
├── schema.sql              # Схема БД
├── test_data.sql           # Тестовые данные
└── docker-compose.yml      # PostgreSQL + pgAdmin
```

## Быстрый старт

### 1. Запуск БД

```bash
docker-compose up -d
```

### 2. Настройка переменных окружения

```bash
# Скопируйте .env.example в .env и заполните
cp .env.example .env
# Отредактируйте .env, добавив BOT_TOKEN
```

### 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 4. Запуск бота

```bash
python bot/main.py
```

### 5. Запуск админ-панели

```bash
python admin_panel/admin.py
```

## Доступные сервисы

- **Telegram Bot**: `python bot/main.py` (polling mode)
- **Админ-панель**: http://localhost:8000/admin
- **pgAdmin**: http://localhost:5050 (admin@cpti.ru / admin)
- **PostgreSQL**: localhost:5432

## Функционал MVP

- [x] Квизы (выбор, прохождение, результаты)
- [x] Векторинг (5 вопросов, 3 рекомендации)
- [x] База знаний о ЦПТИ
- [x] Мой прогресс (статистика)
- [x] Настройки (интересы)
- [x] Админ-панель (статистика, загрузка квизов)

## Токен бота

Получить токен можно у @BotFather в Telegram.
