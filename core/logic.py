import csv
import io
from datetime import datetime, date
from core.database import TaskRepository

repo = TaskRepository()


def add_task(user_id, text, deadline=None):
    text = text.strip()
    if not text:
        return "❌ Задача не может быть пустой!"
    new_id = repo.add_task(user_id, text, deadline)
    if deadline:
        return f"✅ Задача #{new_id} добавлена со сроком до {deadline}!"
    return f"✅ Задача #{new_id} добавлена!"


def get_all_tasks(user_id):
    tasks = repo.get_all_tasks(user_id)
    if not tasks:
        return "Список задач пуст!"
    lines = []
    for t in tasks:
        status = "✅" if t["completed"] else "❌"
        deadline_info = f" (до {t['deadline']})" if t["deadline"] else ""
        lines.append(f"{t['id']}. [{status}] {t['task']}{deadline_info}")
    return "\n".join(lines)


def delete_task(user_id, task_id):
    if repo.delete_task(user_id, task_id):
        return f"✅ Задача #{task_id} удалена"
    return f"❌ Задача #{task_id} не найдена"


def mark_completed(user_id, task_id):
    if repo.mark_completed(user_id, task_id):
        return f"✅ Задача #{task_id} выполнена!"
    return f"❌ Задача #{task_id} не найдена"


def update_task(user_id, task_id, new_text):
    new_text = new_text.strip()
    if not new_text:
        return "❌ Новый текст не может быть пустым!"
    if repo.update_task_text(user_id, task_id, new_text):
        return f"✏️ Задача #{task_id} обновлена: {new_text}"
    return f"❌ Задача #{task_id} не найдена"


def get_stats(user_id):
    stats = repo.get_stats(user_id)
    if stats["total"] == 0:
        return "📊 У вас пока нет задач."
    return (
        f"📊 **Статистика:**\n\n"
        f"📌 Всего задач: {stats['total']}\n"
        f"✅ Выполнено: {stats['completed']}\n"
        f"⏳ Осталось: {stats['active']}"
    )


def clear_completed(user_id):
    deleted = repo.clear_completed(user_id)
    if deleted == 0:
        return "🤷 Нет выполненных задач для очистки."
    return f"🧹 Очищено выполненных задач: {deleted}"


def get_raw_tasks(user_id):
    return repo.get_all_tasks(user_id)


def get_deadline_status(deadline_str):
    if not deadline_str:
        return "none"
    try:
        deadline_date = datetime.strptime(deadline_str, "%Y-%m-%d").date()
    except ValueError:
        return "none"
    today = date.today()
    delta = (deadline_date - today).days
    if delta < 0:
        return "overdue"
    elif delta == 0:
        return "today"
    elif delta <= 2:
        return "soon"
    else:
        return "normal"


def format_tasks_page(tasks_page):
    if not tasks_page:
        return "Список задач пуст!"
    lines = []
    for t in tasks_page:
        status = "✅" if t["completed"] else "❌"
        deadline_info = ""
        if t["deadline"]:
            d_status = get_deadline_status(t["deadline"])
            if d_status == "overdue":
                deadline_info = f" 🔴 (просрочено: {t['deadline']})"
            elif d_status == "today":
                deadline_info = f" 🟡 (сегодня: {t['deadline']})"
            elif d_status == "soon":
                deadline_info = f" 🟠 (скоро: {t['deadline']})"
            else:
                deadline_info = f" (до {t['deadline']})"
        lines.append(f"{t['id']}. [{status}] {t['task']}{deadline_info}")
    return "\n".join(lines)


def get_tasks_page(user_id, page: int = 1, per_page: int = 10):
    tasks = repo.get_all_tasks(user_id)
    total = len(tasks)
    if total == 0:
        return [], 1, 1
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    end = start + per_page
    return tasks[start:end], page, total_pages


def get_tasks_for_date(user_id, target_date):
    tasks = repo.get_tasks_by_date(user_id, target_date)
    if not tasks:
        return "На этот день задач нет. 🎉"
    lines = []
    for t in tasks:
        status = "✅" if t["completed"] else "❌"
        lines.append(f"{t['id']}. [{status}] {t['task']}")
    return "\n".join(lines)


def export_tasks_txt(user_id):
    tasks = repo.get_all_tasks(user_id)
    if not tasks:
        return "Список задач пуст!"
    lines = ["=== МОИ ЗАДАЧИ ===\n"]
    for t in tasks:
        status = "[V]" if t["completed"] else "[ ]"
        deadline = f" (до {t['deadline']})" if t["deadline"] else ""
        lines.append(f"{t['id']}. {status} {t['task']}{deadline}")
    return "\n".join(lines)


def export_tasks_csv(user_id):
    tasks = repo.get_all_tasks(user_id)
    if not tasks:
        return None
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["ID", "Задача", "Выполнена", "Срок"])
    for t in tasks:
        writer.writerow([t["id"], t["task"], "Да" if t["completed"] else "Нет", t["deadline"] or ""])
    return output.getvalue().encode("utf-8-sig")