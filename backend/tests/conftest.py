import pytest
from fastapi.testclient import TestClient

from casting_lab.api.main import app


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    """Client de test branché sur un dossier artifacts/ temporaire, jamais sur le vrai.

    specs : {nom du dossier: contenu brut de son method.json}
    """

    def _make(specs: dict[str, str] | None = None) -> TestClient:
        for name, text in (specs or {}).items():
            folder = tmp_path / name
            folder.mkdir()
            (folder / "method.json").write_text(text, encoding="utf-8")
        monkeypatch.setenv("CASTING_ARTIFACTS", str(tmp_path))
        return TestClient(app)

    return _make
