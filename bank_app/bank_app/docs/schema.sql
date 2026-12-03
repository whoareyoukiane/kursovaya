-- Схема БД (PostgreSQL). Деньги хранятся в копейках (BIGINT/INTEGER) — без ошибок округления.
-- В проекте таблицы создаются автоматически через SQLAlchemy (Base.metadata.create_all);
-- этот скрипт — эквивалентное описание схемы для отчёта и ручного развёртывания.

CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    full_name     VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(10)  NOT NULL DEFAULT 'client' CHECK (role IN ('client', 'admin')),
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP    NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
);

CREATE TABLE accounts (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER     NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    number      VARCHAR(20) NOT NULL UNIQUE,
    name        VARCHAR(60) NOT NULL,
    balance_kop INTEGER     NOT NULL DEFAULT 0 CONSTRAINT ck_accounts_balance_nonneg CHECK (balance_kop >= 0),
    is_closed   BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMP   NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
);
CREATE INDEX ix_accounts_user_id ON accounts(user_id);

CREATE TABLE transactions (
    id              SERIAL PRIMARY KEY,
    kind            VARCHAR(10) NOT NULL CHECK (kind IN ('deposit', 'withdraw', 'transfer', 'loan')),
    from_account_id INTEGER REFERENCES accounts(id),
    to_account_id   INTEGER REFERENCES accounts(id),
    amount_kop      INTEGER NOT NULL CONSTRAINT ck_tx_amount_positive CHECK (amount_kop > 0),
    description     VARCHAR(255),
    created_at      TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
);
CREATE INDEX ix_transactions_from ON transactions(from_account_id);
CREATE INDEX ix_transactions_to   ON transactions(to_account_id);
CREATE INDEX ix_transactions_created_at ON transactions(created_at);

CREATE TABLE loan_applications (
    id            SERIAL PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    account_id    INTEGER NOT NULL REFERENCES accounts(id),
    amount_kop    INTEGER NOT NULL CONSTRAINT ck_loan_amount_positive CHECK (amount_kop > 0),
    term_months   INTEGER NOT NULL CONSTRAINT ck_loan_term_range CHECK (term_months BETWEEN 3 AND 120),
    purpose       VARCHAR(255) NOT NULL,
    status        VARCHAR(10)  NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    admin_comment VARCHAR(255),
    created_at    TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'utc'),
    decided_at    TIMESTAMP
);
CREATE INDEX ix_loans_user_id ON loan_applications(user_id);
CREATE INDEX ix_loans_status  ON loan_applications(status);
