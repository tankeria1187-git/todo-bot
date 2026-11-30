from core import logic
from datetime import datetime

USER_ID = 1  # Один пользователь в консоли


def main():
    while True:
        print("\n=== СПИСОК ДЕЛ (Консоль) ===")
        print("1. Добавить задачу")
        print("2. Удалить задачу")
        print("3. Отметить выполненной")
        print("4. Показать все задачи")
        print("5. Редактировать задачу")
        print("6. Статистика")
        print("7. Очистить выполненные")
        print("8. Выход")

        choice = input("Выберите действие: ").strip()

        if choice == "1":
            text = input("Введите задачу: ").strip()
            deadline = None
            if " до " in f" {text} ":
                parts = text.rsplit(" до ", 1)
                if len(parts) == 2:
                    maybe_date = parts[1].strip()
                    try:
                        datetime.strptime(maybe_date, "%Y-%m-%d")
                        deadline = maybe_date
                        text = parts[0].strip()
                    except ValueError:
                        pass
            print(logic.add_task(USER_ID, text, deadline))

        elif choice == "2":
            print(logic.get_all_tasks(USER_ID))
            try:
                task_id = int(input("Введите номер задачи для удаления: "))
                print(logic.delete_task(USER_ID, task_id))
            except ValueError:
                print("❌ Введите корректный номер!")

        elif choice == "3":
            print(logic.get_all_tasks(USER_ID))
            try:
                task_id = int(input("Введите номер задачи для отметки: "))
                print(logic.mark_completed(USER_ID, task_id))
            except ValueError:
                print("❌ Введите корректный номер!")

        elif choice == "4":
            print(logic.get_all_tasks(USER_ID))

        elif choice == "5":
            print(logic.get_all_tasks(USER_ID))
            try:
                task_id = int(input("Введите номер задачи для редактирования: "))
            except ValueError:
                print("❌ Введите корректный номер!")
                continue
            new_text = input("Новый текст (пусто — отмена): ").strip()
            if not new_text:
                print("Отменено.")
                continue
            print(logic.update_task(USER_ID, task_id, new_text))

        elif choice == "6":
            print(logic.get_stats(USER_ID))

        elif choice == "7":
            print(logic.clear_completed(USER_ID))

        elif choice == "8":
            print("Выход из программы. До свидания!")
            break

        else:
            print("❌ Неверный выбор. Попробуйте снова.")


if __name__ == "__main__":
    main()