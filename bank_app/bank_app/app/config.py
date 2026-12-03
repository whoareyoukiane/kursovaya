"""Конфигурация приложения. Все значения можно переопределить переменными окружения."""
import os

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me-in-production")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bank.db")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@bank.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin12345")

LOAN_RATE = float(os.getenv("LOAN_RATE", "0.15"))  # годовая ставка по кредиту
PBKDF2_ITERATIONS = int(os.getenv("PBKDF2_ITERATIONS", "200000"))
