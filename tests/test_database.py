import pytest
from core.database import TaskRepository


@pytest.fixture
def repo(tmp_path):
    db_path = str(tmp_path / "test.db")
    return TaskRepository(db_path=db_path)


def test_add_task_to_memory_db(repo):
    new_id = repo.add_task(user_id=1, text="Купить хлеб")
    assert new_id == 1
    
    tasks = repo.get_all_tasks(user_id=1)
    assert len(tasks) == 1
    assert tasks[0]["task"] == "Купить хлеб"
    assert tasks[0]["completed"] is False