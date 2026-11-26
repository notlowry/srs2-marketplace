"""Запуск настоящих сбоев только проекта srs2-marketplace (Python3.9+ на host).

Не использует Docker socket внутри тестовых контейнеров, не удаляет данные.
Восстанавливает обычный Order/Kafka после fault tests, даже при ошибке pytest.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ['docker', 'compose', '--project-name', 'srs2-marketplace',
        '-f', str(ROOT / 'docker-compose.yml'), '-f', str(ROOT / 'docker-compose.test.yml')]


def run(command, capture=False):
    result = subprocess.run(command, cwd=ROOT, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def compose(*args, extra=None, capture=False):
    command = BASE + (['-f', str(ROOT / extra)] if extra else [])
    return run(command + list(args), capture=capture)


def probe(*args, env=None):
    command = ['run', '--rm', '--no-deps', '-v', str(ROOT / 'tests') + ':/app/tests:ro',
               '-v', str(ROOT / 'scripts') + ':/app/scripts:ro']
    if env:
        command += ['-e', env]
    compose(*(command + ['tests'] + list(args)))


def up_project():
    # Compose2.39 --wait считает seed Exited0 ошибкой, если job не является
    # dependency другого сервиса. Проверяем завершённые jobs отдельно.
    compose('up', '-d')
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        output = compose('ps', '--all', '--format', 'json', capture=True)
        rows = json.loads(output) if output.startswith('[') else [json.loads(line) for line in output.splitlines()]
        required={name for name,service in json.loads((ROOT/'docker-compose.yml').read_text())['services'].items() if not service.get('profiles')}
        rows = [row for row in rows if row['Service'] in required]
        ready = {row['Service'] for row in rows} == required
        for row in rows:
            if row['Service'] in ('migrate', 'seed'):
                ready = ready and row['State'] == 'exited' and row.get('ExitCode') == 0
            else:
                ready = ready and row['State'] == 'running' and row.get('Health', '') in ('', 'healthy')
        if ready:
            return
        time.sleep(1)
    raise RuntimeError('Не дождались readiness20процессов и migrate/seed Exited0')


def fault(kind):
    outbox = kind == 'outbox'
    override = 'docker-compose.crash-test.yml' if outbox else 'docker-compose.saga-test.yml'
    test = 'test_crash' if outbox else 'test_saga_crash'
    flag = 'RUN_CRASH_TEST=1' if outbox else 'RUN_SAGA_CRASH_TEST=1'
    marker = '/tmp/outbox-crashed' if outbox else '/tmp/saga-crashed'
    try:
        compose('up', '-d', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '120', 'order', extra=override)
        container = compose('ps', '-q', 'order', capture=True)
        before = int(run(['docker', 'inspect', '--format', '{{.RestartCount}}', container], capture=True))
        probe('pytest', '-q', 'tests/integration/' + test + '.py',
              '--junitxml=/app/artifacts/' + kind + '-verified.xml', env=flag)
        after = int(run(['docker', 'inspect', '--format', '{{.RestartCount}}', container], capture=True))
        assert after > before, 'Тест не вызвал реального перезапуска Order'
        compose('exec', '-T', 'order', 'python', '-c',
                'from pathlib import Path; assert Path(' + repr(marker) + ').is_file()')
        print('PASS: ' + kind + ', реальный Docker restart ' + str(before) + '→' + str(after), flush=True)
        return {'scenario': kind, 'status': 'passed', 'restarts_before': before, 'restarts_after': after, 'marker': marker}
    finally:
        compose('up', '-d', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '120', 'order')


def broker():
    try:
        compose('stop', 'kafka')
        probe('python', '-m', 'scripts.broker_probe', 'write')
    finally:
        compose('up', '-d', '--no-deps', '--wait', '--wait-timeout', '120', 'kafka')
    probe('python', '-m', 'scripts.broker_probe', 'verify')
    return {'scenario': 'broker', 'status': 'passed', 'actual_kafka_stop_up': True}


def persistence():
    probe('python', '-m', 'scripts.persistence_probe', 'write')
    try:
        compose('stop')
    finally:
        up_project()
    probe('python', '-m', 'scripts.persistence_probe', 'verify')
    return {'scenario': 'persistence', 'status': 'passed', 'actual_project_stop_up': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', choices=['all', 'outbox', 'saga', 'broker', 'persistence'], default='all')
    args = parser.parse_args()
    output = ROOT / 'artifacts/public'
    output.mkdir(parents=True, exist_ok=True)
    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'project': 'srs2-marketplace', 'results': []}
    started = time.monotonic()
    try:
        compose('config', '--quiet')
        up_project()
        for scenario in (['outbox', 'saga', 'broker', 'persistence'] if args.scenario == 'all' else [args.scenario]):
            result = fault(scenario) if scenario in ('outbox', 'saga') else globals()[scenario]()
            report['results'].append(result)
        report['status'] = 'passed'
    except BaseException as error:
        report.update(status='failed', error_type=type(error).__name__)
        raise
    finally:
        report['duration_seconds'] = round(time.monotonic() - started, 2)
        (output / ('resilience-' + args.scenario + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
