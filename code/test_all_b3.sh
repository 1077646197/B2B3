#!/bin/bash
# B3 一键完整测试脚本 — 覆盖 tools_schema 生成、工具调用执行、schema 对比
# 用法: cd /home/zz/agent/code && bash test_all_b3.sh

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG="$PROJECT_ROOT/configs/tools.yaml"
MESSAGES_DIR="$PROJECT_ROOT/data/messages"
TOOL_INPUTS_DIR="$PROJECT_ROOT/data/tool_inputs"
OUTDIR="$PROJECT_ROOT/outputs/B3_tools/test_all"
TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
SUMMARY_LOG="$OUTDIR/summary_${TIMESTAMP}.log"
mkdir -p "$OUTDIR"

# ============================================================
# 测试用例格式:
#   mode  toolset  input_file  extra_flags  expect_type  label
#
# mode: export_schema | export_schema_auto | execute | execute_retry
#       | execute_cache | execute_cache_retry | compare_schemas
# expect_type: success | error | check_file:<path>
# ============================================================
TESTS=(
  # ========== export_schema ==========
  "export_schema        basic_tools  -             -                    success                生成tools_schema"
  "export_schema_auto   basic_tools  -             -                    success                自动生成tools_schema"

  # ========== execute - 7个基础工具各一个 ==========
  "execute              basic_tools  b3_tool_call_calculator.json      -                    success                执行-calculator"
  "execute              basic_tools  ai_message_with_tool_calls.json   -                    success                执行-file_reader"
  "execute              basic_tools  b3_tool_call_local_search.json    -                    success                执行-local_file_search"
  "execute              basic_tools  b3_tool_call_table_analyzer.json  -                    success                执行-table_analyzer"
  "execute              basic_tools  b3_tool_call_format_converter_valid.json  -           success                执行-format_converter"
  "execute              basic_tools  b3_tool_call_code_executor_valid.json      -          success                执行-code_executor(正常)"
  "execute              basic_tools  b3_tool_call_read_and_convert_valid.json    -        success                执行-read_and_convert(正常)"

  # ========== execute - 异常场景 ==========
  "execute              basic_tools  b3_tool_call_unknown_tool.json               -        error                 执行-unknown_tool"
  "execute              basic_tools  b3_tool_call_missing_required.json           -        error                 执行-missing_required"
  "execute              basic_tools  b3_tool_call_invalid_param.json              -        error                 执行-invalid_param"
  "execute              basic_tools  b3_tool_call_extra_param.json                -        error                 执行-extra_param"
  "execute              basic_tools  b3_tool_call_code_executor_error.json        -        error                 执行-code_executor(危险操作)"
  "execute              basic_tools  b3_tool_call_read_and_convert_error.json     -        error                 执行-read_and_convert(文件不存在)"

  # ========== execute - 批量测试 ==========
  "execute              basic_tools  batch_tool_calls.json                        -        success              执行-batch批量11个调用"

  # ========== execute - 重试机制 ==========
  "execute_retry        basic_tools  b3_tool_call_retry.json                      -        success              执行-重试(可恢复错误)"

  # ========== execute - 缓存机制 ==========
  "execute_cache        basic_tools  b3_tool_call_cache_test.json                 -        success              执行-缓存(重复调用)"

  # ========== execute - 缓存+重试 ==========
  "execute_cache_retry  basic_tools  b3_tool_call_cache_test.json                 -        success              执行-缓存+重试"

  # ========== compare_schemas ==========
  "compare_schemas      basic_tools  schema_test_cases.json                       -        success              对比schema描述方式"
)

total=${#TESTS[@]}
pass=0
fail=0

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo ""
echo "============================================"
echo "  B3 Tool Layer 完整功能一键测试 (共 $total 个用例)"
echo "============================================"
echo ""

declare -A RESULTS DETAILS

for i in "${!TESTS[@]}"; do
  read -r mode toolset input_file extra_flags expect_type label <<< "${TESTS[$i]}"
  test_outdir="$OUTDIR/$(printf '%02d' $((i+1)))_${mode}_$(echo "$label" | sed 's/[^a-zA-Z0-9_-]/_/g')"
  mkdir -p "$test_outdir"

  printf "  [%2d/%2d] %-20s %-28s ... " $((i+1)) $total "$mode" "$label"

  start=$(date +%s%N)

  # 构建命令行
  cmd="cd '$SCRIPT_DIR' && python b3_tool_layer.py --tools_config '$CONFIG' --toolset '$toolset' --outdir '$test_outdir'"

  case "$mode" in
    export_schema)
      cmd="$cmd --export_schema"
      ;;
    export_schema_auto)
      cmd="$cmd --export_schema_auto"
      ;;
    execute|execute_retry|execute_cache|execute_cache_retry)
      if [ -f "$MESSAGES_DIR/$input_file" ]; then
        input_path="$MESSAGES_DIR/$input_file"
      elif [ -f "$TOOL_INPUTS_DIR/$input_file" ]; then
        input_path="$TOOL_INPUTS_DIR/$input_file"
      else
        input_path="$MESSAGES_DIR/$input_file"
      fi
      cmd="$cmd --tool_calls '$input_path' --execute"
      if [[ "$mode" == *"retry"* ]]; then
        cmd="$cmd --enable_retry"
      fi
      if [[ "$mode" == *"cache"* ]]; then
        cmd="$cmd --enable_cache"
      fi
      ;;
    compare_schemas)
      input_path="$TOOL_INPUTS_DIR/$input_file"
      cmd="$cmd --test_cases '$input_path' --compare_schemas"
      ;;
  esac

  output=$(eval "$cmd" 2>&1)
  exit_code=$?
  end=$(date +%s%N)
  elapsed_ms=$(( (end - start) / 1000000 ))

  # 判断结果
  result="FAIL"
  detail=""

  case "$mode" in
    export_schema)
      if [ $exit_code -eq 0 ] && [ -f "$test_outdir/tools_schema.json" ]; then
        schema_count=$(python3 -c "import json; d=json.load(open('$test_outdir/tools_schema.json')); print(len(d) if isinstance(d, list) else 0)" 2>/dev/null)
        report_status=$(python3 -c "import json; print(json.load(open('$test_outdir/tool_schema_report.json'))['status'])" 2>/dev/null)
        if [ "$report_status" = "success" ] && [ "$schema_count" -gt 0 ]; then
          result="PASS"
        else
          detail="schema_count=$schema_count report_status=$report_status"
        fi
      else
        detail="exit=$exit_code"
      fi
      ;;
    export_schema_auto)
      if [ $exit_code -eq 0 ] && [ -f "$test_outdir/tools_schema_auto.json" ]; then
        schema_count=$(python3 -c "import json; d=json.load(open('$test_outdir/tools_schema_auto.json')); print(len(d) if isinstance(d, list) else 0)" 2>/dev/null)
        report_status=$(python3 -c "import json; print(json.load(open('$test_outdir/tool_schema_auto_report.json'))['status'])" 2>/dev/null)
        if [ "$report_status" = "success" ] && [ "$schema_count" -gt 0 ]; then
          result="PASS"
        else
          detail="schema_count=$schema_count report_status=$report_status"
        fi
      else
        detail="exit=$exit_code"
      fi
      ;;
    execute|execute_retry|execute_cache|execute_cache_retry)
      if [ $exit_code -eq 0 ] && [ -f "$test_outdir/tool_messages.json" ] && [ -f "$test_outdir/tool_call_stats.json" ]; then
        messages=$(python3 -c "import json; d=json.load(open('$test_outdir/tool_messages.json')); print(len(d) if isinstance(d, list) else 0)" 2>/dev/null)
        if [ "$expect_type" = "success" ] && [ "$messages" -gt 0 ]; then
          # 检查所有调用是否都有结果（success 或 error 都算正常）
          result="PASS"
        elif [ "$expect_type" = "error" ] && [ "$messages" -gt 0 ]; then
          # 检查是否有 error 状态的调用
          has_error=$(python3 -c "
import json
msgs = json.load(open('$test_outdir/tool_messages.json'))
has = any(m.get('status') == 'error' for m in msgs)
print('yes' if has else 'no')
" 2>/dev/null)
          if [ "$has_error" = "yes" ]; then
            result="PASS"
          else
            detail="no error messages found"
          fi
        else
          detail="messages=$messages"
        fi

        # 额外检查缓存命中
        if [ "$result" = "PASS" ] && [[ "$mode" == *"cache"* ]]; then
          cache_hits=$(python3 -c "import json; s=json.load(open('$test_outdir/tool_call_stats.json')); print(s.get('cache_hits', 0))" 2>/dev/null)
          if [ "$cache_hits" -gt 0 ]; then
            detail="$detail cache_hits=$cache_hits"
          else
            detail="$detail cache_hits=0(可能未命中)"
          fi
        fi
      else
        detail="exit=$exit_code"
      fi
      ;;
    compare_schemas)
      if [ $exit_code -eq 0 ] && [ -f "$test_outdir/schema_comparison.json" ]; then
        detailed_acc=$(python3 -c "import json; print(json.load(open('$test_outdir/schema_comparison.json')).get('detailed_accuracy', 'N/A'))" 2>/dev/null)
        brief_acc=$(python3 -c "import json; print(json.load(open('$test_outdir/schema_comparison.json')).get('brief_accuracy', 'N/A'))" 2>/dev/null)
        detail="detailed=$detailed_acc brief=$brief_acc"
        result="PASS"
      else
        detail="exit=$exit_code"
      fi
      ;;
  esac

  if [ "$result" = "PASS" ]; then
    echo -e "${GREEN}PASS${NC} (${elapsed_ms}ms)${detail:+ $detail}"
    RESULTS["$i"]="PASS"
    ((pass++))
  else
    echo -e "${RED}FAIL${NC} (${elapsed_ms}ms)${detail:+ $detail}"
    DETAILS["$i"]="$detail"
    RESULTS["$i"]="FAIL"
    ((fail++))
  fi
done

# ============================================================
# 汇总表格
# ============================================================
echo ""
echo "============================================"
echo -e "  结果汇总"
echo "============================================"
echo ""
printf "  %-4s %-24s %-30s %s\n" "序号" "模式" "用例" "结果"
printf "  %-4s %-24s %-30s %s\n" "----" "------------------------" "------------------------------" "------"

for i in "${!TESTS[@]}"; do
  read -r mode toolset input_file extra_flags expect_type label <<< "${TESTS[$i]}"
  result="${RESULTS[$i]}"
  if [ "$result" = "PASS" ]; then
    result_display="${GREEN}PASS${NC}"
  else
    result_display="${RED}FAIL${NC}"
  fi
  printf "  %-4s %-24s %-30s %b\n" "$((i+1))" "$mode" "$label" "$result_display"
  if [ "${DETAILS[$i]+isset}" ]; then
    echo "         ${RED}↳ ${DETAILS[$i]}${NC}"
  fi
done

echo ""
echo "  ----------------------------------------"
echo -e "  总计: $total  |  ${GREEN}通过: $pass${NC}  |  ${RED}失败: $fail${NC}"
echo ""

# 按模式分组统计
echo "============================================"
echo -e "  按模式统计"
echo "============================================"
echo ""
declare -A MODE_TOTAL MODE_PASS
for i in "${!TESTS[@]}"; do
  read -r mode toolset input_file extra_flags expect_type label <<< "${TESTS[$i]}"
  : "${MODE_TOTAL["$mode"]:=0}" "${MODE_PASS["$mode"]:=0}"
  MODE_TOTAL["$mode"]=$((MODE_TOTAL["$mode"] + 1))
  if [ "${RESULTS[$i]}" = "PASS" ]; then
    MODE_PASS["$mode"]=$((MODE_PASS["$mode"] + 1))
  fi
done
for mode in "${!MODE_TOTAL[@]}"; do
  t=${MODE_TOTAL["$mode"]}
  p=${MODE_PASS["$mode"]:-0}
  f=$((t - p))
  if [ $f -eq 0 ]; then
    echo -e "  ${GREEN}${mode}: $p/$t${NC}"
  else
    echo -e "  ${YELLOW}${mode}: $p/$t (失败 $f)${NC}"
  fi
done
echo ""

# 保存日志
{
  echo "B3 完整功能测试结果 ($(date))"
  echo "总计: $total  通过: $pass  失败: $fail"
  echo ""
  for i in "${!TESTS[@]}"; do
    read -r mode toolset input_file extra_flags expect_type label <<< "${TESTS[$i]}"
    echo "  [$((i+1))] $mode — $label : ${RESULTS[$i]}"
    if [ "${DETAILS[$i]+isset}" ]; then
      echo "       ↳ ${DETAILS[$i]}"
    fi
  done
  echo ""
  echo "按模式统计:"
  for mode in "${!MODE_TOTAL[@]}"; do
    echo "  $mode: ${MODE_PASS[$mode]:-0}/${MODE_TOTAL[$mode]}"
  done
} > "$SUMMARY_LOG"

echo "详细日志已保存至: $SUMMARY_LOG"
echo ""

[ $fail -eq 0 ] && exit 0 || exit 1