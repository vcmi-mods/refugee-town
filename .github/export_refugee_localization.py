#!/usr/bin/env python3
"""Collect translation evidence per mutually exclusive Refugee edition in CI.

The VCMI exporter creates its own preset and tries to enable submods. Merely
setting modSettings.json is not isolation. Stage one edition at a time; never
copy exports back into the source tree or delete existing translations.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

EDITIONS = ('01origins', '02renaissance', '03reborn', '04modern')


def load_json(path):
    with path.open(encoding='utf-8-sig') as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError(f'Expected localization object: {path}')
    return data


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def collect_keys(exported, edition):
    keys = set()
    edition_keys = set()
    files = []
    for path in sorted(exported.rglob('*.json')):
        rel = path.relative_to(exported)
        if path.name.lower() != 'english.json':
            continue
        data = load_json(path)
        current = {key for key in data if not key.startswith('mod.')}
        keys.update(current)
        # VCMI 1.8 builds differ: some flatten submod texts into the
        # parent Content/translation/english.json. Text IDs, not file paths,
        # identify the edition in both flat and split exports.
        for key in current:
            qualified = '.' + key.lower() + '.'
            if f'.refugee-town.{edition}.' in qualified:
                edition_keys.add(key)
            for other in EDITIONS:
                if other != edition and f'.refugee-town.{other}.' in qualified:
                    raise RuntimeError(f'{edition}: foreign edition string {key}')
        files.append({'path': rel.as_posix(), 'keys': len(current)})
    if not edition_keys:
        raise RuntimeError(f'No English game strings exported from {edition}')
    return keys, edition_keys, files


def compare_sources(root, edition, keys):
    result = []
    for path in sorted((root / 'mods' / edition).rglob('*.json')):
        if 'translation' not in [part.lower() for part in path.parts]:
            continue
        data = load_json(path)
        source = {key for key in data if not key.startswith('mod.')}
        missing = sorted(source - keys)
        result.append({'path': path.relative_to(root).as_posix(),
                       'source_keys': len(source), 'matched': len(source) - len(missing),
                       'unmatched': missing})
    return result


def main():
    # Never clear exports or change an installed mod on a developer's machine.
    if os.environ.get('GITHUB_ACTIONS') != 'true' or not os.environ.get('RUNNER_TEMP'):
        raise RuntimeError('This evidence collector is for the disposable GitHub runner only')
    root = Path.cwd().resolve()
    mod_id = os.environ.get('MOD_NAME', 'refugee-town')
    if mod_id != 'refugee-town':
        raise RuntimeError(f'Unexpected mod id: {mod_id}')
    home = Path.home()
    install = home / '.local/share/vcmi/Mods' / mod_id
    if not install.is_symlink() or install.resolve() != root:
        raise RuntimeError('Expected the CI installation symlink to point at the checkout')
    original_target = os.readlink(install)
    settings = home / '.config/vcmi/modSettings.json'
    original_settings = settings.read_bytes() if settings.is_file() else None
    exported = home / '.cache/vcmi/extracted/translationFull' / mod_id
    out = Path(os.environ['RUNNER_TEMP']) / 'refugee-localization'
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for edition in EDITIONS:
        edition_out = out / edition
        edition_out.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='refugee-loc-', dir=os.environ['RUNNER_TEMP']) as temp:
            stage = Path(temp)
            shutil.copy2(root / 'mod.json', stage / 'mod.json')
            shutil.copytree(root / 'content', stage / 'content')
            shutil.copytree(root / 'mods' / edition, stage / 'mods' / edition)
            if exported.is_symlink():
                raise RuntimeError('Refusing to delete symlinked export directory')
            if exported.exists():
                shutil.rmtree(exported)
            install.unlink()
            try:
                install.symlink_to(stage, target_is_directory=True)
                write_json(settings, {'activePreset': 'default', 'presets': {'default': {
                    'mods': ['vcmi', 'core', mod_id], 'settings': {mod_id: {edition: True}}}}})
                with (edition_out / 'export.log').open('wb') as log:
                    run = subprocess.run(['vcmiserver', f'--translate-mod={mod_id}'],
                                         stdout=log, stderr=subprocess.STDOUT, check=False)
                if exported.is_dir():
                    shutil.copytree(exported, edition_out / 'export', dirs_exist_ok=True)
                if run.returncode:
                    raise RuntimeError(f'{edition}: exporter exited {run.returncode}; see export.log')
                keys, edition_keys, files = collect_keys(edition_out / 'export', edition)
                result = {'edition': edition, 'edition_export_keys': len(edition_keys),
                          'export_union_keys': len(keys), 'files': files,
                          'comparison': compare_sources(root, edition, keys),
                          'status': 'EXPORTED; REVIEW_UNMATCHED_KEYS'}
                write_json(edition_out / 'comparison.json', result)
                summary[edition] = {'edition_export_keys': len(edition_keys),
                                    'unmatched_occurrences': sum(len(x['unmatched']) for x in result['comparison'])}
                write_json(out / 'summary.json', summary)
                print(f'{edition}: exported {len(edition_keys)} edition keys; see comparison.json')
            finally:
                if install.is_symlink():
                    install.unlink()
                if not install.exists():
                    install.symlink_to(original_target, target_is_directory=True)
                if original_settings is not None:
                    settings.write_bytes(original_settings)
                else:
                    settings.unlink(missing_ok=True)
    assert set(summary) == set(EDITIONS)
    print('Four isolated exports completed; unmatched keys require review, never automatic deletion.')


if __name__ == '__main__':
    main()
