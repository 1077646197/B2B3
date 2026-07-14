from __future__ import annotations

import json
from pathlib import Path

from skills.file_reader import file_reader
from skills.format_converter import format_converter


def read_and_convert(
    path: str,
    target_format: str,
    max_chars: int = 5000,
    output_filename: str | None = None,
    include_metadata: bool = True,
    auto_detect_format: bool = True,
    *,
    data_root: str | None = None,
    output_dir: str | None = None,
) -> dict:
    """
    复合 Skill：读取文件后自动转换格式

    串联调用 file_reader 和 format_converter，实现文件读取 → 格式转换的完整流程。

    Args:
        path: 文件路径（相对于data_root）
        target_format: 目标格式（markdown, json, csv, yaml）
        max_chars: 最大读取字符数
        output_filename: 输出文件名（可选）
        include_metadata: 是否包含文件元数据
        auto_detect_format: 是否自动检测输入格式
        data_root: 数据根目录
        output_dir: 输出目录

    Returns:
        包含源文件信息、转换结果和输出文件路径的字典
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError("path must be a non-empty string")
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars <= 0:
        raise ValueError("max_chars must be a positive integer")
    if not isinstance(target_format, str) or not target_format.strip():
        raise ValueError("target_format must be a non-empty string")

    # 第一步：读取文件
    try:
        read_result = file_reader(
            path=path,
            max_chars=max_chars,
            include_metadata=include_metadata,
            include_summary=False,
            data_root=data_root,
        )
    except Exception as exc:
        raise ValueError(f"file reading failed: {exc}") from exc

    # 第二步：转换格式
    try:
        convert_result = format_converter(
            text=read_result["content"],
            target_format=target_format,
            output_filename=output_filename,
            output_dir=output_dir,
            auto_detect=auto_detect_format,
        )
    except Exception as exc:
        raise ValueError(f"format conversion failed: {exc}") from exc

    # 合并结果
    result = {
        "source_path": read_result["source"],
        "source_encoding": read_result["encoding"],
        "target_format": convert_result["target_format"],
        "converted_text": convert_result["formatted_text"],
        "output_file": convert_result["generated_file_path"],
        "original_chars": read_result["num_chars"],
        "converted_chars": len(convert_result["formatted_text"]),
        "truncated": read_result["truncated"],
    }

    if include_metadata and "metadata" in read_result:
        result["metadata"] = read_result["metadata"]

    if auto_detect_format and "detected_input_format" in convert_result:
        result["detected_input_format"] = convert_result["detected_input_format"]

    return result


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python read_and_convert.py <path> <target_format> [max_chars]")
        print("Example: python read_and_convert.py docs/test.txt markdown 2000")
        sys.exit(1)

    path = sys.argv[1]
    target_format = sys.argv[2]
    max_chars = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 5000

    try:
        output = read_and_convert(path, target_format, max_chars)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2, ensure_ascii=False))
        sys.exit(1)
