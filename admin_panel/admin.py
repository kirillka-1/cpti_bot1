# admin.py - Полная админ-панель для CPTI Bot

from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
import asyncpg
import pandas as pd
from datetime import datetime, timedelta
import os
import json
from typing import Optional

# Создаем приложение
app = FastAPI(title="CPTI Bot Admin Panel")

# Подключаем шаблоны
import os
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "admin_panel", "templates"))

# Данные для подключения к базе
import os
from dotenv import load_dotenv
load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "cpti_bot"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres")
}

# ===========================================
# 1. СТРАНИЦА ВХОДА
# ===========================================

@app.get("/admin", response_class=HTMLResponse)
async def admin_login(request: Request):
    """Страница входа в админку"""
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/admin/login")
async def admin_login_post(password: str = Form(...)):
    """Проверка пароля"""
    if password == "admin123":  # Можно сменить пароль
        response = RedirectResponse("/admin/dashboard", status_code=302)
        response.set_cookie(key="admin_auth", value="true")
        return response
    return RedirectResponse("/admin?error=1", status_code=302)

# ===========================================
# 2. ГЛАВНЫЙ ДАШБОРД С РАСШИРЕННОЙ СТАТИСТИКОЙ
# ===========================================

@app.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    """Главная страница со статистикой"""
    
    # Проверка авторизации
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        # Подключаемся к базе
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # 1. Базовая статистика
        users_count = await conn.fetchval("SELECT COUNT(*) FROM users")
        quizzes_count = await conn.fetchval("SELECT COUNT(*) FROM quizzes WHERE is_active = true")
        attempts_count = await conn.fetchval("SELECT COUNT(*) FROM attempts")
        
        # 2. DAU/WAU/MAU (активные пользователи)
        dau = await conn.fetchval("""
            SELECT COUNT(DISTINCT user_id) 
            FROM attempts 
            WHERE finished_at > NOW() - INTERVAL '1 day'
        """)
        
        wau = await conn.fetchval("""
            SELECT COUNT(DISTINCT user_id) 
            FROM attempts 
            WHERE finished_at > NOW() - INTERVAL '7 days'
        """)
        
        mau = await conn.fetchval("""
            SELECT COUNT(DISTINCT user_id) 
            FROM attempts 
            WHERE finished_at > NOW() - INTERVAL '30 days'
        """)
        
        # 3. Воронка конверсии
        total_users = users_count or 0
        users_with_profile = await conn.fetchval("""
            SELECT COUNT(*) FROM users WHERE interests IS NOT NULL
        """) or 0
        users_with_attempts = await conn.fetchval("""
            SELECT COUNT(DISTINCT user_id) FROM attempts
        """) or 0
        
        # 4. Популярные квизы (топ-5)
        popular_quizzes = await conn.fetch("""
            SELECT 
                q.title,
                COUNT(a.id) as attempts_count
            FROM quizzes q
            LEFT JOIN attempts a ON q.id = a.quiz_id
            GROUP BY q.id, q.title
            ORDER BY attempts_count DESC
            LIMIT 5
        """)
        
        # 5. Статистика по дням (последние 7 дней)
        daily_stats = await conn.fetch("""
            SELECT 
                DATE(finished_at) as date,
                COUNT(*) as attempts,
                COUNT(DISTINCT user_id) as users
            FROM attempts
            WHERE finished_at > NOW() - INTERVAL '7 days'
            GROUP BY DATE(finished_at)
            ORDER BY date DESC
        """)
        
        await conn.close()
        
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "users": users_count or 0,
            "quizzes": quizzes_count or 0,
            "attempts": attempts_count or 0,
            "dau": dau or 0,
            "wau": wau or 0,
            "mau": mau or 0,
            "users_with_profile": users_with_profile,
            "users_with_attempts": users_with_attempts,
            "total_users": total_users,
            "popular_quizzes": popular_quizzes,
            "daily_stats": daily_stats
        })
    
    except Exception as e:
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "error": str(e),
            "users": 0,
            "quizzes": 0,
            "attempts": 0,
            "dau": 0,
            "wau": 0,
            "mau": 0,
            "users_with_profile": 0,
            "users_with_attempts": 0,
            "total_users": 0,
            "popular_quizzes": [],
            "daily_stats": []
        })

# ===========================================
# 3. УПРАВЛЕНИЕ КВИЗАМИ (ПОЛНЫЙ CRUD)
# ===========================================

@app.get("/admin/quizzes", response_class=HTMLResponse)
async def admin_quizzes(request: Request):
    """Список всех квизов"""
    
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # Получаем все квизы с дополнительной информацией
        quizzes = await conn.fetch("""
            SELECT 
                q.*,
                COUNT(DISTINCT qst.id) as questions_count,
                COUNT(DISTINCT a.id) as attempts_count,
                COALESCE(AVG(a.score) * 100, 0) as avg_score
            FROM quizzes q
            LEFT JOIN questions qst ON q.id = qst.quiz_id
            LEFT JOIN attempts a ON q.id = a.quiz_id
            GROUP BY q.id
            ORDER BY q.id DESC
        """)
        
        await conn.close()
        
        return templates.TemplateResponse("quizzes.html", {
            "request": request,
            "quizzes": quizzes
        })
    
    except Exception as e:
        return templates.TemplateResponse("quizzes.html", {
            "request": request,
            "error": str(e),
            "quizzes": []
        })

@app.get("/admin/quiz/create", response_class=HTMLResponse)
async def admin_quiz_create_form(request: Request):
    """Форма создания нового квиза"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    return templates.TemplateResponse("quiz_form.html", {
        "request": request,
        "quiz": None,
        "action": "create"
    })

@app.post("/admin/quiz/create")
async def admin_quiz_create(
    request: Request,
    title: str = Form(...),
    topic: str = Form(...),
    difficulty: str = Form(...),
    tags: str = Form("")
):
    """Создание нового квиза"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        quiz_id = await conn.fetchval("""
            INSERT INTO quizzes (title, topic, difficulty, tags, is_active)
            VALUES ($1, $2, $3, $4, true)
            RETURNING id
        """, title, topic, difficulty, tags)
        await conn.close()
        
        return RedirectResponse(f"/admin/quiz/{quiz_id}", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("quiz_form.html", {
            "request": request,
            "error": str(e),
            "quiz": {"title": title, "topic": topic, "difficulty": difficulty, "tags": tags},
            "action": "create"
        })

@app.get("/admin/quiz/{quiz_id}", response_class=HTMLResponse)
async def admin_quiz_detail(request: Request, quiz_id: int):
    """Детальная страница квиза"""
    
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # Информация о квизе
        quiz = await conn.fetchrow("SELECT * FROM quizzes WHERE id = $1", quiz_id)
        if not quiz:
            return HTMLResponse(content="Квиз не найден", status_code=404)
        
        # Вопросы квиза
        questions = await conn.fetch("""
            SELECT 
                q.*,
                json_agg(json_build_object(
                    'id', o.id,
                    'text', o.text,
                    'is_correct', o.is_correct
                ) ORDER BY o.id) as options
            FROM questions q
            LEFT JOIN options o ON q.id = o.question_id
            WHERE q.quiz_id = $1
            GROUP BY q.id
            ORDER BY q."order"
        """, quiz_id)
        
        # Статистика по квизу
        stats = await conn.fetchrow("""
            SELECT 
                COUNT(*) as total_attempts,
                COUNT(DISTINCT user_id) as unique_users,
                AVG(score) * 100 as avg_score,
                MAX(score) * 100 as max_score,
                MIN(score) * 100 as min_score
            FROM attempts
            WHERE quiz_id = $1
        """, quiz_id)
        
        await conn.close()
        
        return templates.TemplateResponse("quiz_detail.html", {
            "request": request,
            "quiz": quiz,
            "questions": questions,
            "stats": stats or {
                "total_attempts": 0,
                "unique_users": 0,
                "avg_score": 0,
                "max_score": 0,
                "min_score": 0
            }
        })
    
    except Exception as e:
        return HTMLResponse(content=f"Ошибка: {str(e)}", status_code=500)

@app.get("/admin/quiz/{quiz_id}/edit", response_class=HTMLResponse)
async def admin_quiz_edit_form(request: Request, quiz_id: int):
    """Форма редактирования квиза"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        quiz = await conn.fetchrow("SELECT * FROM quizzes WHERE id = $1", quiz_id)
        await conn.close()
        
        if not quiz:
            return HTMLResponse(content="Квиз не найден", status_code=404)
        
        return templates.TemplateResponse("quiz_form.html", {
            "request": request,
            "quiz": quiz,
            "action": "edit"
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.post("/admin/quiz/{quiz_id}/edit")
async def admin_quiz_edit(
    request: Request,
    quiz_id: int,
    title: str = Form(...),
    topic: str = Form(...),
    difficulty: str = Form(...),
    tags: str = Form(""),
    is_active: bool = Form(False)
):
    """Сохранение изменений квиза"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        await conn.execute("""
            UPDATE quizzes 
            SET title = $1, topic = $2, difficulty = $3, tags = $4, is_active = $5
            WHERE id = $6
        """, title, topic, difficulty, tags, is_active, quiz_id)
        await conn.close()
        
        return RedirectResponse(f"/admin/quiz/{quiz_id}", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("quiz_form.html", {
            "request": request,
            "error": str(e),
            "quiz": {"id": quiz_id, "title": title, "topic": topic, "difficulty": difficulty, "tags": tags, "is_active": is_active},
            "action": "edit"
        })

@app.post("/admin/quiz/{quiz_id}/delete")
async def admin_quiz_delete(request: Request, quiz_id: int):
    """Удаление квиза"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        await conn.execute("DELETE FROM quizzes WHERE id = $1", quiz_id)
        await conn.close()
        
        return RedirectResponse("/admin/quizzes", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

# ===========================================
# 4. УПРАВЛЕНИЕ ВОПРОСАМИ
# ===========================================

@app.get("/admin/quiz/{quiz_id}/question/create", response_class=HTMLResponse)
async def admin_question_create_form(request: Request, quiz_id: int):
    """Форма создания вопроса"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    return templates.TemplateResponse("question_form.html", {
        "request": request,
        "quiz_id": quiz_id,
        "question": None,
        "action": "create"
    })

@app.post("/admin/quiz/{quiz_id}/question/create")
async def admin_question_create(
    request: Request,
    quiz_id: int,
    type: str = Form(...),
    text: str = Form(...),
    explanation: str = Form(""),
    order: int = Form(...)
):
    """Создание вопроса"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        question_id = await conn.fetchval("""
            INSERT INTO questions (quiz_id, type, text, explanation, "order")
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id
        """, quiz_id, type, text, explanation, order)
        await conn.close()
        
        return RedirectResponse(f"/admin/question/{question_id}/options", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("question_form.html", {
            "request": request,
            "error": str(e),
            "quiz_id": quiz_id,
            "question": {"type": type, "text": text, "explanation": explanation, "order": order},
            "action": "create"
        })

@app.get("/admin/question/{question_id}/edit", response_class=HTMLResponse)
async def admin_question_edit_form(request: Request, question_id: int):
    """Форма редактирования вопроса"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        question = await conn.fetchrow("SELECT * FROM questions WHERE id = $1", question_id)
        await conn.close()
        
        if not question:
            return HTMLResponse(content="Вопрос не найден", status_code=404)
        
        return templates.TemplateResponse("question_form.html", {
            "request": request,
            "quiz_id": question['quiz_id'],
            "question": question,
            "action": "edit"
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.post("/admin/question/{question_id}/edit")
async def admin_question_edit(
    request: Request,
    question_id: int,
    type: str = Form(...),
    text: str = Form(...),
    explanation: str = Form(""),
    order: int = Form(...)
):
    """Сохранение изменений вопроса"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        quiz_id = await conn.fetchval("""
            UPDATE questions 
            SET type = $1, text = $2, explanation = $3, "order" = $4
            WHERE id = $5
            RETURNING quiz_id
        """, type, text, explanation, order, question_id)
        await conn.close()
        
        return RedirectResponse(f"/admin/quiz/{quiz_id}", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.post("/admin/question/{question_id}/delete")
async def admin_question_delete(request: Request, question_id: int):
    """Удаление вопроса"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        quiz_id = await conn.fetchval("SELECT quiz_id FROM questions WHERE id = $1", question_id)
        await conn.execute("DELETE FROM questions WHERE id = $1", question_id)
        await conn.close()
        
        return RedirectResponse(f"/admin/quiz/{quiz_id}", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.get("/admin/question/{question_id}/options", response_class=HTMLResponse)
async def admin_options_form(request: Request, question_id: int):
    """Управление вариантами ответов"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        question = await conn.fetchrow("SELECT * FROM questions WHERE id = $1", question_id)
        options = await conn.fetch("SELECT * FROM options WHERE question_id = $1 ORDER BY id", question_id)
        await conn.close()
        
        return templates.TemplateResponse("options_form.html", {
            "request": request,
            "question": question,
            "options": options
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.post("/admin/question/{question_id}/options")
async def admin_options_save(
    request: Request,
    question_id: int,
    option_ids: list[int] = Form(...),
    option_texts: list[str] = Form(...),
    correct: int = Form(...)
):
    """Сохранение вариантов ответов"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # Удаляем старые варианты
        await conn.execute("DELETE FROM options WHERE question_id = $1", question_id)
        
        # Добавляем новые
        for i, (opt_id, opt_text) in enumerate(zip(option_ids, option_texts)):
            if opt_text.strip():
                is_correct = (i == correct)
                await conn.execute("""
                    INSERT INTO options (question_id, text, is_correct)
                    VALUES ($1, $2, $3)
                """, question_id, opt_text, is_correct)
        
        quiz_id = await conn.fetchval("SELECT quiz_id FROM questions WHERE id = $1", question_id)
        await conn.close()
        
        return RedirectResponse(f"/admin/quiz/{quiz_id}", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

# ===========================================
# 5. ЗАГРУЗКА КВИЗОВ ЧЕРЕЗ EXCEL
# ===========================================

@app.post("/admin/upload-quiz")
async def admin_upload_quiz(file: UploadFile = File(...)):
    """Загрузка квиза из Excel файла"""
    
    try:
        # Читаем Excel файл
        df = pd.read_excel(file.file)
        
        # Проверяем структуру
        required_columns = ['quiz_title', 'quiz_topic', 'type', 'question']
        for col in required_columns:
            if col not in df.columns:
                return {"status": "error", "message": f"Нет колонки {col}"}
        
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # Создаем квиз
        quiz_id = await conn.fetchval("""
            INSERT INTO quizzes (title, topic, difficulty, is_active)
            VALUES ($1, $2, $3, true)
            RETURNING id
        """, 
            df.iloc[0]['quiz_title'], 
            df.iloc[0]['quiz_topic'],
            df.iloc[0].get('difficulty', 'easy')
        )
        
        # Добавляем вопросы
        for idx, row in df.iterrows():
            question_id = await conn.fetchval("""
                INSERT INTO questions (quiz_id, type, text, explanation, "order")
                VALUES ($1, $2, $3, $4, $5)
                RETURNING id
            """, 
                quiz_id, 
                row['type'], 
                row['question'],
                row.get('explanation', ''),
                idx
            )
            
            # Добавляем варианты ответов (до 4 вариантов)
            for i in range(1, 5):
                opt_col = f'option{i}'
                if opt_col in row and pd.notna(row[opt_col]):
                    is_correct = False
                    if 'correct' in row:
                        if isinstance(row['correct'], str):
                            is_correct = row['correct'] == f'option{i}'
                        elif isinstance(row['correct'], int):
                            is_correct = i == row['correct']
                    
                    await conn.execute("""
                        INSERT INTO options (question_id, text, is_correct)
                        VALUES ($1, $2, $3)
                    """, question_id, row[opt_col], is_correct)
        
        await conn.close()
        
        return {"status": "success", "message": f"Квиз #{quiz_id} успешно загружен!"}
    
    except Exception as e:
        return {"status": "error", "message": str(e)}

# ===========================================
# 6. УПРАВЛЕНИЕ СТАТЬЯМИ БАЗЫ ЗНАНИЙ
# ===========================================

@app.get("/admin/content", response_class=HTMLResponse)
async def admin_content_list(request: Request):
    """Список всех статей"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        articles = await conn.fetch("SELECT * FROM content_items ORDER BY id DESC")
        await conn.close()
        
        return templates.TemplateResponse("content_list.html", {
            "request": request,
            "articles": articles
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.get("/admin/content/create", response_class=HTMLResponse)
async def admin_content_create_form(request: Request):
    """Форма создания статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    return templates.TemplateResponse("content_form.html", {
        "request": request,
        "article": None,
        "action": "create"
    })

@app.post("/admin/content/create")
async def admin_content_create(
    request: Request,
    type: str = Form(...),
    title: str = Form(...),
    body: str = Form(...),
    tags: str = Form("")
):
    """Создание статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        article_id = await conn.fetchval("""
            INSERT INTO content_items (type, title, body, tags)
            VALUES ($1, $2, $3, $4)
            RETURNING id
        """, type, title, body, tags)
        await conn.close()
        
        return RedirectResponse(f"/admin/content/{article_id}", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("content_form.html", {
            "request": request,
            "error": str(e),
            "article": {"type": type, "title": title, "body": body, "tags": tags},
            "action": "create"
        })

@app.get("/admin/content/{article_id}", response_class=HTMLResponse)
async def admin_content_detail(request: Request, article_id: int):
    """Детальная страница статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        article = await conn.fetchrow("SELECT * FROM content_items WHERE id = $1", article_id)
        await conn.close()
        
        if not article:
            return HTMLResponse(content="Статья не найдена", status_code=404)
        
        return templates.TemplateResponse("content_detail.html", {
            "request": request,
            "article": article
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.get("/admin/content/{article_id}/edit", response_class=HTMLResponse)
async def admin_content_edit_form(request: Request, article_id: int):
    """Форма редактирования статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        article = await conn.fetchrow("SELECT * FROM content_items WHERE id = $1", article_id)
        await conn.close()
        
        if not article:
            return HTMLResponse(content="Статья не найдена", status_code=404)
        
        return templates.TemplateResponse("content_form.html", {
            "request": request,
            "article": article,
            "action": "edit"
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.post("/admin/content/{article_id}/edit")
async def admin_content_edit(
    request: Request,
    article_id: int,
    type: str = Form(...),
    title: str = Form(...),
    body: str = Form(...),
    tags: str = Form("")
):
    """Сохранение изменений статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        await conn.execute("""
            UPDATE content_items 
            SET type = $1, title = $2, body = $3, tags = $4
            WHERE id = $5
        """, type, title, body, tags, article_id)
        await conn.close()
        
        return RedirectResponse(f"/admin/content/{article_id}", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("content_form.html", {
            "request": request,
            "error": str(e),
            "article": {"id": article_id, "type": type, "title": title, "body": body, "tags": tags},
            "action": "edit"
        })

@app.post("/admin/content/{article_id}/delete")
async def admin_content_delete(request: Request, article_id: int):
    """Удаление статьи"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        await conn.execute("DELETE FROM content_items WHERE id = $1", article_id)
        await conn.close()
        
        return RedirectResponse("/admin/content", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

# ===========================================
# 7. УПРАВЛЕНИЕ КАМПАНИЯМИ (РАССЫЛКАМИ)
# ===========================================

@app.get("/admin/campaigns", response_class=HTMLResponse)
async def admin_campaigns_list(request: Request):
    """Список всех кампаний"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        campaigns = await conn.fetch("""
            SELECT * FROM campaigns ORDER BY created_at DESC
        """)
        await conn.close()
        
        return templates.TemplateResponse("campaigns_list.html", {
            "request": request,
            "campaigns": campaigns
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.get("/admin/campaign/create", response_class=HTMLResponse)
async def admin_campaign_create_form(request: Request):
    """Форма создания кампании"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    return templates.TemplateResponse("campaign_form.html", {
        "request": request,
        "campaign": None,
        "action": "create"
    })

@app.post("/admin/campaign/create")
async def admin_campaign_create(
    request: Request,
    name: str = Form(...),
    segment_json: str = Form("{}"),
    schedule_at: Optional[str] = Form(None)
):
    """Создание кампании"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # Парсим JSON сегмента
        try:
            segment = json.loads(segment_json) if segment_json else {}
        except:
            segment = {}
        
        campaign_id = await conn.fetchval("""
            INSERT INTO campaigns (name, segment_json, schedule_at, status)
            VALUES ($1, $2, $3, 'draft')
            RETURNING id
        """, name, segment, schedule_at)
        await conn.close()
        
        return RedirectResponse(f"/admin/campaign/{campaign_id}", status_code=302)
    except Exception as e:
        return templates.TemplateResponse("campaign_form.html", {
            "request": request,
            "error": str(e),
            "campaign": {"name": name, "segment_json": segment_json, "schedule_at": schedule_at},
            "action": "create"
        })

@app.get("/admin/campaign/{campaign_id}", response_class=HTMLResponse)
async def admin_campaign_detail(request: Request, campaign_id: int):
    """Детальная страница кампании"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        campaign = await conn.fetchrow("SELECT * FROM campaigns WHERE id = $1", campaign_id)
        await conn.close()
        
        if not campaign:
            return HTMLResponse(content="Кампания не найдена", status_code=404)
        
        return templates.TemplateResponse("campaign_detail.html", {
            "request": request,
            "campaign": campaign
        })
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

@app.get("/admin/campaign/{campaign_id}/preview", response_class=HTMLResponse)
async def admin_campaign_preview(request: Request, campaign_id: int):
    """Предпросмотр кампании"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    # Здесь будет логика предпросмотра
    return templates.TemplateResponse("campaign_preview.html", {
        "request": request,
        "campaign_id": campaign_id
    })

@app.post("/admin/campaign/{campaign_id}/send")
async def admin_campaign_send(request: Request, campaign_id: int):
    """Отправка кампании"""
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        await conn.execute("""
            UPDATE campaigns 
            SET status = 'sending'
            WHERE id = $1
        """, campaign_id)
        await conn.close()
        
        # Здесь будет реальная отправка через бота
        
        return RedirectResponse(f"/admin/campaign/{campaign_id}", status_code=302)
    except Exception as e:
        return HTMLResponse(f"Ошибка: {e}")

# ===========================================
# 8. АНАЛИТИКА И ОТЧЕТЫ
# ===========================================

@app.get("/admin/analytics", response_class=HTMLResponse)
async def admin_analytics(request: Request):
    """Страница с расширенной аналитикой"""
    
    if request.cookies.get("admin_auth") != "true":
        return RedirectResponse("/admin", status_code=302)
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        # 1. Статистика по дням за последние 30 дней
        daily_stats = await conn.fetch("""
            SELECT 
                DATE(finished_at) as date,
                COUNT(*) as attempts,
                COUNT(DISTINCT user_id) as users,
                AVG(score) * 100 as avg_score
            FROM attempts
            WHERE finished_at > NOW() - INTERVAL '30 days'
            GROUP BY DATE(finished_at)
            ORDER BY date
        """)
        
        # 2. Топ пользователей
        top_users = await conn.fetch("""
            SELECT 
                u.tg_id,
                COUNT(a.id) as attempts,
                AVG(a.score) * 100 as avg_score,
                MAX(a.score) * 100 as best_score
            FROM users u
            JOIN attempts a ON u.id = a.user_id
            GROUP BY u.id, u.tg_id
            ORDER BY attempts DESC
            LIMIT 10
        """)
        
        # 3. Сложные вопросы (менее 60% правильных ответов)
        hard_questions = await conn.fetch("""
            WITH question_stats AS (
                SELECT 
                    q.id,
                    q.text,
                    COUNT(*) as total_answers,
                    SUM(CASE WHEN o.is_correct THEN 1 ELSE 0 END) as correct_answers
                FROM questions q
                JOIN options o ON q.id = o.question_id
                GROUP BY q.id, q.text
            )
            SELECT 
                text,
                total_answers,
                correct_answers,
                (correct_answers::float / total_answers * 100) as success_rate
            FROM question_stats
            WHERE (correct_answers::float / total_answers) < 0.6
            AND total_answers > 0
            ORDER BY success_rate
            LIMIT 10
        """)
        
        # 4. Статистика по темам
        topic_stats = await conn.fetch("""
            SELECT 
                q.topic,
                COUNT(DISTINCT a.id) as attempts,
                AVG(a.score) * 100 as avg_score
            FROM quizzes q
            LEFT JOIN attempts a ON q.id = a.quiz_id
            WHERE q.topic IS NOT NULL
            GROUP BY q.topic
            ORDER BY attempts DESC
        """)
        
        # 5. Статистика по популярным векторам (из vector_results)
        vector_stats = await conn.fetch("""
            SELECT 
                jsonb_array_elements_text(recommended_tracks_json->'tracks') as track,
                COUNT(*) as count
            FROM vector_results
            GROUP BY track
            ORDER BY count DESC
            LIMIT 5
        """)
        
        await conn.close()
        
        return templates.TemplateResponse("analytics.html", {
            "request": request,
            "daily_stats": daily_stats,
            "top_users": top_users,
            "hard_questions": hard_questions,
            "topic_stats": topic_stats,
            "vector_stats": vector_stats
        })
    
    except Exception as e:
        return templates.TemplateResponse("analytics.html", {
            "request": request,
            "error": str(e),
            "daily_stats": [],
            "top_users": [],
            "hard_questions": [],
            "topic_stats": [],
            "vector_stats": []
        })

# ===========================================
# 9. ЭКСПОРТ ДАННЫХ
# ===========================================

@app.get("/admin/export/attempts")
async def export_attempts():
    """Экспорт всех попыток в CSV"""
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        data = await conn.fetch("""
            SELECT 
                u.tg_id,
                q.title as quiz_title,
                a.score * 100 as score,
                a.finished_at as date
            FROM attempts a
            JOIN users u ON a.user_id = u.id
            JOIN quizzes q ON a.quiz_id = q.id
            ORDER BY a.finished_at DESC
        """)
        
        await conn.close()
        
        # Конвертируем в DataFrame и CSV
        df = pd.DataFrame(data)
        csv_data = df.to_csv(index=False, encoding='utf-8-sig')
        
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=attempts_export.csv"}
        )
    
    except Exception as e:
        return {"error": str(e)}

@app.get("/admin/export/users")
async def export_users():
    """Экспорт пользователей в CSV"""
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        data = await conn.fetch("""
            SELECT 
                tg_id,
                role,
                interests,
                created_at
            FROM users
            ORDER BY created_at DESC
        """)
        
        await conn.close()
        
        df = pd.DataFrame(data)
        csv_data = df.to_csv(index=False, encoding='utf-8-sig')
        
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=users_export.csv"}
        )
    
    except Exception as e:
        return {"error": str(e)}

@app.get("/admin/export/vector_results")
async def export_vector_results():
    """Экспорт результатов векторинга в CSV"""
    
    try:
        conn = await asyncpg.connect(**DB_CONFIG)
        
        data = await conn.fetch("""
            SELECT 
                u.tg_id,
                vr.answers_json,
                vr.recommended_tracks_json,
                vr.created_at
            FROM vector_results vr
            JOIN users u ON vr.user_id = u.id
            ORDER BY vr.created_at DESC
        """)
        
        await conn.close()
        
        df = pd.DataFrame(data)
        csv_data = df.to_csv(index=False, encoding='utf-8-sig')
        
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=vector_results_export.csv"}
        )
    
    except Exception as e:
        return {"error": str(e)}

# ===========================================
# 10. ЗАПУСК
# ===========================================

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*50)
    print("🚀 ЗАПУСК АДМИН-ПАНЕЛИ CPTI BOT")
    print("="*50)
    print("\n📊 Адрес: http://localhost:8000/admin")
    print("🔑 Пароль: admin123")
    print("\n📋 Доступные разделы:")
    print("   - Дашборд: http://localhost:8000/admin/dashboard")
    print("   - Квизы: http://localhost:8000/admin/quizzes")
    print("   - База знаний: http://localhost:8000/admin/content")
    print("   - Рассылки: http://localhost:8000/admin/campaigns")
    print("   - Аналитика: http://localhost:8000/admin/analytics")
    print("\n⚠️  Для остановки нажмите Ctrl+C")
    print("="*50 + "\n")
    
    uvicorn.run(app, host="127.0.0.1", port=8000)