"""POLYSPAN_HOME: every file Polyspan writes on its own goes to one folder, never to the working directory."""
import json
import os
import subprocess
import sys

from services import envfile, logger, paths, tracking_settings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_without_polyspan_home_the_project_folder_is_the_home(monkeypatch):
    monkeypatch.delenv('POLYSPAN_HOME', raising=False)
    assert paths.home() == ROOT
    assert paths.resolve('data/tracking.db') == os.path.join(ROOT, 'data', 'tracking.db')


def test_with_polyspan_home_relative_paths_go_there(monkeypatch, tmp_path):
    monkeypatch.setenv('POLYSPAN_HOME', str(tmp_path))
    assert paths.home() == str(tmp_path)
    assert paths.resolve('logs/x.log') == os.path.join(str(tmp_path), 'logs', 'x.log')


def test_absolute_memory_and_empty_paths_are_left_alone(monkeypatch, tmp_path):
    monkeypatch.setenv('POLYSPAN_HOME', str(tmp_path))
    absolute = os.path.join(str(tmp_path), 'elsewhere', 'a.db')
    assert paths.resolve(absolute) == absolute
    assert paths.resolve(':memory:') == ':memory:'
    assert paths.resolve('') == '' and paths.resolve(None) is None


def _child(home, cwd, code, extra_env=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ('POLYSPAN_ENV_FILE', 'DRY_RUN', 'ENABLE_EMAIL_SENDING') and not k.startswith('TRACKING_')}
    env['POLYSPAN_HOME'] = str(home)
    env.update(extra_env or {})
    out = subprocess.run([sys.executable, '-c', f"import sys; sys.path.insert(0, {ROOT!r}); {code}"],
                         cwd=str(cwd), env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout


def test_a_process_started_elsewhere_writes_logs_db_and_lock_into_the_home(tmp_path):
    home, cwd = tmp_path / 'home', tmp_path / 'somewhere-else'
    home.mkdir()
    cwd.mkdir()
    code = ("import main, json; "
            "store, settings = main.build_store(); "
            "from services.logger import get_logger; get_logger('t').info('hello'); "
            "from services.run_lock import RunLock; l = RunLock(main.LOCK_PATH); l.acquire(); l.release(); "
            "print(json.dumps({'db': settings.db_path, 'lock': main.LOCK_PATH, 'log': main.REFRESH_LOG}))")
    reported = json.loads(_child(home, cwd, code).strip().splitlines()[-1])
    assert reported['db'] == os.path.join(str(home), 'data', 'tracking.db')
    assert reported['lock'].startswith(str(home)) and reported['log'].startswith(str(home))
    assert (home / 'data' / 'tracking.db').is_file()
    assert (home / 'data' / 'polyspan.lock').is_file()
    assert (home / 'logs' / 'execution.log').is_file()
    assert list(cwd.iterdir()) == []                     # nothing was written into the working directory


def test_the_env_file_of_the_home_is_used_and_its_safe_defaults_hold(tmp_path):
    home = tmp_path / 'home'
    home.mkdir()
    code = "import config; print(config.DRY_RUN, config.ENABLE_EMAIL_SENDING, config.TEMPLATES_DIR)"
    dry, enabled, templates = _child(home, tmp_path, code).split()
    assert (dry, enabled) == ('True', 'False')           # no .env in the home: the code defaults are safe
    assert templates == os.path.join(str(home), 'templates')
    (home / '.env').write_text('TEMPLATES_DIR=my-templates\n', encoding='utf-8')
    dry, enabled, templates = _child(home, tmp_path, code).split()
    assert (dry, enabled) == ('True', 'False')
    assert templates == os.path.join(str(home), 'my-templates')


def test_importing_the_logger_creates_no_folder(tmp_path):
    home = tmp_path / 'home'
    home.mkdir()
    _child(home, tmp_path, "import services.logger")
    assert list(home.iterdir()) == []


def test_polyspan_home_and_subpaths_with_spaces_stay_inside_home(monkeypatch, tmp_path):
    spaced_home = tmp_path / 'My Polyspan Home'
    monkeypatch.setenv('POLYSPAN_HOME', str(spaced_home))
    monkeypatch.delenv('POLYSPAN_ENV_FILE', raising=False)
    monkeypatch.delenv('TRACKING_DB_PATH', raising=False)
    expected_home = str(spaced_home)
    derived = [
        os.path.join(logger.log_dir(), 'execution.log'),
        tracking_settings.load_settings().db_path,
        paths.resolve(os.path.join('data', 'polyspan.lock')),
        envfile.env_file(),
        paths.resolve('my templates/custom file.txt'),
    ]
    assert paths.home() == expected_home
    for path in derived:
        assert os.path.isabs(path)
        assert os.path.commonpath([expected_home, path]) == expected_home


def test_relative_polyspan_home_resolves_to_cwd_and_survives_chdir(monkeypatch, tmp_path):
    start_dir = tmp_path / 'start dir'
    other_dir = tmp_path / 'other dir'
    start_dir.mkdir()
    other_dir.mkdir()
    monkeypatch.chdir(start_dir)
    monkeypatch.setenv('POLYSPAN_HOME', 'rel-home')
    monkeypatch.delenv('POLYSPAN_ENV_FILE', raising=False)
    monkeypatch.delenv('TRACKING_DB_PATH', raising=False)
    expected_home = os.path.join(str(start_dir), 'rel-home')
    assert paths.home() == expected_home
    assert envfile.env_file() == os.path.join(expected_home, '.env')
    assert os.path.join(logger.log_dir(), 'execution.log') == os.path.join(expected_home, 'logs', 'execution.log')
    assert tracking_settings.load_settings().db_path == os.path.join(expected_home, 'data', 'tracking.db')
    assert paths.resolve(os.path.join('data', 'polyspan.lock')) == os.path.join(expected_home, 'data', 'polyspan.lock')
    monkeypatch.chdir(other_dir)
    assert paths.home() == expected_home
    assert envfile.env_file() == os.path.join(expected_home, '.env')
    assert os.path.join(logger.log_dir(), 'execution.log') == os.path.join(expected_home, 'logs', 'execution.log')
    assert tracking_settings.load_settings().db_path == os.path.join(expected_home, 'data', 'tracking.db')
    assert paths.resolve(os.path.join('data', 'polyspan.lock')) == os.path.join(expected_home, 'data', 'polyspan.lock')
