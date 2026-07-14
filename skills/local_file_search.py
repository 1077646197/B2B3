from __future__ import annotations

import math
import re
from collections import Counter

from skills import resolve_data_path


def _tokenize(text: str) -> list[str]:
    """分词：支持中英文，过滤停用词和短token"""
    tokens = re.findall(r"[\w\u4e00-\u9fff]+", text.lower())
    return [t for t in tokens if len(t) > 1]


def _snippet(text: str, terms: list[str], radius: int = 80, max_snippets: int = 3) -> list[str]:
    """生成多个匹配片段"""
    lowered = text.casefold()
    positions = []
    for term in terms:
        start = 0
        while True:
            idx = lowered.find(term.casefold(), start)
            if idx < 0:
                break
            positions.append(idx)
            start = idx + 1

    if not positions:
        snippet_text = text[:radius * 2].replace("\n", " ").strip()
        suffix = "..." if len(text) > radius * 2 else ""
        return [snippet_text + suffix]

    positions.sort()
    merged_ranges = []
    current_start = positions[0]
    current_end = positions[0]

    for pos in positions[1:]:
        if pos - current_end <= radius * 2:
            current_end = pos
        else:
            merged_ranges.append((current_start, current_end))
            current_start = pos
            current_end = pos
    merged_ranges.append((current_start, current_end))

    snippets = []
    for range_start, range_end in merged_ranges[:max_snippets]:
        s = max(0, range_start - radius)
        e = min(len(text), range_end + len(terms[0]) + radius)
        prefix = "..." if s else ""
        suffix = "..." if e < len(text) else ""
        snippet_text = prefix + text[s:e].replace("\n", " ").strip() + suffix
        snippets.append(snippet_text)

    return snippets


def _build_idf(documents: list[list[str]]) -> dict[str, float]:
    """构建IDF字典"""
    n_docs = len(documents)
    df: Counter[str] = Counter()
    for tokens in documents:
        df.update(set(tokens))
    return {term: math.log((n_docs + 1) / (freq + 1)) + 1 for term, freq in df.items()}


def _bm25_score(
    query_tokens: list[str],
    doc_tokens: list[str],
    idf: dict[str, float],
    avg_doc_len: float,
    k1: float = 1.5,
    b: float = 0.75,
) -> float:
    """BM25评分算法"""
    doc_counts = Counter(doc_tokens)
    doc_len = len(doc_tokens)
    score = 0.0
    for qt in query_tokens:
        if qt in doc_counts:
            freq = doc_counts[qt]
            idf_val = idf.get(qt, 1.0)
            numerator = freq * (k1 + 1)
            denominator = freq + k1 * (1 - b + b * doc_len / avg_doc_len)
            score += idf_val * numerator / denominator
    return score


def _tfidf_score(query_tokens: list[str], doc_tokens: list[str], idf: dict[str, float]) -> float:
    """TF-IDF评分"""
    doc_counts = Counter(doc_tokens)
    doc_len = len(doc_tokens) or 1
    score = 0.0
    for qt in query_tokens:
        if qt in doc_counts:
            tf = doc_counts[qt] / doc_len
            score += tf * idf.get(qt, 1.0)
    return score


def _regex_search(text: str, pattern: str) -> list[str]:
    """正则表达式搜索，返回匹配片段"""
    try:
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
    except re.error:
        return []
    snippets = []
    for match in matches[:5]:
        start = max(0, match.start() - 40)
        end = min(len(text), match.end() + 40)
        prefix = "..." if start else ""
        suffix = "..." if end < len(text) else ""
        snippets.append(prefix + text[start:end].replace("\n", " ").strip() + suffix)
    return snippets


def local_file_search(
    query: str,
    root_dir: str = "docs",
    file_types: list[str] | None = None,
    top_k: int = 5,
    use_bm25: bool = True,
    regex: str | None = None,
    context_chars: int = 80,
    *,
    data_root: str | None = None,
) -> dict:
    """
    在本地目录中搜索相关文件

    Args:
        query: 搜索查询
        root_dir: 搜索目录（相对于data_root）
        file_types: 文件扩展名列表
        top_k: 最大返回结果数
        use_bm25: 是否使用BM25评分（默认True），否则使用TF-IDF
        regex: 可选的正则表达式模式
        context_chars: 片段上下文字符数
        data_root: 数据根目录

    Returns:
        包含搜索结果、命中片段和匹配分数的字典
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        raise ValueError("top_k must be a positive integer")
    if not isinstance(context_chars, int) or isinstance(context_chars, bool) or context_chars <= 0:
        raise ValueError("context_chars must be a positive integer")

    search_root, data_root_path = resolve_data_path(root_dir, data_root)
    if not search_root.is_dir():
        raise FileNotFoundError(f"search directory not found: {root_dir}")

    extensions = file_types or ["txt", "md"]
    normalized_extensions = {f".{item.lower().lstrip('.')}" for item in extensions}
    if not normalized_extensions.issubset({".txt", ".md", ".csv", ".tsv"}):
        raise ValueError("local_file_search only supports txt, md, csv, tsv")

    terms = [term for term in re.split(r"\s+", query.strip()) if term]
    query_tokens = _tokenize(query)

    files: list[tuple] = []
    for path in sorted(search_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in normalized_extensions:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        files.append((path, text))

    if not files:
        return {"results": [], "total_files": 0}

    doc_tokens_list = [_tokenize(text) for _, text in files]
    idf = _build_idf(doc_tokens_list)

    total_tokens = sum(len(dt) for dt in doc_tokens_list)
    avg_doc_len = total_tokens / len(doc_tokens_list) if doc_tokens_list else 1

    results = []
    for (path, text), doc_tokens in zip(files, doc_tokens_list):
        lowered = text.casefold()
        term_hits = sum(lowered.count(term.casefold()) for term in terms)

        if term_hits == 0 and not any(qt in set(doc_tokens) for qt in query_tokens):
            if regex:
                regex_snippets = _regex_search(text, regex)
                if not regex_snippets:
                    continue
            else:
                continue

        if use_bm25:
            score = _bm25_score(query_tokens, doc_tokens, idf, avg_doc_len)
        else:
            score = _tfidf_score(query_tokens, doc_tokens, idf)

        keyword_score = math.log1p(term_hits)
        combined = 0.6 * score + 0.4 * keyword_score

        snippets = _snippet(text, terms, radius=context_chars)

        if regex:
            regex_snippets = _regex_search(text, regex)
            if regex_snippets:
                snippets.extend(regex_snippets)
                combined += len(regex_snippets) * 0.5

        if combined > 0:
            results.append(
                {
                    "path": path.relative_to(data_root_path).as_posix(),
                    "score": round(combined, 4),
                    "snippets": snippets,
                    "snippet": snippets[0] if snippets else "",
                    "term_hits": term_hits,
                    "file_size": path.stat().st_size,
                }
            )

    results.sort(key=lambda item: (-item["score"], item["path"]))

    return {
        "results": results[:top_k],
        "total_files": len(files),
        "matched_files": len(results),
        "query": query,
        "scoring_method": "bm25" if use_bm25 else "tfidf",
    }


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 2:
        print("Usage: python local_file_search.py '<query>' [root_dir] [top_k] [--bm25|--tfidf] [--regex '<pattern>']")
        print("Example: python local_file_search.py 'agent introduction' docs 5 --bm25")
        sys.exit(1)

    query = sys.argv[1]
    root_dir = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else "docs"
    top_k = 5
    use_bm25 = True
    regex_pattern = None

    for i, arg in enumerate(sys.argv[2:], start=2):
        if arg.isdigit():
            top_k = int(arg)
        elif arg == "--tfidf":
            use_bm25 = False
        elif arg == "--regex" and i + 1 < len(sys.argv):
            regex_pattern = sys.argv[i + 1]

    try:
        output = local_file_search(query, root_dir, top_k=top_k, use_bm25=use_bm25, regex=regex_pattern)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2, ensure_ascii=False))
        sys.exit(1)
