#!/usr/bin/env python3
"""Check supplied release evidence. Python 3.11+, standard library only."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
import zipfile

MAX_ARCHIVE = 64 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_LOG = 1024 * 1024
MAX_JSON = 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict), 'expected JSON object')
    require(set(required) <= value.keys() <= set(required) | set(optional),
            'missing or unknown fields: ' + ', '.join(required))


def hex_value(value, lengths):
    return isinstance(value, str) and len(value) in lengths and re.fullmatch('[0-9a-f]+', value)


def bounded_read(path, limit):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, f'file exceeds {limit} bytes: {path.name}')
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key: ' + key)
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=no_duplicate_keys)


def relative_path(value):
    require(isinstance(value, str) and value and '\\' not in value,
            'paths must use nonempty relative forward-slash names')
    parts = value.split('/')
    require(all(part not in ('', '.', '..') and not re.search(r'[<>:"|?*\x00-\x1f]', part)
                and not part.endswith((' ', '.'))
                and part.split('.')[0].upper() not in
                {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)),
                 *(f'LPT{i}' for i in range(1, 10))} for part in parts),
            'unsafe relative path: ' + value)
    return PurePosixPath(value)


def input_path(base, value):
    relative = relative_path(value)
    path = (base / relative).resolve()
    require(path.is_relative_to(base), 'input path escapes manifest directory')
    return path


def argv_valid(value):
    return isinstance(value, list) and bool(value) and all(
        isinstance(item, str) and bool(item) and '\x00' not in item for item in value)


def validate_manifest(manifest, expected):
    fields(manifest, ('schema_version', 'source_commit', 'artifact', 'test_records'), ('smoke',))
    require(type(manifest['schema_version']) is int and manifest['schema_version'] == 1,
            'schema_version must be 1')
    require(hex_value(expected, (40, 64)), 'expected commit must be full lowercase Git hex')
    require(manifest['source_commit'] == expected, 'source commit does not match expected commit')
    artifact = manifest['artifact']
    fields(artifact, ('path', 'sha256', 'published_url'))
    require(hex_value(artifact['sha256'], (64,)), 'invalid artifact SHA-256')
    require(isinstance(artifact['published_url'], str), 'published_url must be a string')
    url = urlsplit(artifact['published_url'])
    require(url.scheme == 'https' and url.hostname and not url.username and not url.password
            and not url.query and not url.fragment, 'URL must be public HTTPS without credentials/query/fragment')
    require(isinstance(manifest['test_records'], list) and 1 <= len(manifest['test_records']) <= 100,
            'one to 100 test records required')
    if 'smoke' in manifest:
        smoke = manifest['smoke']
        fields(smoke, ('argv', 'timeout_seconds'))
        require(argv_valid(smoke['argv']) and len(smoke['argv']) >= 2
                and smoke['argv'][0] == '{python}', 'smoke argv must start with {python} and a relative script')
        relative_path(smoke['argv'][1])
        require(smoke['argv'][1].endswith('.py') and not smoke['argv'][1].startswith('-'),
                'smoke requires a relative .py script')
        require(type(smoke['timeout_seconds']) is int and 1 <= smoke['timeout_seconds'] <= 60,
                'smoke timeout must be an integer from 1 to 60')


def extract(data, destination):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        require(0 < len(entries) <= 1000, 'ZIP must contain 1 to 1000 entries')
        total = 0
        names = {}
        for item in entries:
            path = relative_path(item.filename.rstrip('/') if item.is_dir() else item.filename)
            mode = item.external_attr >> 16
            kind = stat.S_IFMT(mode)
            require(kind in (0, stat.S_IFREG, stat.S_IFDIR), 'ZIP symlink or special file rejected')
            require(not item.flag_bits & 1, 'encrypted ZIP rejected')
            key = str(path).casefold()
            require(key not in names, 'duplicate or case-colliding ZIP path')
            names[key] = item.is_dir()
            total += item.file_size
            require(total <= MAX_EXPANDED, 'expanded ZIP exceeds 128 MiB')
        for key in names:
            for parent in PurePosixPath(key).parents:
                require(str(parent) not in names or names[str(parent)], 'ZIP file/directory collision')
        written = 0
        for item in entries:
            target = destination / item.filename
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open('xb') as output:
                while chunk := source.read(65536):
                    written += len(chunk)
                    require(written <= MAX_EXPANDED, 'expanded ZIP exceeds 128 MiB')
                    output.write(chunk)


def run_smoke(data, smoke, output, result):
    with tempfile.TemporaryDirectory(prefix='release-evidence-') as directory:
        working = Path(directory)
        extract(data, working)
        script = input_path(working.resolve(), smoke['argv'][1])
        require(script.is_file(), 'declared smoke script is missing')
        command = [sys.executable, '-I', str(script), *smoke['argv'][2:]]
        result['command'] = command
        result['declared_argv'] = smoke['argv']
        result['timeout_seconds'] = smoke['timeout_seconds']
        with (output / 'smoke.log').open('xb') as log:
            process = subprocess.Popen(command, cwd=working, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False)
            exceeded = threading.Event()

            def drain():
                size = 0
                while chunk := process.stdout.read(4096):
                    remaining = MAX_LOG - size
                    log.write(chunk[:max(0, remaining)])
                    size += len(chunk)
                    if size > MAX_LOG:
                        exceeded.set()
                        process.kill()
                        break

            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            timed_out = False
            try:
                process.wait(timeout=smoke['timeout_seconds'])
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
            reader.join(timeout=2)
            result['exit_code'] = process.returncode
            result['timed_out'] = timed_out
            result['output_limit_exceeded'] = exceeded.is_set()
            require(not reader.is_alive(), 'smoke descendants kept output open; run only trusted scripts')
            process.stdout.close()
        result['log_sha256'] = sha(bounded_read(output / 'smoke.log', MAX_LOG))
        require(not timed_out, 'smoke timed out')
        require(not exceeded.is_set(), 'smoke exceeded 1 MiB output limit')
        require(result['exit_code'] == 0, 'smoke returned nonzero exit code')
        result['status'] = 'verified'


def check(args, output):
    report = {'schema_version': 1, 'expected_commit': args.expected_commit,
              'release_verified': False,
              'limitations': ['Supplied records are not rerun; commit/build linkage is an assertion.',
                              'Matching bytes do not authenticate source, download origin, or provenance.',
                              'Smoke is trusted code execution, not a sandbox or full acceptance test.'],
              'local_validation': {'status': 'not_run'}, 'download': {'status': 'not_run'},
              'test_evidence': {'status': 'not_run', 'records': []},
              'smoke': {'status': 'not_run'}}
    stage = 'local_validation'
    try:
        path = Path(args.manifest).resolve()
        raw = bounded_read(path, MAX_JSON)
        (output / 'manifest.json').write_bytes(raw)
        report['manifest_sha256'] = sha(raw)
        manifest = parse(raw)
        validate_manifest(manifest, args.expected_commit)
        artifact = manifest['artifact']
        data = bounded_read(input_path(path.parent, artifact['path']), MAX_ARCHIVE)
        actual = sha(data)
        report['local_validation'].update(artifact_sha256=actual, source_commit=manifest['source_commit'])
        require(actual == artifact['sha256'], 'local artifact SHA-256 mismatch')
        report['test_evidence']['status'] = 'failed'
        for index, record in enumerate(manifest['test_records']):
            fields(record, ('path', 'sha256'))
            require(hex_value(record['sha256'], (64,)), 'invalid test-record SHA-256')
            raw = bounded_read(input_path(path.parent, record['path']), MAX_JSON)
            (output / f'test-record-{index}.json').write_bytes(raw)
            require(sha(raw) == record['sha256'], 'test-record SHA-256 mismatch')
            evidence = parse(raw)
            fields(evidence, ('source_commit', 'command', 'exit_code'))
            require(evidence['source_commit'] == args.expected_commit, 'test-record commit mismatch')
            require(argv_valid(evidence['command']), 'test command must be nonempty argv')
            require(type(evidence['exit_code']) is int, 'test exit_code must be integer')
            report['test_evidence']['records'].append({**evidence, 'sha256': sha(raw),
                                                       'retained_path': f'test-record-{index}.json'})
            require(evidence['exit_code'] == 0, 'supplied test record has nonzero exit code')
        report['test_evidence']['status'] = 'supplied_records_checked'
        report['local_validation']['status'] = 'verified'
        if args.published_artifact:
            stage = 'download'
            downloaded = bounded_read(Path(args.published_artifact), MAX_ARCHIVE)
            report['download'].update(artifact_sha256=sha(downloaded),
                                      declared_url=artifact['published_url'],
                                      origin_verified=False, method='operator_supplied_file')
            require(sha(downloaded) == actual, 'supplied published artifact SHA-256 mismatch')
            report['download']['status'] = 'bytes_match'
            data = downloaded
        if args.run_smoke:
            stage = 'smoke'
            require('smoke' in manifest, 'manifest has no smoke declaration')
            report['smoke']['artifact_sha256'] = sha(data)
            report['smoke']['artifact_input'] = 'published' if args.published_artifact else 'local'
            run_smoke(data, manifest['smoke'], output, report['smoke'])
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        report[stage].update(status='failed', error=str(error))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--output', required=True, help='new directory; never overwritten')
    parser.add_argument('--published-artifact', help='file manually downloaded separately; origin not verified')
    parser.add_argument('--run-smoke', action='store_true', help='execute trusted declared Python script')
    args = parser.parse_args(argv)
    output = Path(args.output)
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        parser.exit(2, f'Cannot create new output directory: {error}\n')
    report = check(args, output)
    (output / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=True) + '\n', encoding='utf-8')
    lines = ['# Release evidence report', '', 'Release provenance verified: **false**', '',
             '| Check | Result |', '| --- | --- |']
    for stage in ('local_validation', 'test_evidence', 'download', 'smoke'):
        lines.append(f'| {stage} | {report[stage]["status"]} |')
    lines.extend(['', *report['limitations'], '', 'Exact commands, hashes and errors: `report.json`.'])
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(str(output / 'report.json'))
    return 1 if any(report[key]['status'] == 'failed' for key in
                    ('local_validation', 'download', 'smoke')) else 0


if __name__ == '__main__':
    raise SystemExit(main())
