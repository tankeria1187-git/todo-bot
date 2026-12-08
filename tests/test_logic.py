import pytest
from core.logic import (
    add_task, 
    get_deadline_status, 
    get_all_tasks, 
    delete_task, 
    mark_completed
)
from datetime import datetime, timedelta

@pytest.fixture
def mock_repo(tmp_path, monkeypatch):
    from core.database import TaskRepository
    temp_repo = TaskRepository(db_path=str(tmp_path / "test.db"))
    monkeypatch.setattr("core.logic.repo", temp_repo)
    return temp_repo

def test_add_task_success(mock_repo):
    result = add_task(user_id=1, text="Тестовая задача")
    assert "✅" in result

def test_add_task_empty_text(mock_repo):
    result = add_task(user_id=1, text="")
    assert result == "❌ Задача не может быть пустой!"

def test_add_task_only_spaces(mock_repo):
    result = add_task(user_id=1, text="   ")
    assert result == "❌ Задача не может быть пустой!"    

def test_all_tasks_empty(mock_repo):
    result = get_all_tasks(user_id=1)
    assert result == "Список задач пуст!"
    
def test_all_tasks_not_empty(mock_repo):
    mock_repo.add_task(user_id=1, text="Тестовая задача")
    result = get_all_tasks(user_id=1)
    assert "Тестовая задача" in result
    assert "[❌]" in result
   
def test_deadline_overdue():
    overdue = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    result = get_deadline_status(overdue)
    assert result == "overdue"
    
def test_deadline_today():
    today = datetime.now().strftime("%Y-%m-%d")
    result = get_deadline_status(today)
    assert result == "today"

def test_deadline_soon():
    soon = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
    result = get_deadline_status(soon)
    assert result == "soon"
    
def test_deadline_normal():
    normal = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
    result = get_deadline_status(normal)
    assert result == "normal"
    
def test_deadline_invalid_format():
    invalid_format = "неправильный-формат"
    result = get_deadline_status(invalid_format)
    assert result == "none"
    
def test_deadline_empty_string():
    result = get_deadline_status("")
    assert result == "none"

def test_deadline_none():
    result = get_deadline_status(None)
    assert result == "none"
    
def test_delete_task_success(mock_repo):
    task_id = mock_repo.add_task(user_id=1, text="Тестовая задача")
    result = delete_task(user_id=1, task_id=task_id)    
    assert "удалена" in result

def test_delete_task_not_found(mock_repo):
    result = delete_task(user_id=1, task_id=999) 
    assert "не найдена" in result
    
def test_mark_completed_success(mock_repo):
    task_id = mock_repo.add_task(user_id=1, text="Тестовая задача") 
    result = mark_completed(user_id=1, task_id=task_id)
    assert "выполнена" in result

def test_mark_completed_not_found(mock_repo):
    result = mark_completed(user_id=1, task_id=999)
    assert "не найдена" in result