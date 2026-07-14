from __future__ import annotations

import ast
import io
import math
import random
import resource
import signal
import sys
import traceback
from contextlib import redirect_stderr, redirect_stdout


_SAFE_MODULES = {
    "math": math,
    "random": random,
}

_FORBIDDEN_AST_NODES = (
    ast.Import,
    ast.ImportFrom,
    ast.Global,
    ast.Nonlocal,
)

_FORBIDDEN_NAMES = {
    "open", "exec", "eval", "compile", "__import__",
    "getattr", "setattr", "delattr", "vars", "dir",
    "globals", "locals", "breakpoint", "exit", "quit",
    "input", "file", "reload", "help", "copyright", "license", "credits",
}

_FORBIDDEN_ATTRS = {
    "__subclasses__", "__bases__", "__mro__", "__class__",
    "__globals__", "__code__", "__closure__", "__func__",
    "__self__", "__module__", "__dict__", "__builtins__",
    "__import__", "__loader__", "__spec__",
}

_MAX_OUTPUT_SIZE = 100_000
_MAX_MEMORY_MB = 256


class _SandboxTimeoutError(Exception):
    pass


def _timeout_handler(signum, frame):
    raise _SandboxTimeoutError("code execution timed out")


def _set_memory_limit(max_mb: int):
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = max_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    except (ValueError, resource.error):
        pass


def _check_ast_safety(code: str) -> list[str]:
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise ValueError(f"invalid python syntax: {exc.msg}") from exc

    violations = []

    for node in ast.walk(tree):
        if isinstance(node, _FORBIDDEN_AST_NODES):
            violations.append(f"forbidden statement: {type(node).__name__}")

        if isinstance(node, ast.Attribute) and node.attr in _FORBIDDEN_ATTRS:
            violations.append(f"forbidden attribute access: .{node.attr}")

        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in _FORBIDDEN_NAMES:
                violations.append(f"forbidden function call: {func.id}")
            elif isinstance(func, ast.Attribute) and func.attr in _FORBIDDEN_NAMES:
                violations.append(f"forbidden function call: .{func.attr}")

        if isinstance(node, ast.Name) and node.id == "type" and isinstance(getattr(node, "ctx", None), ast.Load):
            pass

    return violations


def _safe_builtins() -> dict:
    return {
        "print": print,
        "len": len,
        "range": range,
        "int": int,
        "float": float,
        "str": str,
        "list": list,
        "dict": dict,
        "tuple": tuple,
        "set": set,
        "frozenset": frozenset,
        "bool": bool,
        "bytes": bytes,
        "complex": complex,
        "sum": sum,
        "min": min,
        "max": max,
        "abs": abs,
        "round": round,
        "pow": pow,
        "divmod": divmod,
        "hash": hash,
        "id": id,
        "sorted": sorted,
        "reversed": reversed,
        "enumerate": enumerate,
        "zip": zip,
        "map": map,
        "filter": filter,
        "isinstance": isinstance,
        "issubclass": issubclass,
        "callable": callable,
        "repr": repr,
        "chr": chr,
        "ord": ord,
        "hex": hex,
        "oct": oct,
        "bin": bin,
        "format": format,
        "hasattr": hasattr,
        "all": all,
        "any": any,
        "iter": iter,
        "next": next,
        "slice": slice,
        "object": object,
        "super": super,
        "Exception": Exception,
        "ValueError": ValueError,
        "TypeError": TypeError,
        "KeyError": KeyError,
        "IndexError": IndexError,
        "RuntimeError": RuntimeError,
        "StopIteration": StopIteration,
        "True": True,
        "False": False,
        "None": None,
        "__name__": "__sandbox__",
    }


def _truncate_output(text: str, limit: int = _MAX_OUTPUT_SIZE) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[:limit] + f"\n... [truncated, exceeded {limit} chars]", True


def _execute_in_sandbox(code: str, timeout_seconds: int, max_memory_mb: int) -> dict:
    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()

    local_vars = {
        "__builtins__": _safe_builtins(),
    }
    local_vars.update({name: mod for name, mod in _SAFE_MODULES.items()})

    old_alarm = None
    old_mem_limits = None
    try:
        old_mem_limits = resource.getrlimit(resource.RLIMIT_AS)
    except (ValueError, resource.error):
        pass

    try:
        if timeout_seconds > 0:
            old_alarm = signal.signal(signal.SIGALRM, _timeout_handler)
            signal.alarm(timeout_seconds)

        if max_memory_mb > 0:
            _set_memory_limit(max_memory_mb)

        with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
            exec(code, local_vars)

        status = "success"
        error_msg = None
        tb = None
    except _SandboxTimeoutError as e:
        status = "timeout"
        error_msg = str(e)
        tb = None
    except MemoryError:
        status = "memory_limit"
        error_msg = f"memory limit exceeded ({max_memory_mb}MB)"
        tb = traceback.format_exc()
    except Exception as e:
        status = "error"
        error_msg = f"{type(e).__name__}: {e}"
        tb = traceback.format_exc()
    finally:
        if timeout_seconds > 0:
            signal.alarm(0)
            if old_alarm is not None:
                signal.signal(signal.SIGALRM, old_alarm)
        if old_mem_limits is not None:
            try:
                resource.setrlimit(resource.RLIMIT_AS, old_mem_limits)
            except (ValueError, resource.error):
                pass

    stdout_raw = stdout_capture.getvalue()
    stderr_raw = stderr_capture.getvalue()
    stdout, stdout_truncated = _truncate_output(stdout_raw)
    stderr, stderr_truncated = _truncate_output(stderr_raw)

    result = {
        "status": status,
        "stdout": stdout,
        "stderr": stderr,
    }
    if error_msg:
        result["error"] = error_msg
    if tb:
        result["traceback"] = tb
    if stdout_truncated:
        result["stdout_truncated"] = True
    if stderr_truncated:
        result["stderr_truncated"] = True

    return result


def code_executor(
    code: str,
    timeout_seconds: int = 5,
    max_memory_mb: int = _MAX_MEMORY_MB,
    *,
    output_dir: str | None = None,
) -> dict:
    """
    在沙箱环境中安全执行 Python 代码

    安全机制：
    - AST 级代码分析，禁止 import/危险属性访问/危险函数调用
    - 受限 builtins，移除 open/exec/eval/__import__ 等
    - 信号超时保护
    - 内存使用限制（RLIMIT_AS）
    - 输出大小截断
    - 白名单安全模块（math, random）

    Args:
        code: 要执行的 Python 代码
        timeout_seconds: 超时秒数（最大30秒）
        max_memory_mb: 最大内存使用（MB）
        output_dir: 输出目录（保留参数）

    Returns:
        包含执行状态、stdout/stderr、错误信息的字典
    """
    if not isinstance(code, str) or not code.strip():
        raise ValueError("code must be a non-empty string")
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a positive integer")
    if timeout_seconds > 30:
        raise ValueError("timeout_seconds must not exceed 30 seconds")
    if len(code) > 10000:
        raise ValueError("code is too long (max 10000 characters)")
    if not isinstance(max_memory_mb, int) or max_memory_mb <= 0:
        raise ValueError("max_memory_mb must be a positive integer")
    if max_memory_mb > 1024:
        raise ValueError("max_memory_mb must not exceed 1024MB")

    violations = _check_ast_safety(code)
    if violations:
        raise ValueError(f"code safety check failed: {'; '.join(violations[:3])}")

    result = _execute_in_sandbox(code, timeout_seconds, max_memory_mb)
    result["code_length"] = len(code)
    result["timeout_limit"] = timeout_seconds
    result["memory_limit_mb"] = max_memory_mb
    result["available_modules"] = sorted(_SAFE_MODULES.keys())
    return result


if __name__ == "__main__":
    import json

    if len(sys.argv) < 2:
        print("Usage: python code_executor.py '<code>' [timeout_seconds]")
        print("Example: python code_executor.py 'print(math.sqrt(16))' 5")
        sys.exit(1)

    code = sys.argv[1]
    timeout = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5

    try:
        output = code_executor(code, timeout_seconds=timeout)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2, ensure_ascii=False))
        sys.exit(1)
