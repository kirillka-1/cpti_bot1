# keyboards.py - Клавиатуры бота
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(
        KeyboardButton(text="📝 Квизы"),
        KeyboardButton(text="🎯 Векторинг"),
        KeyboardButton(text="📚 О ЦПТИ"),
        KeyboardButton(text="📊 Мой прогресс"),
        KeyboardButton(text="⚙️ Настройки")
    )
    builder.adjust(2, 2, 1)
    return builder.as_markup(resize_keyboard=True)


def main_menu_inline_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(text="📝 Квизы", callback_data="menu_quizzes"),
        InlineKeyboardButton(text="🎯 Векторинг", callback_data="menu_vector"),
        InlineKeyboardButton(text="📚 О ЦПТИ", callback_data="menu_about"),
        InlineKeyboardButton(text="📊 Мой прогресс", callback_data="menu_progress"),
        InlineKeyboardButton(text="⚙️ Настройки", callback_data="menu_settings")
    )
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def quizzes_keyboard(quizzes: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for quiz in quizzes:
        builder.add(InlineKeyboardButton(
            text=f"{quiz['title']} ({quiz.get('difficulty', 'normal')})",
            callback_data=f"quiz_{quiz['id']}"
        ))
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    builder.adjust(1)
    return builder.as_markup()


def quiz_mode_keyboard(quiz_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(text="⚡ Быстрый (5 вопросов)", callback_data=f"quiz_{quiz_id}_quick"),
        InlineKeyboardButton(text="📖 Стандартный", callback_data=f"quiz_{quiz_id}_standard")
    )
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_quizzes"))
    builder.adjust(1)
    return builder.as_markup()


def question_keyboard(options: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for opt in options:
        builder.add(InlineKeyboardButton(
            text=opt['text'],
            callback_data=f"answer_{opt['id']}"
        ))
    builder.adjust(1)
    return builder.as_markup()


def interests_keyboard() -> InlineKeyboardMarkup:
    interests = [
        "проекты", "карьера", "обучение", "инновации",
        "продукты", "ИБ", "аналитика", "управление"
    ]
    builder = InlineKeyboardBuilder()
    for interest in interests:
        builder.add(InlineKeyboardButton(
            text=interest.capitalize(),
            callback_data=f"interest_{interest}"
        ))
    builder.add(InlineKeyboardButton(text="✅ Готово", callback_data="interests_done"))
    builder.adjust(2, 2, 2, 2, 1)
    return builder.as_markup()


def vector_start_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="🎯 Подобрать направление",
        callback_data="vector_start"
    ))
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    return builder.as_markup()


def vector_question_keyboard(question_num: int, options: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i, opt in enumerate(options):
        builder.add(InlineKeyboardButton(
            text=opt,
            callback_data=f"vq_{question_num}_{i}"
        ))
    return builder.as_markup()


def content_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.add(InlineKeyboardButton(
            text=item['title'],
            callback_data=f"content_{item['id']}"
        ))
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    builder.adjust(1)
    return builder.as_markup()


def settings_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="🔔 Уведомления", callback_data="toggle_notifications"))
    builder.add(InlineKeyboardButton(text="📝 Интересы", callback_data="set_interests"))
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    builder.adjust(1)
    return builder.as_markup()


def back_keyboard(callback: str = "back_to_main") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data=callback))
    return builder.as_markup()


def quiz_continue_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(text="▶️ Далее", callback_data="quiz_next"),
        InlineKeyboardButton(text="🏁 Завершить", callback_data="finish_quiz")
    )
    builder.adjust(2)
    return builder.as_markup()
