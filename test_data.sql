-- Добавляем тестового пользователя
INSERT INTO users (tg_id, role, interests, notify_settings_json) 
VALUES (123456789, 'admin', 'проекты,аналитика', '{"notifications": true}');

-- Добавляем тестовый квиз
INSERT INTO quizzes (title, topic, difficulty, is_active) VALUES 
('Тестовый квиз', 'test', 'easy', true);

-- Добавляем вопрос
INSERT INTO questions (quiz_id, type, text, explanation, "order") VALUES 
(1, 'single_choice', '2 + 2 = ?', 'Правильный ответ: 4', 1);

-- Добавляем варианты ответов
INSERT INTO options (question_id, text, is_correct) VALUES 
(1, '4', true),
(1, '5', false),
(1, '6', false),
(1, '7', false);