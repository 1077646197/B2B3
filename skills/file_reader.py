from __future__ import annotations

from skills import resolve_data_path


def file_reader(
    path: str,
    max_chars: int = 2000,
    include_metadata: bool = False,
    include_summary: bool = False,
    *,
    data_root: str | None = None,
) -> dict:
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars <= 0:
        raise ValueError("max_chars must be a positive integer")
    source, root = resolve_data_path(path, data_root)
    if source.suffix.lower() not in {".txt", ".md"}:
        raise ValueError("file_reader only supports .txt and .md files")
    if not source.is_file():
        raise FileNotFoundError(f"file not found: {path}")
    original = source.read_text(encoding="utf-8")
    content = original[:max_chars]
    result = {
        "content": content,
        "num_chars": len(content),
        "source": source.relative_to(root).as_posix(),
        "truncated": len(original) > len(content),
        "encoding": "utf-8",
    }
    if include_metadata:
        stat = source.stat()
        result["metadata"] = {
            "filename": source.name,
            "size_bytes": stat.st_size,
            "modified_time": stat.st_mtime,
        }
    if include_summary:
        lines = content.splitlines()
        line_count = len(lines)
        word_count = len(content.split())
        result["summary"] = {
            "line_count": line_count,
            "word_count": word_count,
            "char_count": len(content),
        }
    return result
