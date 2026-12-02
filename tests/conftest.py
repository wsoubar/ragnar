import pytest


@pytest.fixture(autouse=True)
def isolated_evaluation_data(tmp_path, monkeypatch):
    monkeypatch.setenv('RAGNAR_EVALUATION', str(tmp_path / 'evaluation.sqlite3'))
