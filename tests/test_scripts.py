from argparse import Namespace
import os
import stat

from scripts import configure, create_desktop_launcher


def test_noninteractive_openrouter_configuration_writes_only_local_env(monkeypatch, tmp_path):
    destination = tmp_path / ".env"
    test_key = "test-key-only"
    monkeypatch.setattr(configure, "ENV_PATH", destination)
    monkeypatch.setenv("TEST_OPENROUTER_KEY", test_key)
    args = Namespace(
        non_interactive=True,
        provider="openrouter",
        vision_model="google/gemini-2.5-flash",
        extraction_model=None,
        base_url=None,
        api_key_env="TEST_OPENROUTER_KEY",
    )

    configure._write_env(configure._build_values(args))

    text = destination.read_text(encoding="utf-8")
    assert "LLM_PROVIDER=openrouter" in text
    assert "VISION_MODEL=google/gemini-2.5-flash" in text
    assert f"OPENROUTER_API_KEY={test_key}" in text
    if os.name != "nt":
        assert stat.S_IMODE(destination.stat().st_mode) == 0o600


def test_desktop_launcher_points_to_the_installed_project(monkeypatch, tmp_path):
    monkeypatch.setattr(create_desktop_launcher, "DESKTOP", tmp_path)
    create_desktop_launcher.main()

    if os.name == "nt":
        launcher = tmp_path / "Invoice OCR Extractor.bat"
    else:
        launcher = tmp_path / "Invoice OCR Extractor.command"
    assert launcher.is_file()
    assert str(create_desktop_launcher.PROJECT_ROOT) in launcher.read_text(encoding="utf-8")
