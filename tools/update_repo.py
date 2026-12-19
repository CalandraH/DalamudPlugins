"""Builds repo.json from the repo.json of every plugin repository listed in sources.txt.

Each plugin repository publishes its own releases and keeps its own repo.json on main. This collects those entries
into one list, so Dalamud needs a single URL for all plugins. An entry is only taken if its downloads point at that
plugin's own GitHub releases. If a source can't be read, its entries from the last repo.json stay.

DownloadCount is what GitHub counts for the files of all of the plugin's releases (every install and every update
fetches one), so Dalamud can show it. GitHub is asked with GITHUB_TOKEN if it is set. If it can't be asked, the
count from the last repo.json stays.

Usage: python3 tools/update_repo.py [--sources sources.txt] [--out repo.json] [--base URL] [--api URL]
Prints "changed" or "unchanged" as the last line.
"""
import argparse
import json
import os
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


def downloads(api, source):
    """How often the files of all of the source's releases were downloaded."""
    total, page = 0, 1
    while True:
        request = urllib.request.Request(f'{api}/repos/{source}/releases?per_page=100&page={page}', headers={
            'Accept': 'application/vnd.github+json', 'User-Agent': 'update-repo-json'})
        token = os.environ.get('GITHUB_TOKEN')
        if token:
            request.add_header('Authorization', f'Bearer {token}')
        with urllib.request.urlopen(request, timeout=30) as response:
            releases = json.load(response)
        total += sum(int(a.get('download_count') or 0) for r in releases for a in r.get('assets') or [])
        if len(releases) < 100:
            return total
        page += 1


def belongs(entry, source):
    prefix = f'https://github.com/{source}/releases/download/'
    return all(not entry.get(k) or str(entry[k]).startswith(prefix) for k in LINKS) and bool(entry.get('DownloadLinkInstall'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sources', default='sources.txt')
    parser.add_argument('--out', default='repo.json')
    parser.add_argument('--base', default='https://raw.githubusercontent.com')
    parser.add_argument('--api', default='https://api.github.com')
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
        taken = []
        for entry in entries:
            missing = [k for k in REQUIRED if not entry.get(k)]
            if missing:
                print(f'::warning::{source}: an entry lacks {", ".join(missing)}; skipped')
            elif not belongs(entry, source):
                print(f'::warning::{source}: {entry.get("InternalName")} downloads from somewhere else; skipped')
            else:
                taken.append(entry)
        if len(taken) == 1:
            entry = taken[0]
            try:
                entry['DownloadCount'] = downloads(args.api, source)
            except Exception as e:  # network, rate limit
                last = next((o.get('DownloadCount') for o in old if o.get('InternalName') == entry['InternalName']), None)
                if last is None:
                    print(f'::warning::{source}: downloads not read ({e}); no count yet')
                else:
                    print(f'::warning::{source}: downloads not read ({e}); keeping {last}')
                    entry['DownloadCount'] = last
        elif taken:
            print(f'::warning::{source}: {len(taken)} plugins share the releases; their own DownloadCount stays')
        for entry in taken:
            merged.append(entry)
            count = f' ({entry["DownloadCount"]} downloads)' if 'DownloadCount' in entry else ''
            print(f'{source}: {entry["InternalName"]} {entry["AssemblyVersion"]}{count}')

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
