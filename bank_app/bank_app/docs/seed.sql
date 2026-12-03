-- Тестовые данные (пароли в проекте создаёт python -m app.seed: admin@bank.local / Admin12345,
-- client@bank.local / Client12345). Хеши паролей здесь — заглушки, SQL-вариант нужен для демонстрации структуры.
INSERT INTO users (email, full_name, password_hash, role) VALUES
 ('admin@bank.local',  'Администратор банка', '<pbkdf2-hash>', 'admin'),
 ('client@bank.local', 'Иван Петров',         '<pbkdf2-hash>', 'client');

INSERT INTO accounts (user_id, number, name, balance_kop) VALUES
 (2, '40817810000000000001', 'Основной',      1500000),
 (2, '40817810000000000002', 'Накопительный', 5000000);

INSERT INTO transactions (kind, from_account_id, to_account_id, amount_kop, description) VALUES
 ('deposit',  NULL, 1, 2000000, 'Пополнение счёта'),
 ('transfer', 1,    2,  500000, 'Перевод на накопления'),
 ('deposit',  NULL, 2, 4500000, 'Пополнение счёта');
