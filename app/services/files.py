from collections import defaultdict
import hashlib
from pathlib import Path
import stat
import os
import time

from pypdf import PdfReader

DENIED = {".git", ".ssh", ".aws", ".gnupg", ".config", ".kube", "appdata", "windows",
          "programdata", "program files", "program files (x86)", "passwords", "credentials",
          "login data", "cookies", "local state", "ntuser.dat", ".env", ".netrc", "_netrc"}
SECRET_EXTENSIONS = {".pem", ".key", ".pfx", ".p12", ".kdbx", ".ppk", ".rdp"}


def classify(path):
    return (not any(part.casefold() in DENIED or part.casefold().startswith(".env.") for part in path.parts)
            and path.suffix.casefold() not in SECRET_EXTENSIONS)


def reparse_point(path):
    try:
        return bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return True


class Files:
    def __init__(self, store):
        self.store = store

    def root(self, value):
        path = Path(value).expanduser().resolve(strict=True)
        if not path.is_dir() or path == Path(path.anchor) or path == Path.home() or not classify(path):
            raise ValueError("Approve a specific non-sensitive folder.")
        return path

    def check(self, value, exists=True):
        original = Path(value).expanduser()
        if not original.is_absolute() or not classify(original):
            raise ValueError("Use an absolute path in an approved folder.")
        path = original.resolve(strict=exists)
        roots = [Path(item) for item in self.store.kv("permission").get("folders", [])]
        if not classify(path) or not any(path.is_relative_to(root) for root in roots):
            raise ValueError("This path is outside approved folders or is classified as sensitive.")
        return path

    def text(self, value):
        path = self.check(value)
        if not path.is_file() or path.stat().st_size > 10 * 1024**2:
            raise ValueError("Select a text or PDF document under 10 MiB.")
        if path.suffix.casefold() == ".pdf":
            with path.open("rb") as file:
                reader = PdfReader(file)
                return "\n".join(page.extract_text() or "" for page in list(reader.pages)[:12])[:16000]
        if path.suffix.casefold() not in {".txt", ".md", ".csv", ".log"}:
            raise ValueError("Supported documents are PDF, TXT, Markdown and CSV.")
        with path.open(encoding="utf-8", errors="replace") as file:
            return file.read(16000)

    def search(self, root, query, mode, cancel, deadline):
        root = self.check(root)
        if mode not in {"name", "extension", "recent", "content", "large", "duplicates"}:
            raise ValueError("Choose a supported search mode.")
        if mode == "recent" and (not query.isdecimal() or not 1 <= int(query) <= 36500):
            raise ValueError("Enter a number of days between 1 and 36500.")
        matches, candidates = [], defaultdict(list)
        inspected = matched_bytes = 0
        limited = False
        for directory, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if classify(Path(directory, name))
                       and not Path(directory, name).is_symlink()
                       and not reparse_point(Path(directory, name))]
            for name in names:
                if cancel.is_set() or time.monotonic() >= deadline or inspected >= 8000:
                    limited = True
                    break
                path = Path(directory, name)
                inspected += 1
                try:
                    if path.is_symlink() or not path.is_file():
                        continue
                    path = self.check(str(path))
                    stat = path.stat()
                    if mode == "duplicates":
                        if stat.st_size <= 25 * 1024**2:
                            candidates[stat.st_size].append(path)
                        continue
                    if mode == "name" and query.casefold() not in name.casefold():
                        continue
                    if mode == "extension" and path.suffix.casefold() != "." + query.lstrip(".").casefold():
                        continue
                    if mode == "recent" and stat.st_mtime < time.time() - 86400 * max(1, int(query)):
                        continue
                    if mode == "content" and (not query or query.casefold() not in self.text(str(path)).casefold()):
                        continue
                    matches.append((stat.st_size, str(path)))
                    matched_bytes += stat.st_size
                except (OSError, ValueError):
                    continue
            if limited:
                break
        if mode == "duplicates":
            groups = defaultdict(list)
            for size, paths in candidates.items():
                if len(paths) < 2:
                    continue
                for path in paths:
                    if cancel.is_set() or time.monotonic() >= deadline:
                        limited = True
                        break
                    try:
                        with self.check(str(path)).open("rb") as stream:
                            digest = hashlib.file_digest(stream, "sha256").hexdigest()
                        groups[(size, digest)].append(str(path))
                    except (OSError, ValueError):
                        continue
                if limited:
                    break
            matches = [(size, "\n   ".join(paths)) for (size, _), paths in groups.items() if len(paths) > 1]
            matched_bytes = sum(size for size, _ in matches)
        matches.sort(reverse=True)
        summary = f"{len(matches)} matches · {matched_bytes / 1048576:.1f} MiB · {inspected} entries inspected"
        if limited:
            summary += " · scan limit reached"
        return summary + "\n" + "\n".join(f"{size / 1048576:,.2f} MiB  {path}" for size, path in matches[:100])

    def mutate(self, source, destination, operation, cancel=None, deadline=float("inf")):
        if operation == "mkdir":
            new = self.check(destination, exists=False)
            new.mkdir()
            return "Folder created."
        old = self.check(source)
        if not old.is_file():
            raise ValueError("File changes support regular files. Use New folder to create a directory.")
        if operation == "recycle":
            from send2trash import send2trash
            send2trash(str(old))
            return "The item was moved to the Recycle Bin or desktop trash."
        new = self.check(destination, exists=False)
        if operation == "copy":
            with old.open("rb") as reader, new.open("xb") as writer:
                try:
                    while block := reader.read(1024 * 1024):
                        if (cancel and cancel.is_set()) or time.monotonic() >= deadline:
                            raise RuntimeError("Copy was stopped before completion.")
                        writer.write(block)
                except Exception:
                    writer.close()
                    new.unlink()
                    raise
        else:
            if os.name == "nt":
                old.rename(new)
            else:
                os.link(old, new)
                try:
                    old.unlink()
                except OSError:
                    new.unlink()
                    raise
        if not new.is_file():
            raise RuntimeError("Destination could not be verified.")
        return f"Verified {operation}: destination exists."
