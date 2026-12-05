import asyncio
import os
import logging
import re
import calendar
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.client.default import DefaultBotProperties
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramBadRequest
from dotenv import load_dotenv

from core import logic

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
WORKER_URL = os.getenv("WORKER_URL")

if not TOKEN or not WORKER_URL:
    raise ValueError("Токен или URL воркера не найдены! Проверьте файл .env.")


class AddTaskStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_deadline = State()


class EditTaskStates(StatesGroup):
    waiting_for_new_text = State()


def get_main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить задачу", callback_data="add")],
        [InlineKeyboardButton(text="📋 Мои задачи", callback_data="list")],
        [InlineKeyboardButton(text="📅 Календарь", callback_data="calendar")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="🧹 Очистить выполненные", callback_data="clear")],
        [InlineKeyboardButton(text="📤 Экспорт", callback_data="export")],
        [InlineKeyboardButton(text="❓ Помощь", callback_data="help")],
    ])


def get_tasks_keyboard(tasks_page, page: int, total_pages: int):
    rows = []
    for t in tasks_page:
        tid = t["id"]
        row = []
        if not t["completed"]:
            row.append(InlineKeyboardButton(text=f"✅ #{tid}", callback_data=f"done:{tid}:{page}"))
        row.append(InlineKeyboardButton(text=f"✏️ #{tid}", callback_data=f"edit:{tid}:{page}"))
        row.append(InlineKeyboardButton(text=f"🗑 #{tid}", callback_data=f"del:{tid}:{page}"))
        rows.append(row)

    if total_pages > 1:
        nav_row = []
        if page > 1:
            nav_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"page:{page - 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
        nav_row.append(InlineKeyboardButton(text=f"{page}/{total_pages}", callback_data="noop"))
        if page < total_pages:
            nav_row.append(InlineKeyboardButton(text="➡️", callback_data=f"page:{page + 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
        rows.append(nav_row)

    rows.append([InlineKeyboardButton(text="🔙 В главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_cancel_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="menu")]
    ])


def get_calendar_keyboard(user_id, year, month):
    all_tasks = logic.get_raw_tasks(user_id)
    days_with_tasks = set()
    for t in all_tasks:
        if t["deadline"] and not t["completed"]:
            try:
                d = datetime.strptime(t["deadline"], "%Y-%m-%d").date()
                if d.year == year and d.month == month:
                    days_with_tasks.add(d.day)
            except ValueError:
                pass

    month_name = {
        1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
        5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
        9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
    }[month]

    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1

    rows = []
    nav_row = [
        InlineKeyboardButton(text="⬅️", callback_data=f"cal_nav:{prev_year}-{prev_month}"),
        InlineKeyboardButton(text=f"{month_name} {year}", callback_data="noop"),
        InlineKeyboardButton(text="➡️", callback_data=f"cal_nav:{next_year}-{next_month}")
    ]
    rows.append(nav_row)

    week_days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    rows.append([InlineKeyboardButton(text=d, callback_data="noop") for d in week_days])

    for week in calendar.monthcalendar(year, month):
        week_row = []
        for day in week:
            if day == 0:
                week_row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
            else:
                label = f"{day} •" if day in days_with_tasks else str(day)
                week_row.append(InlineKeyboardButton(text=label, callback_data=f"cal_day:{year}-{month:02d}-{day:02d}"))
        rows.append(week_row)

    rows.append([InlineKeyboardButton(text="🔙 В главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_page_view(user_id, page: int = 1):
    tasks_page, page, total_pages = logic.get_tasks_page(user_id, page)
    text = (
        f"📋 **Твои задачи** (стр. {page}/{total_pages}):\n\n"
        f"{logic.format_tasks_page(tasks_page)}"
    )
    return text, get_tasks_keyboard(tasks_page, page, total_pages), page


async def main():
    logging.basicConfig(level=logging.INFO)
    print("Бот запущен...")

    session = AiohttpSession(api=TelegramAPIServer.from_base(WORKER_URL))
    bot = Bot(
        token=TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode="Markdown"),
    )
    dp = Dispatcher()

    async def safe_edit(message, text, reply_markup=None):
        try:
            await message.edit_text(text, reply_markup=reply_markup)
        except TelegramBadRequest as e:
            if "message is not modified" not in str(e).lower():
                raise

    @dp.message(Command("start"))
    async def cmd_start(message: types.Message):
        await message.answer(
            "👋 Привет! Я твой To-Do бот.\nВыбери действие на клавиатуре ниже:",
            reply_markup=get_main_menu(),
        )

    @dp.message(Command("cancel"))
    async def cmd_cancel(message: types.Message, state: FSMContext):
        await state.clear()
        await message.answer("Отменено.", reply_markup=get_main_menu())

    @dp.message(Command("add"))
    async def cmd_add(message: types.Message):
        raw_text = message.text[4:].strip()
        if not raw_text:
            await message.answer("❌ Укажите текст: `/add Купить хлеб` или `/add Купить хлеб до 2026-12-01`")
            return

        match = re.search(r"\s+до\s+(\d{4}-\d{2}-\d{2})", raw_text)
        deadline = None
        task_text = raw_text

        if match:
            deadline = match.group(1)
            task_text = raw_text[: match.start()].strip()
            try:
                datetime.strptime(deadline, "%Y-%m-%d")
            except ValueError:
                await message.answer("❌ Неверный формат даты. Используйте ГГГГ-ММ-ДД (например, 2026-12-01)")
                return

        result = logic.add_task(message.from_user.id, task_text, deadline)
        await message.answer(result, reply_markup=get_main_menu())

    @dp.callback_query(F.data == "add")
    async def process_add(callback: CallbackQuery, state: FSMContext):
        await safe_edit(callback.message, "✍️ Напиши текст задачи (например: Купить хлеб):\n\n_/cancel — отмена_", reply_markup=get_cancel_keyboard())
        await state.set_state(AddTaskStates.waiting_for_text)
        await callback.answer()

    @dp.message(AddTaskStates.waiting_for_text)
    async def process_add_text(message: types.Message, state: FSMContext):
        data = await state.get_data()
        
        cal_deadline = data.get("cal_deadline")
        if cal_deadline:
            text = (message.text or "").strip()
            if not text:
                await message.answer("❌ Текст не может быть пустым. Попробуй еще раз:")
                return
            
            result = logic.add_task(message.from_user.id, text, cal_deadline)
            await state.clear()
            
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 В календарь", callback_data="calendar")],
                [InlineKeyboardButton(text="📋 Мои задачи", callback_data="list")]
            ])
            await message.answer(result, reply_markup=kb)
            return
        
        if data.get("awaiting_custom_date"):
            date_str = (message.text or "").strip()
            try:
                datetime.strptime(date_str, "%Y-%m-%d")
                task_text = data.get("task_text")
                result = logic.add_task(message.from_user.id, task_text, date_str)
                await state.clear()
                await message.answer(result, reply_markup=get_main_menu())
            except ValueError:
                await message.answer("❌ Неверный формат. Введи дату как **ГГГГ-ММ-ДД** (например, 2026-12-31):")
            return

        text = (message.text or "").strip()
        if not text:
            await message.answer("❌ Текст не может быть пустым. Попробуй еще раз:")
            return

        await state.update_data(task_text=text)
        await state.set_state(AddTaskStates.waiting_for_deadline)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Без срока", callback_data="deadline:none")],
            [InlineKeyboardButton(text="Сегодня", callback_data="deadline:0"), InlineKeyboardButton(text="Завтра", callback_data="deadline:1")],
            [InlineKeyboardButton(text="Через неделю", callback_data="deadline:7")],
            [InlineKeyboardButton(text="Своя дата", callback_data="deadline:custom")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="menu")]
        ])
        await message.answer(f"📝 Задача: **{text}**\n\nВыбери срок выполнения:", reply_markup=kb)

    @dp.callback_query(F.data.startswith("deadline:"))
    async def process_deadline_choice(callback: CallbackQuery, state: FSMContext):
        choice = callback.data.split(":", 1)[1]
        data = await state.get_data()
        task_text = data.get("task_text")
        
        if not task_text:
            await safe_edit(callback.message, "❌ Что-то пошло не так. Начни заново.", reply_markup=get_main_menu())
            await state.clear()
            await callback.answer()
            return

        if choice == "custom":
            await safe_edit(callback.message, "✍️ Введи дату в формате **ГГГГ-ММ-ДД** (например, 2026-12-31):\n\n_/cancel — отмена_", reply_markup=get_cancel_keyboard())
            await state.set_state(AddTaskStates.waiting_for_text)
            await state.update_data(awaiting_custom_date=True)
            await callback.answer()
            return

        deadline_str = None
        if choice == "none":
            deadline_str = None
        elif choice.isdigit():
            days = int(choice)
            deadline_str = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")

        result = logic.add_task(callback.from_user.id, task_text, deadline_str)
        await state.clear()
        await safe_edit(callback.message, result, reply_markup=get_main_menu())
        await callback.answer()

    @dp.callback_query(F.data == "menu")
    async def process_menu(callback: CallbackQuery, state: FSMContext):
        await state.clear()
        await safe_edit(callback.message, "👋 Главное меню. Выбери действие:", reply_markup=get_main_menu())
        await callback.answer()

    @dp.callback_query(F.data == "list")
    async def process_list(callback: CallbackQuery, state: FSMContext):
        await state.clear()
        text, kb, _ = build_page_view(callback.from_user.id, page=1)
        await safe_edit(callback.message, text, reply_markup=kb)
        await callback.answer()

    @dp.callback_query(F.data.startswith("page:"))
    async def process_page(callback: CallbackQuery):
        try:
            page = int(callback.data.split(":", 1)[1])
        except (IndexError, ValueError):
            await callback.answer("❌ Некорректная страница", show_alert=True)
            return
        text, kb, _ = build_page_view(callback.from_user.id, page)
        await safe_edit(callback.message, text, reply_markup=kb)
        await callback.answer()

    @dp.callback_query(F.data == "noop")
    async def process_noop(callback: CallbackQuery):
        await callback.answer()

    @dp.callback_query(F.data.startswith("done:"))
    async def process_done(callback: CallbackQuery):
        try:
            _, tid_str, page_str = callback.data.split(":", 2)
            task_id, page = int(tid_str), int(page_str)
        except (ValueError, IndexError):
            await callback.answer("❌ Некорректная задача", show_alert=True)
            return
        result = logic.mark_completed(callback.from_user.id, task_id)
        text, kb, _ = build_page_view(callback.from_user.id, page)
        await safe_edit(callback.message, f"{text}\n\n{result}", reply_markup=kb)
        await callback.answer(result)

    @dp.callback_query(F.data.startswith("del:"))
    async def process_delete(callback: CallbackQuery):
        try:
            _, tid_str, page_str = callback.data.split(":", 2)
            task_id, page = int(tid_str), int(page_str)
        except (ValueError, IndexError):
            await callback.answer("❌ Некорректная задача", show_alert=True)
            return
        result = logic.delete_task(callback.from_user.id, task_id)
        text, kb, _ = build_page_view(callback.from_user.id, page)
        await safe_edit(callback.message, f"{text}\n\n{result}", reply_markup=kb)
        await callback.answer(result)

    @dp.callback_query(F.data.startswith("edit:"))
    async def process_edit_start(callback: CallbackQuery, state: FSMContext):
        try:
            _, tid_str, page_str = callback.data.split(":", 2)
            task_id, page = int(tid_str), int(page_str)
        except (ValueError, IndexError):
            await callback.answer("❌ Некорректная задача", show_alert=True)
            return
        await state.update_data(edit_task_id=task_id, edit_page=page)
        await state.set_state(EditTaskStates.waiting_for_new_text)
        await safe_edit(callback.message, f"✏️ Введи новый текст для задачи #{task_id}:\n\n_/cancel — отмена_", reply_markup=get_cancel_keyboard())
        await callback.answer()

    @dp.message(EditTaskStates.waiting_for_new_text)
    async def process_edit_text(message: types.Message, state: FSMContext):
        data = await state.get_data()
        task_id = data.get("edit_task_id")
        page = data.get("edit_page", 1)
        if task_id is None:
            await state.clear()
            await message.answer("❌ Что-то пошло не так. Открой список заново.", reply_markup=get_main_menu())
            return
        new_text = (message.text or "").strip()
        if not new_text:
            await message.answer("❌ Текст не может быть пустым. Попробуй ещё раз:")
            return
        result = logic.update_task(message.from_user.id, task_id, new_text)
        await state.clear()
        text, kb, _ = build_page_view(message.from_user.id, page)
        await message.answer(f"{text}\n\n{result}", reply_markup=kb)

    @dp.callback_query(F.data == "calendar")
    async def process_calendar(callback: CallbackQuery, state: FSMContext):
        await state.clear()
        now = datetime.now()
        kb = get_calendar_keyboard(callback.from_user.id, now.year, now.month)
        await safe_edit(callback.message, "📅 **Выбери день в календаре:**", reply_markup=kb)
        await callback.answer()

    @dp.callback_query(F.data.startswith("cal_nav:"))
    async def process_cal_nav(callback: CallbackQuery):
        date_str = callback.data.split(":", 1)[1]
        year, month = map(int, date_str.split("-"))
        kb = get_calendar_keyboard(callback.from_user.id, year, month)
        await safe_edit(callback.message, "📅 **Выбери день в календаре:**", reply_markup=kb)
        await callback.answer()

    @dp.callback_query(F.data.startswith("cal_day:"))
    async def process_cal_day(callback: CallbackQuery):
        date_str = callback.data.split(":", 1)[1]  # формат YYYY-MM-DD
        year, month, day = map(int, date_str.split("-"))
        
        tasks_text = logic.get_tasks_for_date(callback.from_user.id, date_str)
        
        # Кнопка "Добавить задачу"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить задачу", callback_data=f"cal_add:{date_str}")],
            [InlineKeyboardButton(text="🔙 Назад в календарь", callback_data="calendar")]
        ])
        
        await safe_edit(
            callback.message, 
            f"📅 **Задачи на {day:02d}.{month:02d}.{year}:**\n\n{tasks_text}", 
            reply_markup=kb
        )
        await callback.answer()

    @dp.callback_query(F.data.startswith("cal_add:"))
    async def process_cal_add(callback: CallbackQuery, state: FSMContext):
        date_str = callback.data.split(":", 1)[1]  # Достаем дату из кнопки
        
        # Сохраняем дату в состояние
        await state.update_data(cal_deadline=date_str)
        await state.set_state(AddTaskStates.waiting_for_text)
        
        # Меняем сообщение на просьбу ввести текст
        await safe_edit(
            callback.message,
            f"✍️ Напиши текст задачи на {date_str}:\n\n_/cancel — отмена_",
            reply_markup=get_cancel_keyboard()
        )
        await callback.answer()

    @dp.callback_query(F.data == "stats")
    async def process_stats(callback: CallbackQuery):
        result = logic.get_stats(callback.from_user.id)
        await safe_edit(callback.message, result, reply_markup=get_main_menu())
        await callback.answer()

    @dp.callback_query(F.data == "clear")
    async def process_clear(callback: CallbackQuery):
        result = logic.clear_completed(callback.from_user.id)
        await safe_edit(callback.message, result, reply_markup=get_main_menu())
        await callback.answer()

    @dp.callback_query(F.data == "export")
    async def process_export(callback: CallbackQuery):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📄 Скачать TXT", callback_data="export_txt")],
            [InlineKeyboardButton(text="📊 Скачать CSV (Excel)", callback_data="export_csv")],
            [InlineKeyboardButton(text="🔙 В главное меню", callback_data="menu")]
        ])
        await safe_edit(callback.message, "📤 **Экспорт задач**\n\nВыбери формат файла:", reply_markup=kb)
        await callback.answer()

    @dp.callback_query(F.data == "export_txt")
    async def process_export_txt(callback: CallbackQuery):
        content = logic.export_tasks_txt(callback.from_user.id)
        if content == "Список задач пуст!":
            await callback.answer("❌ У тебя пока нет задач!", show_alert=True)
            return
        file = types.BufferedInputFile(content.encode("utf-8"), filename="my_tasks.txt")
        await callback.message.answer_document(document=file, caption="📄 Твои задачи в формате TXT")
        await callback.answer()

    @dp.callback_query(F.data == "export_csv")
    async def process_export_csv(callback: CallbackQuery):
        content = logic.export_tasks_csv(callback.from_user.id)
        if content is None:
            await callback.answer("❌ У тебя пока нет задач!", show_alert=True)
            return
        file = types.BufferedInputFile(content, filename="my_tasks.csv")
        await callback.message.answer_document(document=file, caption="📊 Твои задачи в формате CSV (для Excel)")
        await callback.answer()

    @dp.callback_query(F.data == "help")
    async def process_help(callback: CallbackQuery):
        help_text = (
            "❓ **Помощь**\n\n"
            "Я помогаю управлять твоими делами. Вот что я умею:\n\n"
            "➕ **Добавить задачу**\n"
            "Нажми кнопку в меню или напиши `/add Купить хлеб`\n"
            "После ввода текста я предложу выбрать срок.\n\n"
            "📋 **Мои задачи**\n"
            "Покажу список всех дел. Под каждой задачей есть кнопки:\n"
            "✅ — отметить выполненной\n"
            "✏️ — редактировать текст\n"
            "🗑 — удалить\n"
            "Если задач много, появятся кнопки для перелистывания страниц.\n\n"
            "📅 **Календарь**\n"
            "Покажу сетку на месяц. Нажми на день, чтобы увидеть список.\n\n"
            "📊 **Статистика**\n"
            "Покажу, сколько всего задач, сколько выполнено и сколько осталось.\n\n"
            "🧹 **Очистить выполненные**\n"
            "Одним кликом удалю все задачи, которые уже выполнены.\n\n"
            "📤 **Экспорт**\n"
            "Скачай свои задачи в формате TXT или CSV (для Excel).\n\n"
            "❌ **Отмена**\n"
            "Если передумали вводить текст или дату, нажмите кнопку «❌ Отмена» под сообщением или отправьте `/cancel`.\n\n"
            "💡 *Совет: сроки просроченных задач подсвечиваются красным 🔴, а сегодняшних — жёлтым 🟡.*"
        )
        await safe_edit(callback.message, help_text, reply_markup=get_main_menu())
        await callback.answer()

    try:
        await dp.start_polling(bot, polling_timeout=30)
    except Exception as e:
        logging.error(f"Произошла ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())