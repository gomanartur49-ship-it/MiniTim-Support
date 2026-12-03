        except subprocess.CalledProcessError:
            subprocess.check_call(cmd + ["--break-system-packages"])
    print("✅ Всё установлено.")


ensure_deps()

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton as Btn, InlineKeyboardMarkup,
    BotCommand, BotCommandScopeChat, KeyboardButton, MenuButtonCommands,
    Message, ReplyKeyboardMarkup,
)

# ====================== НАСТРОЙКИ ======================
BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "9106374678:AAGi0HhoW-oE_fCm4j8_9_O2kPBt7QSclWk"
ADMIN_IDS = [7869659514, 6413320766]
PLAY_URL = "https://t.me/minitimx"
SITE_URL = "https://site.minitim.fun"
SERVER_ADDR = "minitim.fun:19253"
DATA_FILE = os.getenv("TICKETS_FILE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "tickets.json")
TZ = timezone(timedelta(hours=3))
ADMIN_BTN = "📋 Обращения"
SPAM_DELAY = 30  # секунд между новыми обращениями

# Категории обращений: ключ -> (название, подсказка игроку)
CATS = {
    "idea": ("💡 Предложить идею", "Опишите вашу идею: что добавить или изменить на сервере и зачем это нужно."),
    "bug": ("🐞 Баг", "Опишите, что сломалось. Приложите скриншот или видео."),
    "question": ("❓ Вопрос", "Напишите ваш вопрос одним сообщением."),
    "report": ("🚨 Жалоба на игрока", "Укажите ник нарушителя, что он сделал и когда. Приложите доказательства."),
