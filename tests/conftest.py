"""Fixtures compartilhadas para manter os dados de avaliação isolados durante os testes."""

import pytest


@pytest.fixture(autouse=True)
def isolated_evaluation_data(tmp_path, monkeypatch):
    """Direciona o banco de avaliação para um diretório temporário em cada teste."""
    monkeypatch.setenv('RAGNAR_EVALUATION', str(tmp_path / 'evaluation.sqlite3'))
