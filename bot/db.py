# db.py - Работа с базой данных
import asyncpg
import json
from typing import Optional
from config import config


class Database:
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        self.pool = await asyncpg.create_pool(**config.db_config)
    
    async def disconnect(self):
        await self.pool.close()
    
    # ============ ПОЛЬЗОВАТЕЛИ ============
    
    async def get_or_create_user(self, tg_id: int) -> dict:
        async with self.pool.acquire() as conn:
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE tg_id = $1", tg_id
            )
            if not user:
                user_id = await conn.fetchval(
                    """INSERT INTO users (tg_id, role, interests, notify_settings_json)
                       VALUES ($1, 'user', NULL, '{"notifications": true}')
                       RETURNING id""",
                    tg_id
                )
                user = await conn.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
            return dict(user)
    
    async def update_user_interests(self, tg_id: int, interests: str):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET interests = $1 WHERE tg_id = $2",
                interests, tg_id
            )
    
    async def update_user_role(self, tg_id: int, role: str):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET role = $1 WHERE tg_id = $2",
                role, tg_id
            )
    
    async def update_user_settings(self, tg_id: int, settings: dict):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET notify_settings_json = $1 WHERE tg_id = $2",
                json.dumps(settings), tg_id
            )
    
    async def get_user(self, tg_id: int) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE tg_id = $1", tg_id
            )
            return dict(user) if user else None
    
    # ============ КВИЗЫ ============
    
    async def get_active_quizzes(self) -> list[dict]:
        async with self.pool.acquire() as conn:
            quizzes = await conn.fetch("""
                SELECT id, title, topic, difficulty 
                FROM quizzes 
                WHERE is_active = true
                ORDER BY id
            """)
            return [dict(q) for q in quizzes]
    
    async def get_quiz(self, quiz_id: int) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            quiz = await conn.fetchrow(
                "SELECT * FROM quizzes WHERE id = $1 AND is_active = true", 
                quiz_id
            )
            return dict(quiz) if quiz else None
    
    async def get_quiz_questions(self, quiz_id: int) -> list[dict]:
        async with self.pool.acquire() as conn:
            questions = await conn.fetch("""
                SELECT q.*, 
                       json_agg(json_build_object(
                           'id', o.id,
                           'text', o.text,
                           'is_correct', o.is_correct
                       )) as options
                FROM questions q
                LEFT JOIN options o ON q.id = o.question_id
                WHERE q.quiz_id = $1
                GROUP BY q.id
                ORDER BY q."order"
            """, quiz_id)
            result = []
            for q in questions:
                q_dict = dict(q)
                if q_dict.get('options'):
                    if isinstance(q_dict['options'], str):
                        q_dict['options'] = json.loads(q_dict['options'])
                result.append(q_dict)
            return result
    
    async def create_attempt(self, user_id: int, quiz_id: int) -> int:
        async with self.pool.acquire() as conn:
            attempt_id = await conn.fetchval("""
                INSERT INTO attempts (user_id, quiz_id)
                VALUES ($1, $2)
                RETURNING id
            """, user_id, quiz_id)
            return attempt_id
    
    async def finish_attempt(self, attempt_id: int, score: float, details: dict):
        async with self.pool.acquire() as conn:
            await conn.execute("""
                UPDATE attempts 
                SET finished_at = NOW(), score = $1, details_json = $2
                WHERE id = $3
            """, score, details, attempt_id)
    
    async def get_user_attempts(self, tg_id: int, limit: int = 10) -> list[dict]:
        async with self.pool.acquire() as conn:
            attempts = await conn.fetch("""
                SELECT a.*, q.title as quiz_title
                FROM attempts a
                JOIN users u ON a.user_id = u.id
                JOIN quizzes q ON a.quiz_id = q.id
                WHERE u.tg_id = $1 AND a.finished_at IS NOT NULL
                ORDER BY a.finished_at DESC
                LIMIT $2
            """, tg_id, limit)
            return [dict(a) for a in attempts]
    
    async def get_user_stats(self, tg_id: int) -> dict:
        async with self.pool.acquire() as conn:
            stats = await conn.fetchrow("""
                SELECT 
                    COUNT(*) as total_quizzes,
                    COALESCE(AVG(score) * 100, 0) as avg_score,
                    COALESCE(MAX(score) * 100, 0) as best_score
                FROM attempts a
                JOIN users u ON a.user_id = u.id
                WHERE u.tg_id = $1 AND a.finished_at IS NOT NULL
            """, tg_id)
            return dict(stats) if stats else {"total_quizzes": 0, "avg_score": 0, "best_score": 0}
    
    # ============ ВЕКТОРИНГ ============
    
    async def save_vector_result(self, tg_id: int, answers: dict, tracks: list[dict]) -> int:
        async with self.pool.acquire() as conn:
            user = await conn.fetchrow("SELECT id FROM users WHERE tg_id = $1", tg_id)
            result_id = await conn.fetchval("""
                INSERT INTO vector_results (user_id, answers_json, recommended_tracks_json)
                VALUES ($1, $2, $3)
                RETURNING id
            """, user['id'], answers, tracks)
            return result_id
    
    async def get_vector_tracks(self) -> list[dict]:
        return [
            {
                "id": 1,
                "name": "[ЗАГЛУШКА] Направление 1",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            },
            {
                "id": 2,
                "name": "[ЗАГЛУШКА] Направление 2",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            },
            {
                "id": 3,
                "name": "[ЗАГЛУШКА] Направление 3",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            },
            {
                "id": 4,
                "name": "[ЗАГЛУШКА] Направление 4",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            },
            {
                "id": 5,
                "name": "[ЗАГЛУШКА] Направление 5",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            },
            {
                "id": 6,
                "name": "[ЗАГЛУШКА] Направление 6",
                "description": "Описание направления будет добавлено позже...",
                "competencies": ["Компетенция 1", "Компетенция 2"],
                "first_steps": [
                    "Шаг 1",
                    "Шаг 2",
                    "Шаг 3"
                ],
                "contacts": "Контактная информация"
            }
        ]
    
    # ============ БАЗА ЗНАНИЙ ============
    
    async def search_content(self, query: str = None, tags: list[str] = None) -> list[dict]:
        return [
            {
                "id": 1,
                "title": "[ЗАГЛУШКА] О компании ЦПТИ",
                "body": "Информация будет добавлена позже...",
                "tags": ["компания", "о нас"]
            },
            {
                "id": 2,
                "title": "[ЗАГЛУШКА] Направления деятельности",
                "body": "Информация будет добавлена позже...",
                "tags": ["направления", "деятельность"]
            },
            {
                "id": 3,
                "title": "[ЗАГЛУШКА] Карьерные траектории",
                "body": "Информация будет добавлена позже...",
                "tags": ["карьера", "развитие"]
            },
            {
                "id": 4,
                "title": "[ЗАГЛУШКА] Обучение и развитие",
                "body": "Информация будет добавлена позже...",
                "tags": ["обучение", "развитие"]
            }
        ]


db = Database()
