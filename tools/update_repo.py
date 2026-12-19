"""Builds repo.json from the repo.json of every plugin repository listed in sources.txt.

Each plugin repository publishes its own releases and keeps its own repo.json on main. This collects those entries
into one list, so Dalamud needs a single URL for all plugins. An entry is only taken if its downloads point at that
plugin's own GitHub releases. If a source can't be read, its entries from the last repo.json stay.

Usage: python3 tools/update_repo.py [--sources sources.txt] [--out repo.json] [--base URL]
Prints "changed" or "unchanged" as the last line.
"""
import argparse
import json
import sys
import urllib.request

REQUIRED = ('Author', 'Name', 'InternalName', 'AssemblyVersion', 'DalamudApiLevel', 'DownloadLinkInstall')
LINKS = ('DownloadLinkInstall', 'DownloadLinkUpdate', 'DownloadLinkTesting')


def read_sources(path):
    with open(path, encoding='utf-8') as f:
        lines = [line.split('#', 1)[0].strip() for line in f]
    sources = [line for line in lines if line]
    for s in sources:
        if s.count('/') != 1 or ' ' in s:
            sys.exit(f'sources.txt: "{s}" is not owner/repository')
    return sources


def fetch(base, source):
    url = f'{base}/{source}/main/repo.json'
    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    return data if isinstance(data, list) else [data]


def belongs(entry, source):
    prefix = f'https://github.com/{source}/releases/download/'
    return all(not entry.get(k) or str(entry[k]).startswith(prefix) for k in LINKS) and bool(entry.get('DownloadLinkInstall'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sources', default='sources.txt')
    parser.add_argument('--out', default='repo.json')
    parser.add_argument('--base', default='https://raw.githubusercontent.com')
    args = parser.parse_args()

    try:
        with open(args.out, encoding='utf-8') as f:
            old = json.load(f)
    except FileNotFoundError:
        old = []

    merged = []
    for source in read_sources(args.sources):
        try:
            entries = fetch(args.base, source)
        except Exception as e:  # network, 404 before the first release, broken JSON
            kept = [e2 for e2 in old if belongs(e2, source)]
            print(f'::warning::{source}: not read ({e}); keeping {len(kept)} entr{"y" if len(kept) == 1 else "ies"}')
            merged.extend(kept)
            continue
        for entry in entries:
            missing = [k for k in REQUIRED if not entry.get(k)]
            if missing:
                print(f'::warning::{source}: an entry lacks {", ".join(missing)}; skipped')
            elif not belongs(entry, source):
                print(f'::warning::{source}: {entry.get("InternalName")} downloads from somewhere else; skipped')
            else:
                merged.append(entry)
                print(f'{source}: {entry["InternalName"]} {entry["AssemblyVersion"]}')

    seen = set()
    for entry in merged:
        if entry['InternalName'] in seen:
            sys.exit(f'{entry["InternalName"]} comes from more than one source')
        seen.add(entry['InternalName'])
    merged.sort(key=lambda e: e['Name'].lower())

    text = json.dumps(merged, indent=2, ensure_ascii=False) + '\n'
    try:
        with open(args.out, encoding='utf-8') as f:
            changed = f.read() != text
    except FileNotFoundError:
        changed = True
    if changed:
        with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    print('changed' if changed else 'unchanged')


if __name__ == '__main__':
    main()
