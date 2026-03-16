# handlers.py - Обработчики бота
import logging
import json
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from keyboards import *
from db import db

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

router = Router()


class QuizState(StatesGroup):
    in_quiz = State()
    current_question = State()
    answers = State()
    attempt_id = State()
    quiz_id = State()
    total_questions = State()
    correct_count = State()


class VectorState(StatesGroup):
    in_vector = State()
    current_question = State()
    answers = State()


# ============ СТАРТ И ГЛАВНОЕ МЕНЮ ============

@router.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    user = await db.get_or_create_user(message.from_user.id)
    await state.clear()
    
    await message.answer(
        "👋 <b>Добро пожаловать в CPTI Bot!</b>\n\n"
        "Я помогу вам:\n"
        "• Пройти квизы и проверить знания\n"
        "• Найти свое направление в ЦПТИ\n"
        "• Узнать больше о компании\n"
        "• Отследить свой прогресс\n\n"
        "Выберите раздел в меню:",
        reply_markup=main_menu_keyboard()
    )


@router.message(F.text == "📝 Квизы")
async def menu_quizzes(message: Message, state: FSMContext):
    await state.clear()
    quizzes = await db.get_active_quizzes()
    
    if not quizzes:
        await message.answer(
            "Пока нет доступных квизов.",
            reply_markup=main_menu_keyboard()
        )
        return
    
    await message.answer(
        "📝 <b>Выберите квиз:</b>",
        reply_markup=quizzes_keyboard(quizzes)
    )


@router.message(F.text == "🎯 Векторинг")
async def menu_vectoring(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎯 <b>Векторинг</b>\n\n"
        "Хотите узнать, какое направление в ЦПТИ подходит именно вам?\n"
        "Ответьте на несколько вопросов - и мы подберем рекомендации!",
        reply_markup=vector_start_keyboard()
    )


@router.message(F.text == "📚 О ЦПТИ")
async def menu_about(message: Message, state: FSMContext):
    await state.clear()
    content = await db.search_content()
    await message.answer(
        "📚 <b>База знаний о ЦПТИ</b>",
        reply_markup=content_keyboard(content)
    )


@router.message(F.text == "📊 Мой прогресс")
async def menu_progress(message: Message, state: FSMContext):
    await state.clear()
    user = await db.get_user(message.from_user.id)
    stats = await db.get_user_stats(message.from_user.id)
    attempts = await db.get_user_attempts(message.from_user.id, 5)
    
    text = f"📊 <b>Ваш прогресс</b>\n\n"
    text += f"Всего квизов пройдено: {stats['total_quizzes']}\n"
    text += f"Средний балл: {stats['avg_score']:.1f}%\n"
    text += f"Лучший результат: {stats['best_score']:.1f}%\n\n"
    
    if attempts:
        text += "<b>Последние попытки:</b>\n"
        for a in attempts:
            score = a.get('score', 0) or 0
            text += f"• {a['quiz_title']}: {score*100:.0f}%\n"
    else:
        text += "Вы еще не проходили квизы. Самое время начать!"
    
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(F.text == "⚙️ Настройки")
async def menu_settings(message: Message, state: FSMContext):
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await message.answer(
        f"⚙️ <b>Настройки</b>\n\n"
        f"Ваш ID: <code>{message.from_user.id}</code>\n"
        f"Роль: {user.get('role', 'user')}\n"
        f"Интересы: {user.get('interests') or 'не указаны'}",
        reply_markup=settings_keyboard()
    )


# ============ КВИЗЫ ============

@router.callback_query(F.data == "back_to_quizzes")
async def back_to_quizzes(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    quizzes = await db.get_active_quizzes()
    await callback.message.edit_text(
        "📝 <b>Выберите квиз:</b>",
        reply_markup=quizzes_keyboard(quizzes)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("quiz_") & ~F.data.in_({"quiz_next", "finish_quiz"}))
async def quiz_handler(callback: CallbackQuery, state: FSMContext):
    data = callback.data
    
    if data.count("_") == 1:
        quiz_id = int(data.split("_")[1])
        quiz = await db.get_quiz(quiz_id)
        
        if not quiz:
            await callback.answer("Квиз не найден", show_alert=True)
            return
        
        await callback.message.edit_text(
            f"📝 <b>{quiz['title']}</b>\n\n"
            f"Тема: {quiz.get('topic', 'общая')}\n"
            f"Сложность: {quiz.get('difficulty', 'средняя')}\n\n"
            "Выберите режим:",
            reply_markup=quiz_mode_keyboard(quiz_id)
        )
        await callback.answer()
    
    elif data.endswith("_quick") or data.endswith("_standard"):
        parts = data.split("_")
        quiz_id = int(parts[1])
        mode = parts[2]
        
        quiz = await db.get_quiz(quiz_id)
        if not quiz:
            await callback.answer("Квиз не найден", show_alert=True)
            return
        
        questions = await db.get_quiz_questions(quiz_id)
        if not questions:
            await callback.answer("В квизе нет вопросов", show_alert=True)
            return
        
        if mode == "quick":
            questions = questions[:5]
        
        user = await db.get_user(callback.from_user.id)
        attempt_id = await db.create_attempt(user['id'], quiz_id)
        
        await state.set_state(QuizState.in_quiz)
        await state.set_data({
            "attempt_id": attempt_id,
            "quiz_id": quiz_id,
            "questions": questions,
            "current_index": 0,
            "correct_count": 0,
            "total": len(questions)
        })
        
        await callback.message.edit_text(
            f"📝 <b>{quiz['title']}</b>\n\n"
            f"<b>Вопрос 1 из {len(questions)}</b>\n\n"
            f"{questions[0]['text']}",
            reply_markup=question_keyboard(questions[0]['options'])
        )
        await callback.answer()
    else:
        await callback.answer()


@router.callback_query(F.data.startswith("answer_"))
async def answer_question(callback: CallbackQuery, state: FSMContext):
    logger.info(f"=== ANSWER_QUESTION CALLED ===")
    logger.info(f"User: {callback.from_user.id}, Data: {callback.data}")
    
    data = await state.get_data()
    current_index = data.get("current_index", 0)
    questions = data.get("questions", [])
    
    logger.info(f"Current index: {current_index}, Questions count: {len(questions)}")
    logger.info(f"State data: {data}")
    
    if current_index >= len(questions):
        logger.warning("Current index >= questions count, returning")
        await callback.answer()
        return
    
    option_id = int(callback.data.split("_")[1])
    question = questions[current_index]
    
    logger.info(f"Option ID: {option_id}, Question: {question.get('text', 'N/A')}")
    
    is_correct = any(o['id'] == option_id and o['is_correct'] for o in question['options'])
    logger.info(f"Is correct: {is_correct}")
    
    if is_correct:
        data['correct_count'] = data.get('correct_count', 0) + 1
    
    correct_opt = next((o for o in question['options'] if o['is_correct']), None)
    explanation = question.get('explanation', '') or ''
    
    response = "✅ <b>Правильно!</b>" if is_correct else "❌ <b>Неправильно!</b>"
    if correct_opt:
        response += f"\nПравильный ответ: {correct_opt['text']}"
    if explanation:
        response += f"\n\n📖 {explanation}"
    
    logger.info(f"Sending response with continue keyboard")
    await callback.message.edit_text(response, reply_markup=quiz_continue_keyboard())
    await state.set_data(data)
    logger.info(f"State updated, new data: {data}")
    await callback.answer()


@router.callback_query(F.data == "finish_quiz")
async def finish_quiz_early(callback: CallbackQuery, state: FSMContext):
    logger.info(f"=== FINISH_QUIZ CALLED ===")
    data = await state.get_data()
    current_index = data.get("current_index", 0) + 1
    total = data.get("total", 1)
    correct = data.get("correct_count", 0)
    attempt_id = data.get("attempt_id")
    
    logger.info(f"Finishing quiz: attempt_id={attempt_id}, correct={correct}, answered={current_index}")
    
    score = correct / current_index if current_index > 0 else 0
    details_json = json.dumps({"correct": correct, "total": current_index, "finished_early": True})
    logger.info(f"Saving to DB: score={score}, details={details_json}")
    
    try:
        await db.finish_attempt(attempt_id, score, details_json)
        logger.info(f"Quiz finished successfully")
    except Exception as e:
        logger.error(f"Error saving quiz: {e}")
        raise
    
    percentage = score * 100
    
    await callback.message.answer(
        f"🎉 <b>Квиз завершен!</b>\n\n"
        f"Правильных ответов: {correct} из {current_index}\n"
        f"Ваш результат: {percentage:.0f}%",
        reply_markup=main_menu_keyboard()
    )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data == "quiz_next")
async def next_question(callback: CallbackQuery, state: FSMContext):
    logger.info(f"=== QUIZ_NEXT CALLED ===")
    logger.info(f"User: {callback.from_user.id}, Data: {callback.data}")
    
    data = await state.get_data()
    logger.info(f"State data: {data}")
    
    current_index = data.get("current_index", 0) + 1
    questions = data.get("questions", [])
    total = data.get("total", len(questions))
    
    logger.info(f"Current index: {current_index}, Total questions: {len(questions)}")
    
    if current_index >= len(questions):
        logger.info("Quiz finished - all questions answered")
        correct = data.get("correct_count", 0)
        score = correct / total if total > 0 else 0
        attempt_id = data.get("attempt_id")
        
        logger.info(f"Finishing attempt {attempt_id}, score: {score}")
        details_json = json.dumps({"correct": correct, "total": total})
        await db.finish_attempt(attempt_id, score, details_json)
        
        percentage = score * 100
        if percentage >= 80:
            result_text = "🌟 Отличный результат!"
        elif percentage >= 60:
            result_text = "👍 Хорошо!"
        else:
            result_text = "💪 Есть куда расти!"
        
        await callback.message.answer(
            f"🎉 <b>Квиз завершен!</b>\n\n"
            f"Правильных ответов: {correct} из {total}\n"
            f"Ваш результат: {percentage:.0f}%\n\n"
            f"{result_text}",
            reply_markup=main_menu_keyboard()
        )
        await state.clear()
    else:
        logger.info(f"Showing question {current_index + 1}")
        quiz = await db.get_quiz(data.get("quiz_id"))
        await callback.message.edit_text(
            f"📝 <b>{quiz['title']}</b>\n\n"
            f"<b>Вопрос {current_index + 1} из {len(questions)}</b>\n\n"
            f"{questions[current_index]['text']}",
            reply_markup=question_keyboard(questions[current_index]['options'])
        )
        await state.set_data({**data, "current_index": current_index})
    
    await callback.answer()


# ============ ВЕКТОРИНГ ============

vector_questions = [
    {
        "text": "Какой тип работы вам интересен?",
        "options": ["Экспертная", "Управленческая", "Проектная", "Аналитическая"]
    },
    {
        "text": "Что для вас важнее?",
        "options": ["Глубокие знания", "Работа с людьми", "Решение задач", "Данные и цифры"]
    },
    {
        "text": "Ваш текущий уровень?",
        "options": ["Новичок", "Специалист", "Руководитель"]
    },
    {
        "text": "Что хотите развивать?",
        "options": ["Технические навыки", "Мягкие навыки", "Стратегическое мышление"]
    },
    {
        "text": "Какая цель карьеры?",
        "options": ["Экспертиза", "Командная работа", "Собственный бизнес", "Стабильность"]
    }
]

vector_answers_map = {
    0: {0: "экспертная", 1: "управленческая", 2: "проектная", 3: "аналитическая"},
    1: {0: "экспертиза", 1: "люди", 2: "задачи", 3: "данные"},
    2: {0: "junior", 1: "middle", 2: "senior"},
    3: {0: "технические", 1: "мягкие", 2: "стратегия"},
    4: {0: "эксперт", 1: "лидер", 2: "предприниматель", 3: "стабильность"}
}


@router.callback_query(F.data == "vector_start")
async def vector_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(VectorState.in_vector)
    await state.set_data({
        "current_question": 0,
        "answers": []
    })
    
    q = vector_questions[0]
    await callback.message.edit_text(
        f"🎯 <b>Вопрос 1/{len(vector_questions)}</b>\n\n{q['text']}",
        reply_markup=vector_question_keyboard(0, q['options'])
    )
    await callback.answer()


@router.callback_query(F.data.startswith("vq_"), VectorState.in_vector)
async def vector_answer(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    parts = callback.data.split("_")
    q_num = int(parts[1])
    answer_idx = int(parts[2])
    
    answers = data.get("answers", [])
    answers.append(vector_answers_map.get(q_num, {}).get(answer_idx, ""))
    
    next_q = q_num + 1
    
    if next_q >= len(vector_questions):
        tracks = await recommend_tracks(answers)
        
        text = "🎯 <b>Ваши рекомендации</b>\n\n"
        for i, track in enumerate(tracks, 1):
            text += f"<b>{i}. {track['name']}</b>\n"
            text += f"{track['description']}\n\n"
            text += f"📌 Первые шаги:\n"
            for step in track['first_steps'][:3]:
                text += f"• {step}\n"
            text += f"\n👤 Контакт: {track['contacts']}\n\n"
            text += "—" * 20 + "\n\n"
        
        await callback.message.answer(text, reply_markup=main_menu_keyboard())
        
        user = await db.get_user(callback.from_user.id)
        await db.save_vector_result(callback.from_user.id, answers, tracks)
        
        await state.clear()
    else:
        q = vector_questions[next_q]
        await callback.message.edit_text(
            f"🎯 <b>Вопрос {next_q + 1}/{len(vector_questions)}</b>\n\n{q['text']}",
            reply_markup=vector_question_keyboard(next_q, q['options'])
        )
        await state.set_data({**data, "answers": answers, "current_question": next_q})
    
    await callback.answer()


async def recommend_tracks(answers: list) -> list[dict]:
    tracks = await db.get_vector_tracks()
    
    score = {}
    for track in tracks:
        score[track['id']] = 0
    
    keywords_map = {
        "экспертная": [1, 2],
        "управленческая": [4],
        "проектная": [1],
        "аналитическая": [3],
        "экспертиза": [1, 2],
        "люди": [4],
        "задачи": [1, 3],
        "данные": [3, 5],
        "технические": [1, 2, 3],
        "мягкие": [4, 6],
        "стратегия": [4],
        "эксперт": [1, 2],
        "лидер": [4],
        "junior": [1, 2, 3],
        "middle": [1, 2, 3, 4],
        "senior": [4, 6]
    }
    
    for answer in answers:
        for key, track_ids in keywords_map.items():
            if key in str(answer).lower():
                for tid in track_ids:
                    score[tid] = score.get(tid, 0) + 1
    
    sorted_tracks = sorted(tracks, key=lambda t: score.get(t['id'], 0), reverse=True)
    return sorted_tracks[:3]


# ============ БАЗА ЗНАНИЙ ============

@router.callback_query(F.data.startswith("content_"))
async def content_detail(callback: CallbackQuery):
    content_id = int(callback.data.split("_")[1])
    content = await db.search_content()
    item = next((c for c in content if c['id'] == content_id), None)
    
    if item:
        await callback.message.edit_text(
            f"📚 <b>{item['title']}</b>\n\n{item['body']}",
            reply_markup=back_keyboard("back_to_about")
        )
    await callback.answer()


@router.callback_query(F.data == "back_to_about")
async def back_to_about(callback: CallbackQuery):
    content = await db.search_content()
    await callback.message.edit_text(
        "📚 <b>База знаний о ЦПТИ</b>",
        reply_markup=content_keyboard(content)
    )
    await callback.answer()


# ============ ОБРАБОТЧИКИ НАСТРОЕК ============

@router.callback_query(F.data == "toggle_notifications")
async def toggle_notifications(callback: CallbackQuery):
    logger.info(f"=== TOGGLE_NOTIFICATIONS CALLED ===")
    user = await db.get_user(callback.from_user.id)
    settings_str = user.get('notify_settings_json', '{}') or '{}'
    try:
        current_settings = json.loads(settings_str) if isinstance(settings_str, str) else settings_str
    except:
        current_settings = {}
    current_enabled = current_settings.get('notifications', True)
    
    new_settings = {"notifications": not current_enabled}
    await db.update_user_settings(callback.from_user.id, new_settings)
    
    status = "включены" if not current_enabled else "выключены"
    await callback.answer(f"Уведомления {status}!")
    
    # Обновляем сообщение настроек
    await callback.message.edit_text(
        f"⚙️ <b>Настройки</b>\n\n"
        f"Ваш ID: <code>{callback.from_user.id}</code>\n"
        f"Роль: {user.get('role', 'user')}\n"
        f"Интересы: {user.get('interests') or 'не указаны'}\n"
        f"Уведомления: {status}",
        reply_markup=settings_keyboard()
    )


@router.callback_query(F.data == "set_interests")
async def set_interests(callback: CallbackQuery):
    await callback.message.edit_text(
        "📝 <b>Выберите ваши интересы:</b>",
        reply_markup=interests_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("interest_"))
async def toggle_interest(callback: CallbackQuery, state: FSMContext):
    interest = callback.data.split("_")[1]
    user = await db.get_user(callback.from_user.id)
    
    current_interests = user.get('interests', '') or ''
    interests_list = [i.strip() for i in current_interests.split(",") if i.strip()]
    
    if interest in interests_list:
        interests_list.remove(interest)
    else:
        interests_list.append(interest)
    
    new_interests = ", ".join(interests_list)
    await db.update_user_interests(callback.from_user.id, new_interests)
    
    await callback.message.edit_text(
        f"📝 <b>Ваши интересы:</b> {new_interests or 'не выбраны'}\n\nВыберите еще:",
        reply_markup=interests_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "interests_done")
async def interests_done(callback: CallbackQuery, state: FSMContext):
    user = await db.get_user(callback.from_user.id)
    await callback.message.answer(
        f"✅ Интересы сохранены: {user.get('interests', 'не выбраны')}",
        reply_markup=main_menu_keyboard()
    )
    await callback.answer()


# ============ НАВИГАЦИЯ ============

import logging

@router.callback_query(F.data.startswith("back_"))
async def handle_back(callback: CallbackQuery, state: FSMContext):
    logging.info(f"BACK BUTTON PRESSED: {callback.data}")
    print(f"BACK BUTTON PRESSED: {callback.data}")
    try:
        await callback.answer("Возврат в меню...")
    except Exception as e:
        print(f"Callback answer error: {e}")
    
    await state.clear()
    
    try:
        await callback.message.answer(
            "🏠 <b>Главное меню</b>\n\nВыберите раздел:",
            reply_markup=main_menu_keyboard()
        )
        print("Message sent successfully")
    except Exception as e:
        print(f"Message send error: {e}")
        logging.error(f"Message send error: {e}")


@router.message()
async def echo(message: Message, state: FSMContext):
    await message.answer(
        "Я не понял. Используйте меню:",
        reply_markup=main_menu_keyboard()
    )
