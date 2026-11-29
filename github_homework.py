"""Read a bounded sample of a public GitHub repository for homework review."""

import json
import re
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from email_verification import normalize_email


MAX_WORK = 12000
MAX_TREE = 8 * 1024 * 1024
SOURCE_EXTENSIONS = {
    '.c', '.cc', '.cpp', '.cs', '.css', '.go', '.h', '.hpp', '.html', '.java',
    '.js', '.jsx', '.kt', '.mjs', '.php', '.py', '.rb', '.rs', '.sql', '.swift',
    '.ts', '.tsx', '.vue',
}
SKIPPED_FOLDERS = {'build', 'dist', 'node_modules', 'target', 'vendor'}


def repository_url(value):
    match = re.fullmatch(
        r'https://(?:www\.)?github\.com/([a-z\d-]{1,39})/([a-z\d_.-]{1,100})'
        r'(?:/(?:tree|blob)/[^?#\s]+)?/?(?:[?#][^\s]*)?',
        value.strip(), re.IGNORECASE | re.ASCII,
    )
    if not match:
        raise ValueError('Enter a public GitHub repository link, such as https://github.com/owner/project.')
    owner, repo = match.groups()
    if repo.lower().endswith('.git'):
        repo = repo[:-4]
    if repo in {'', '.', '..'}:
        raise ValueError('Enter a valid GitHub repository name.')
    return f'https://github.com/{owner.lower()}/{repo.lower()}'


def load_project_catalog(instance_path):
    path = Path(instance_path) / 'homework-projects.json'
    if not path.exists():
        return ()
    rows = json.loads(path.read_text(encoding='utf-8-sig'))
    return tuple(dict.fromkeys(
        (normalize_email(row['email']), repository_url(row['url'])) for row in rows
    ))


class GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != 'https' or target.netloc != urlsplit(req.full_url).netloc:
            raise ValueError('GitHub returned an unexpected download address.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_project(value):
    url = repository_url(value)
    owner_and_repo = url.removeprefix('https://github.com/')
    client = build_opener(GitHubRedirect())
    request = Request(f'https://api.github.com/repos/{owner_and_repo}/git/trees/HEAD?recursive=1',
                      headers={'Accept': 'application/vnd.github+json'})

    def read_file(path, limit):
        url = f'https://raw.githubusercontent.com/{owner_and_repo}/HEAD/{quote(path)}'
        with client.open(url, timeout=6) as response:
            return response.read(limit)

    try:
        with client.open(request, timeout=10) as response:
            tree = response.read(MAX_TREE + 1)
        if len(tree) > MAX_TREE:
            raise ValueError('This repository has too many files to sample. Paste the relevant files instead.')
        return project_excerpt(json.loads(tree)['tree'], read_file)
    except (URLError, OSError, KeyError, TypeError, UnicodeError, json.JSONDecodeError):
        raise ValueError('Could not read this GitHub project. Check that it is public, or paste the relevant files.') from None


def project_excerpt(entries, read_file):
    files = []
    for entry in entries:
        if entry.get('type') != 'blob' or entry.get('mode') not in {'100644', '100755'}:
            continue
        parts = PurePosixPath(entry['path']).parts
        if (not parts or parts[0] == '/'
                or any(part.startswith('.') or part.lower() in SKIPPED_FOLDERS for part in parts[:-1])):
            continue
        path = PurePosixPath(*parts)
        name = path.name.lower()
        if name in {'readme.md', 'readme.txt'}:
            kind = 'readme'
        elif path.suffix.lower() in SOURCE_EXTENSIONS and not name.startswith('.'):
            is_test = 'test' in name or any(part.lower() in {'test', 'tests'} for part in parts[:-1])
            kind = 'test' if is_test else 'source'
        else:
            continue
        files.append((kind, path.as_posix(), entry.get('size', 0)))

    # Show a README, implementation and tests before additional files use the review budget.
    files.sort(key=lambda item: (item[1].count('/'), item[1].lower()))
    first_files = [next((item for item in files if item[0] == kind), None)
                   for kind in ('readme', 'source', 'test')]
    ordered = [item for item in first_files if item is not None]
    ordered.extend(item for item in files if item not in first_files)
    excerpts = []
    remaining = MAX_WORK
    for kind, path, size in ordered[:8]:
        heading = f'File: {path[:240]}\n'
        limit = min(1200 if kind == 'readme' else 3500, remaining - len(heading) - 30)
        if limit <= 0:
            break
        try:
            data = read_file(path, limit * 4 + 1)
        except OSError:
            continue
        if b'\x00' in data:
            continue
        content = data.decode('utf-8', errors='replace').strip()
        if not content:
            continue
        truncated = len(content) > limit or size > len(data)
        excerpt = heading + content[:limit] + ('\n[Excerpt truncated]' if truncated else '')
        excerpts.append(excerpt)
        remaining -= len(excerpt) + 2
    if not excerpts:
        raise ValueError('This repository has no readable source files or README. Paste the relevant files instead.')
    return '\n\n'.join(excerpts)
