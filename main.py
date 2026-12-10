import asyncio
import html
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone


def ensure_deps():
    try:
        from aiogram.client.default import DefaultBotProperties  # noqa: F401
        return
    except ImportError:
        pass
    print("📦 Устанавливаю aiogram, подожди минуту...")
    cmd = [sys.executable, "-m", "pip", "install", "-q", "-U", "aiogram>=3.13,<4"]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        try:
            subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])
        except Exception:
            pass
        try:
            subprocess.check_call(cmd)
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
    KeyboardButton, Message, ReplyKeyboardMarkup,
)

# ====================== НАСТРОЙКИ ======================
# Токен: переменная окружения BOT_TOKEN или впиши новый токен в кавычки справа
BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or ""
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
    "donate": ("💎 Привилегии", "Опишите вопрос по привилегиям (Titan, VIP, God): покупка, выдача, проблемы."),
    "ban": ("🔨 Бан", "Опишите ситуацию с баном: ваш ник, причина бана (если знаете) и почему считаете его ошибочным. Приложите доказательства."),
}

# Быстрые ответы для админов: ключ -> (кнопка, текст)
TEMPLATES = {
    "wait": ("⏳ Принято", "Приняли ваше обращение, разбираемся. Скоро вернёмся с ответом 🙏"),
    "more": ("📎 Уточнить", "Уточните, пожалуйста, подробности и приложите скриншот или видео."),
    "done": ("✔️ Решено", "Проблема решена. Если повторится — напишите нам снова."),
    "idea": ("💡 Спасибо", "Спасибо за идею! Мы обсудим её в команде."),
}

# Частые вопросы (можно редактировать)
FAQ = [
    ("Как зайти на сервер?", "🎮 <b>Как зайти на сервер</b>\n\n1️⃣ Нужен Minecraft Bedrock версии <b>1.26.60</b> и выше.\n2️⃣ Откройте «Играть» → вкладка «Серверы» → «Добавить сервер».\n3️⃣ Введите данные (нажмите на них, чтобы скопировать):\n\n🌐 Айпи: <code>minitim.fun</code>\n🔌 Порт: <code>19253</code>\n\n4️⃣ Сохраните и нажмите на сервер в списке — вы на месте!\n\nНе получается зайти? Нажмите «🆘 Поддержка» и опишите, что видите."),
    ("Как пожаловаться на игрока?", "Поддержка → «🚨 Жалоба на игрока». Укажите ник и приложите доказательства."),
    ("Где купить привилегию?",
     f'💎 Привилегии (Titan, VIP, God) можно купить на <a href="{SITE_URL}">нашем сайте</a> — выберите нужную и оформите покупку там.\n\n'
     "🎬 А если вы тиктокер или ютубер, привилегию можно получить за контент: снимите ролик о нашем сервере — и мы отблагодарим вас. Условия обсудим лично: напишите в «🆘 Поддержка» и пришлите ссылку на свой канал или аккаунт.\n\n"
     "Остались вопросы по покупке или что-то пошло не так? Нажмите «🆘 Поддержка» → «💎 Привилегии» — поможем."),
    ("Сколько ждать ответа?", "⏱ <b>Сколько ждать ответа</b>\n\nОбычно администрация отвечает в течение <b>нескольких минут</b>. Иногда дольше — например, когда обращений много или админы не в сети.\n\nОтвет придёт прямо в этот чат уведомлением, бота можно закрыть и не ждать. Если вспомнили что-то важное, просто напишите ещё сообщение — оно добавится в ваше обращение."),
]

WELCOME_TEXT = (
    "<b>Добро пожаловать в официальную техподдержку MiniTim.</b>\n\n"
    "Выберите, что вам нужно: задайте вопрос, сообщите о баге, "
    "предложите идею или пожалуйтесь на игрока.\n\n"
    "Администрация ответит вам в ближайшее время."
)
# =======================================================

logging.basicConfig(level=logging.INFO)
router = Router()
admin_router = Router()

tickets: dict[int, dict] = {}
blocked_users: set[int] = set()
counter = 0
admin_dialog: dict[int, int] = {}
last_created: dict[int, float] = {}


def load_data():
    global counter
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
        counter = int(data.get("counter", 0))
        blocked_users.update(int(u) for u in data.get("blocked_users", []))
        for k, v in data.get("tickets", {}).items():
            tickets[int(k)] = v
        logging.info("Загружено обращений: %s", len(tickets))
    except FileNotFoundError:
        pass
    except Exception as e:
        logging.warning("Не удалось прочитать %s: %s", DATA_FILE, e)


def save_data():
    tmp = DATA_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"counter": counter, "tickets": tickets,
                       "blocked_users": sorted(blocked_users)}, f, ensure_ascii=False)
        os.replace(tmp, DATA_FILE)
    except Exception as e:
        logging.warning("Не удалось сохранить %s: %s", DATA_FILE, e)


def fmt(ts: float) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%d.%m %H:%M")


def cat_name(t: dict) -> str:
    return CATS.get(t.get("category", "question"), CATS["question"])[0]


def cat_title(k: str) -> str:
    """Название темы без эмодзи: '🐞 Баг' -> 'Баг'."""
    name = CATS[k][0]
    return name.split(" ", 1)[1] if " " in name else name


def is_waiting(t: dict) -> bool:
    """Последнее сообщение от игрока — ждёт ответа."""
    return (t["messages"][-1]["who"] if t["messages"] else "user") == "user"


def new_ticket(user, cat: str) -> dict:
    global counter
    counter += 1
    now = time.time()
    t = {"id": counter, "user_id": user.id, "name": user.full_name,
         "username": user.username or "", "category": cat, "status": "open",
         "created": now, "updated": now, "messages": [], "rating": 0}
    tickets[counter] = t
    return t


def add_msg(t: dict, who: str, text: str, name: str = ""):
    now = time.time()
    t["messages"].append({"who": who, "text": text, "ts": now, "name": name})
    t["messages"] = t["messages"][-60:]
    t["updated"] = now


def find_open(user_id: int):
    found = [t for t in tickets.values() if t["user_id"] == user_id and t["status"] == "open"]
    return max(found, key=lambda t: t["updated"]) if found else None


def drop_dialogs(ticket_id: int):
    for a, tid in list(admin_dialog.items()):
        if tid == ticket_id:
            del admin_dialog[a]


def describe(m: Message) -> str:
    text = m.text or m.caption or ""
    tags = [(m.animation, "[гиф]"), (m.photo, "[фото]"), (m.video, "[видео]"),
            (m.video_note, "[кружок]"), (m.voice, "[голосовое]"), (m.audio, "[аудио]"),
            (m.document, "[файл]"), (m.sticker, "[стикер]")]
    tag = next((n for v, n in tags if v), "")
    return f"{tag} {text}".strip() or "[сообщение]"


def user_label(t: dict) -> str:
    uname = f"@{t['username']}" if t["username"] else "нет username"
    return f"{html.escape(t['name'])} ({html.escape(uname)})"


def kb(*rows) -> InlineKeyboardMarkup:
    """Короткий конструктор: строка = список (текст, callback|url)."""
    out = []
    for row in rows:
        line = []
        for text, target in row:
            if target.startswith("http"):
                line.append(Btn(text=text, url=target))
            else:
                line.append(Btn(text=text, callback_data=target))
        out.append(line)
    return InlineKeyboardMarkup(inline_keyboard=out)


# ---------------- Клавиатуры игрока ----------------

def main_menu(user_id: int = 0) -> InlineKeyboardMarkup:
    return kb(
        [("🎮 Играть", PLAY_URL), ("🌐 Сайт", SITE_URL)],
        [("💡 Предложить идею", "cat:idea")],
        [("🆘 Поддержка", "support")],
        [("📂 Мои обращения", "my"), ("❓ Частые вопросы", "faq")],
    )


def back_menu() -> InlineKeyboardMarkup:
    return kb([("⬅️ В меню", "menu")])


async def show(call: CallbackQuery, text: str, markup: InlineKeyboardMarkup):
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as e:
        if "not modified" in str(e):
            return
        await call.message.answer(text, reply_markup=markup)


# ---------------- Клавиатуры админа ----------------

def admin_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=ADMIN_BTN)]],
                               resize_keyboard=True, is_persistent=True)


def dialog_kb(tid: int) -> InlineKeyboardMarkup:
    tpl = [(v[0], f"adm:tpl:{tid}:{k}") for k, v in TEMPLATES.items()]
    return kb(tpl[:2], tpl[2:],
              [("⏹ Выйти", "adm:exit"), ("✅ Закрыть", f"adm:close:{tid}")])


def ticket_notify_kb(tid: int) -> InlineKeyboardMarkup:
    return kb([("💬 Ответить", f"adm:reply:{tid}"), ("📂 Открыть", f"adm:view:{tid}")])


PAGE_SIZE = 8


def list_view(status: str, page: int, cat: str = "all"):
    """cat: 'all' — меню тем, 'any' — все обращения подряд, иначе ключ темы."""
    title = "Открытые обращения" if status == "open" else "Закрытые обращения"
    other = "closed" if status == "open" else "open"
    pool = [t for t in tickets.values() if t["status"] == status]
    if cat not in CATS and cat != "any":
        cat = "all"
    bottom = [("🗂 Закрытые" if status == "open" else "📂 Открытые",
               f"adm:list:{other}:0:{cat}"), ("📊 Статистика", "adm:stats")]

    # --- главный экран: темы столбиком ---
    if cat == "all":
        text = f"📋 <b>{title}</b> — {len(pool)}\n\nВыберите тему:"
        if status == "open":
            text += "\n\n🔴 — ждут ответа"
        rows = []
        for k in CATS:
            items = [t for t in pool if t.get("category") == k]
            label = f"{cat_title(k)} · {len(items)}"
            waiting = sum(1 for t in items if is_waiting(t))
            if status == "open" and waiting:
                label += f"  🔴{waiting}"
            rows.append([(label, f"adm:list:{status}:0:{k}")])
        rows.append([(f"Все обращения · {len(pool)}", f"adm:list:{status}:0:any")])
        rows.append([(bottom[0][0], f"adm:list:{other}:0:all"), bottom[1]])
        return text, kb(*rows)

    # --- список обращений выбранной темы ---
    items = sorted((t for t in pool if cat == "any" or t.get("category") == cat),
                   key=lambda t: t["updated"], reverse=True)
    total = len(items)
    pages = max(1, -(-total // PAGE_SIZE))
    page = max(0, min(page, pages - 1))
    chunk = items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    text = f"📋 <b>{title}</b> — {total}\nТема: {'все' if cat == 'any' else cat_title(cat)}"
    if not total:
        text += "\n\nПока пусто."
    elif status == "open":
        text += "\n\n🔴 ждёт ответа · 🟢 вы ответили"

    rows = []
    for t in chunk:
        icon = "⚪" if status == "closed" else ("🔴" if is_waiting(t) else "🟢")
        pre = cat_name(t).split()[0] if cat == "any" else ""
        rows.append([(f"{icon}{pre} #{t['id']} · {t['name'][:16]} · {fmt(t['updated'])}",
                      f"adm:view:{t['id']}")])
    nav = []
    if page > 0:
        nav.append(("◀️", f"adm:list:{status}:{page - 1}:{cat}"))
    if pages > 1:
        nav.append((f"{page + 1}/{pages}", "adm:noop"))
    if page < pages - 1:
        nav.append(("▶️", f"adm:list:{status}:{page + 1}:{cat}"))
    if nav:
        rows.append(nav)
    rows.append([("⬅️ К темам", f"adm:list:{status}:0:all")])
    rows.append(bottom)
    return text, kb(*rows)


def card_view(t: dict):
    state = "🟢 открыто" if t["status"] == "open" else "⚪ закрыто"
    lines = [f"🎫 <b>Обращение #{t['id']}</b> — {state}",
             f"🏷 {cat_name(t)}",
             f"👤 {user_label(t)}",
             f"🆔 <code>{t['user_id']}</code>",
             f"🕒 Создано: {fmt(t['created'])}"]
    if t.get("rating"):
        lines.append(f"⭐ Оценка: {t['rating']}/5")
    lines += ["", "<b>Переписка:</b>"]
    for m in t["messages"][-8:]:
        who = "👤" if m["who"] == "user" else f"👨‍💼 {html.escape(m.get('name') or 'Админ')}"
        lines.append(f"{who} <i>{fmt(m['ts'])}</i>: {html.escape(m['text'][:200])}")
    blocked = t["user_id"] in blocked_users
    if blocked:
        lines.insert(4, "🚫 <b>Пользователь заблокирован в поддержке</b>")
    if t["status"] == "open":
        first = [("💬 Ответить", f"adm:reply:{t['id']}"), ("✅ Закрыть", f"adm:close:{t['id']}")]
    else:
        first = [("🔄 Открыть снова", f"adm:reopen:{t['id']}")]
    back_cat = t.get("category") if t.get("category") in CATS else "all"
    return "\n".join(lines), kb(
        first,
        [("🔓 Разблокировать" if blocked else "🚫 Заблокировать", f"adm:block:{t['id']}")],
        [("⬅️ К списку", f"adm:list:{t['status']}:0:{back_cat}")],
    )


def stats_text() -> str:
    total = len(tickets)
    opened = sum(1 for t in tickets.values() if t["status"] == "open")
    rated = [t["rating"] for t in tickets.values() if t.get("rating")]
    avg = f"{sum(rated) / len(rated):.1f}/5 ({len(rated)})" if rated else "нет оценок"
    by_cat = "\n".join(
        f"{v[0]}: {sum(1 for t in tickets.values() if t.get('category') == k)}"
        for k, v in CATS.items())
    return (f"📊 <b>Статистика</b>\n\nВсего обращений: <b>{total}</b>\n"
            f"Открыто: <b>{opened}</b> · Закрыто: <b>{total - opened}</b>\n"
            f"Заблокировано: <b>{len(blocked_users)}</b>\nСредняя оценка: <b>{avg}</b>\n\n{by_cat}")


# ---------------- Уведомления ----------------

async def notify_admins(bot: Bot, t: dict, message: Message, is_new: bool):
    label = user_label(t)
    if is_new:
        head = (f"📩 <b>Новое обращение #{t['id']}</b> · {cat_name(t)}\n"
                f"👤 {label}\n🆔 <code>{t['user_id']}</code>")
    else:
        head = f"💬 <b>Обращение #{t['id']}</b> — сообщение от {label}"
    for admin_id in ADMIN_IDS:
        try:
            if admin_dialog.get(admin_id) == t["id"]:
                if message.text:
                    await bot.send_message(
                        admin_id, f"👤 <b>{html.escape(t['name'])}:</b> {message.html_text}")
                else:
                    await bot.send_message(admin_id, f"👤 <b>{html.escape(t['name'])}:</b>")
                    await bot.copy_message(admin_id, message.chat.id, message.message_id)
            else:
                await bot.send_message(admin_id, head, reply_markup=ticket_notify_kb(t["id"]))
                await bot.copy_message(admin_id, message.chat.id, message.message_id)
        except Exception as e:
            logging.warning("Не удалось отправить админу %s: %s", admin_id, e)


async def send_to_user(bot: Bot, t: dict, message: Message):
    head = f"💬 <b>Ответ администрации</b> · обращение #{t['id']}"
    if message.text:
        await bot.send_message(t["user_id"], f"{head}\n\n{message.html_text}")
    else:
        await bot.send_message(t["user_id"], head)
        await bot.copy_message(t["user_id"], message.chat.id, message.message_id)


# ====================== АДМИНЫ ======================

@admin_router.message(Command("tickets"), F.chat.type == "private", F.from_user.id.in_(ADMIN_IDS))
@admin_router.message(F.chat.type == "private", F.from_user.id.in_(ADMIN_IDS), F.text == ADMIN_BTN)
async def admin_open_list(message: Message):
    admin_dialog.pop(message.from_user.id, None)
    text, markup = list_view("open", 0)
    await message.answer(text, reply_markup=markup)


@admin_router.message(Command("stats"), F.chat.type == "private", F.from_user.id.in_(ADMIN_IDS))
async def admin_stats(message: Message):
    await message.answer(stats_text())


async def in_dialog(message: Message) -> bool:
    if message.chat.type != "private" or message.from_user is None:
        return False
    if message.from_user.id not in admin_dialog:
        return False
    text = message.text or ""
    return not text.startswith("/") and text != ADMIN_BTN


@admin_router.message(in_dialog)
async def admin_dialog_message(message: Message, bot: Bot):
    admin_id = message.from_user.id
    tid = admin_dialog.get(admin_id)
    t = tickets.get(tid)
    if not t or t["status"] != "open":
        admin_dialog.pop(admin_id, None)
        await message.answer("⚠️ Это обращение уже закрыто. Откройте другое через «📋 Обращения».")
        return
    try:
        await send_to_user(bot, t, message)
    except Exception as e:
        logging.warning("Не удалось отправить ответ игроку %s: %s", t["user_id"], e)
        await message.answer("❌ Не удалось отправить (игрок мог заблокировать бота).")
        return
    add_msg(t, "admin", describe(message), message.from_user.full_name)
    save_data()
    await message.answer(f"✅ Отправлено игроку (#{tid})", reply_markup=dialog_kb(tid))


async def close_ticket(bot: Bot, t: dict, by_admin: bool = True):
    t["status"] = "closed"
    t["updated"] = time.time()
    save_data()
    drop_dialogs(t["id"])
    if by_admin:
        try:
            await bot.send_message(
                t["user_id"],
                f"✅ Ваше обращение <b>#{t['id']}</b> закрыто администрацией.\n\n"
                "Оцените, пожалуйста, нашу помощь:",
                reply_markup=kb([(f"{'⭐' * n}", f"rate:{t['id']}:{n}") for n in (1, 2, 3)],
                                [(f"{'⭐' * n}", f"rate:{t['id']}:{n}") for n in (4, 5)],
                                [("⬅️ В меню", "menu")]))
        except Exception as e:
            logging.warning("Не удалось уведомить игрока %s: %s", t["user_id"], e)


@admin_router.callback_query(F.data.startswith("adm:"), F.from_user.id.in_(ADMIN_IDS))
async def admin_callbacks(call: CallbackQuery, bot: Bot):
    parts = call.data.split(":")
    action = parts[1]
    admin_id = call.from_user.id

    if action == "noop":
        await call.answer()
        return
    if action == "list":
        cat = parts[4] if len(parts) > 4 else "all"
        text, markup = list_view(parts[2], int(parts[3]), cat)
        await show(call, text, markup)
        await call.answer()
        return
    if action == "stats":
        await show(call, stats_text(), kb([("📋 К списку", "adm:list:open:0:all")]))
        await call.answer()
        return
    if action == "exit":
        admin_dialog.pop(admin_id, None)
        await show(call, "⏹ Вы вышли из диалога.", kb([("📋 К списку", "adm:list:open:0:all")]))
        await call.answer()
        return

    t = tickets.get(int(parts[2])) if len(parts) > 2 else None
    if not t:
        await call.answer("Обращение не найдено", show_alert=True)
        return

    if action == "block":
        uid = t["user_id"]
        if uid in blocked_users:
            blocked_users.remove(uid)
            result = "Пользователь разблокирован в поддержке"
        else:
            blocked_users.add(uid)
            for tid, ticket in tickets.items():
                if ticket["user_id"] == uid and ticket["status"] == "open":
                    ticket["status"] = "closed"
                    ticket["updated"] = time.time()
                    drop_dialogs(tid)
            result = "Пользователь заблокирован в поддержке"
        save_data()
        text, markup = card_view(t)
        await show(call, text, markup)
        await call.answer(result, show_alert=True)

    elif action == "view":
        text, markup = card_view(t)
        await show(call, text, markup)
        await call.answer()

    elif action == "reply":
        if t["status"] != "open":
            await call.answer("Обращение закрыто. Откройте его снова.", show_alert=True)
            return
        admin_dialog[admin_id] = t["id"]
        await call.message.answer(
            f"💬 <b>Диалог по обращению #{t['id']}</b> с {user_label(t)}\n\n"
            "Всё, что вы напишете, уйдёт игроку. Или выберите быстрый ответ:",
            reply_markup=dialog_kb(t["id"]))
        await call.answer()

    elif action == "tpl":
        if t["status"] != "open" or parts[3] not in TEMPLATES:
            await call.answer("Недоступно", show_alert=True)
            return
        text = TEMPLATES[parts[3]][1]
        try:
            await bot.send_message(
                t["user_id"], f"💬 <b>Ответ администрации</b> · обращение #{t['id']}\n\n{text}")
        except Exception:
            await call.answer("❌ Не удалось отправить", show_alert=True)
            return
        add_msg(t, "admin", text, call.from_user.full_name)
        save_data()
        await call.message.answer(f"✅ Быстрый ответ отправлен (#{t['id']})",
                                  reply_markup=dialog_kb(t["id"]))
        await call.answer()

    elif action == "close":
        if t["status"] == "open":
            await close_ticket(bot, t)
        text, markup = card_view(t)
        await show(call, text, markup)
        await call.answer("Обращение закрыто")

    elif action == "reopen":
        if t["user_id"] in blocked_users:
            await call.answer("Пользователь заблокирован. Сначала разблокируйте его.", show_alert=True)
            return
        t["status"] = "open"
        t["updated"] = time.time()
        save_data()
        text, markup = card_view(t)
        await show(call, text, markup)
        await call.answer("Обращение открыто снова")


# ====================== ИГРОКИ ======================

class Support(StatesGroup):
    creating = State()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    if uid in ADMIN_IDS:
        admin_dialog.pop(uid, None)
        open_count = sum(1 for t in tickets.values() if t["status"] == "open")
        await message.answer(
            "🛠 <b>Панель администратора</b>\n"
            f"Открытых обращений: <b>{open_count}</b>\n"
            "Кнопка «📋 Обращения» под клавиатурой · /stats — статистика.",
            reply_markup=admin_kb())
    await message.answer(WELCOME_TEXT, reply_markup=main_menu(uid))


@router.callback_query(F.data == "menu")
async def cb_menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(call, WELCOME_TEXT, main_menu(call.from_user.id))
    await call.answer()


@router.callback_query(F.data == "support")
async def cb_support(call: CallbackQuery, state: FSMContext):
    await state.clear()
    if call.from_user.id in blocked_users:
        await call.answer("Доступ к поддержке ограничен администрацией.", show_alert=True)
        return
    t = find_open(call.from_user.id)
    if t:
        text = (f"🆘 <b>Поддержка</b>\n\nУ вас есть открытое обращение <b>#{t['id']}</b> "
                f"({cat_name(t)}).\nПросто отправьте сообщение — оно добавится в обращение, "
                "а ответ придёт сюда.")
        markup = kb([("✅ Закрыть обращение", "close_own")], [("⬅️ В меню", "menu")])
    else:
        text = "🆘 <b>Поддержка</b>\n\nВыберите тему обращения:"
        rows = [[(v[0], f"cat:{k}")] for k, v in CATS.items() if k != "idea"]
        markup = kb(*rows, [("⬅️ В меню", "menu")])
    await show(call, text, markup)
    await call.answer()


@router.callback_query(F.data.startswith("cat:"))
async def cb_create(call: CallbackQuery, state: FSMContext):
    cat = call.data.split(":")[1]
    if cat not in CATS:
        await call.answer()
        return
    if call.from_user.id in blocked_users:
        await call.answer("Доступ к поддержке ограничен администрацией.", show_alert=True)
        return
    if find_open(call.from_user.id):
        await cb_support(call, state)
        return
    wait = SPAM_DELAY - (time.time() - last_created.get(call.from_user.id, 0))
    if wait > 0:
        await call.answer(f"Подождите {int(wait) + 1} сек. перед новым обращением", show_alert=True)
        return
    await state.set_state(Support.creating)
    await state.update_data(cat=cat)
    await show(call, f"<b>{CATS[cat][0]}</b>\n\n{CATS[cat][1]}\n\n"
                     "Отправьте одним сообщением (можно с фото или видео).",
               kb([("❌ Отмена", "menu")]))
    await call.answer()


@router.callback_query(F.data == "close_own")
async def cb_close_own(call: CallbackQuery, bot: Bot):
    t = find_open(call.from_user.id)
    if not t:
        await show(call, WELCOME_TEXT, main_menu(call.from_user.id))
        await call.answer("Открытых обращений нет")
        return
    await close_ticket(bot, t, by_admin=False)
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, f"🔒 Игрок {user_label(t)} закрыл обращение <b>#{t['id']}</b>.")
        except Exception as e:
            logging.warning("Не удалось уведомить админа %s: %s", admin_id, e)
    await show(call, f"✅ Обращение <b>#{t['id']}</b> закрыто. Спасибо!", back_menu())
    await call.answer()


@router.callback_query(F.data.startswith("rate:"))
async def cb_rate(call: CallbackQuery, bot: Bot):
    _, tid, n = call.data.split(":")
    t = tickets.get(int(tid))
    if not t or t["user_id"] != call.from_user.id or t.get("rating"):
        await call.answer("Оценка уже учтена")
        return
    t["rating"] = int(n)
    save_data()
    await show(call, f"Спасибо за оценку! {'⭐' * int(n)}", back_menu())
    await call.answer()
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, f"⭐ Оценка по обращению #{t['id']}: {n}/5")
        except Exception:
            pass


@router.callback_query(F.data == "my")
async def cb_my(call: CallbackQuery):
    mine = sorted((t for t in tickets.values() if t["user_id"] == call.from_user.id),
                  key=lambda t: t["updated"], reverse=True)[:8]
    if not mine:
        text = "📂 <b>Мои обращения</b>\n\nУ вас пока нет обращений."
    else:
        lines = [f"{'🟢' if t['status'] == 'open' else '⚪'} <b>#{t['id']}</b> · {cat_name(t)} · "
                 f"{fmt(t['updated'])}" for t in mine]
        text = "📂 <b>Мои обращения</b>\n\n" + "\n".join(lines) + "\n\n🟢 открыто · ⚪ закрыто"
    await show(call, text, kb([("🆘 Новое обращение", "support")], [("⬅️ В меню", "menu")]))
    await call.answer()


@router.callback_query(F.data.startswith("faq"))
async def cb_faq(call: CallbackQuery):
    parts = call.data.split(":")
    if len(parts) == 2 and parts[1].isdigit() and int(parts[1]) < len(FAQ):
        q, a = FAQ[int(parts[1])]
        await show(call, f"❓ <b>{q}</b>\n\n{a}",
                   kb([("🆘 Не помогло — в поддержку", "support")], [("⬅️ К вопросам", "faq")]))
    else:
        rows = [[(q, f"faq:{i}")] for i, (q, _) in enumerate(FAQ)]
        await show(call, "❓ <b>Частые вопросы</b>\n\nВыберите вопрос:",
                   kb(*rows, [("⬅️ В меню", "menu")]))
    await call.answer()


@router.message(Support.creating, F.chat.type == "private")
async def create_ticket(message: Message, bot: Bot, state: FSMContext):
    if message.from_user.id in blocked_users:
        await state.clear()
        await message.answer("Доступ к поддержке ограничен администрацией.")
        return
    data = await state.get_data()
    cat = data.get("cat", "question")
    t = new_ticket(message.from_user, cat)
    add_msg(t, "user", describe(message), message.from_user.full_name)
    last_created[message.from_user.id] = time.time()
    save_data()
    await state.clear()
    await notify_admins(bot, t, message, is_new=True)
    thanks = "Спасибо за идею! 💡 " if cat == "idea" else ""
    await message.answer(
        f"✅ {thanks}Обращение <b>#{t['id']}</b> создано ({cat_name(t)}).\n"
        "Ответ придёт в этот чат.\n\n"
        "Если нужно что-то добавить, просто напишите ещё сообщение.",
        reply_markup=back_menu())


@router.message(F.chat.type == "private")
async def fallback(message: Message, bot: Bot):
    if message.from_user.id in blocked_users:
        return
    t = find_open(message.from_user.id)
    if t:
        add_msg(t, "user", describe(message), message.from_user.full_name)
        save_data()
        await notify_admins(bot, t, message, is_new=False)
        await message.answer(f"✅ Добавлено в обращение #{t['id']}.")
    else:
        await message.answer("Выберите, что вам нужно:", reply_markup=main_menu(message.from_user.id))


async def main():
    if not BOT_TOKEN:
        raise SystemExit("Не задан токен: укажи BOT_TOKEN в переменных окружения или впиши его в main.py")
    load_data()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(admin_router)
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
