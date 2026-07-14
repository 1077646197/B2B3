#!/bin/bash
# B2 一键完整测试脚本 — 覆盖所有 Skill 的全部功能
# 用法: cd /home/zz/agent/code && bash test_all_b2.sh

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DATA_DIR="$PROJECT_ROOT/data/tool_inputs"
OUTDIR="$PROJECT_ROOT/outputs/B2_skills/test_all"
TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
SUMMARY_LOG="$OUTDIR/summary_${TIMESTAMP}.log"
mkdir -p "$OUTDIR"

# ============================================================
# 测试用例格式:  skill_name  input_file  expect_type  label
#   expect_type:  success  |  error  |  error_contains:<text>
# ============================================================
TESTS=(
  # ========== calculator ==========
  "calculator  tool_input_calculator.json          success                    正常-基础运算"
  "calculator  tool_input_calculator_error.json    error                      异常-恶意表达式"
  "calculator  calculator_advanced.json            success                    进阶-show_steps+analyze+高级函数"
  "calculator  calculator_advanced2.json           success                    进阶-阶乘/公约数/取整/幂运算"
  "calculator  calculator_error_div0.json          error_contains:division    异常-除零错误"
  "calculator  calculator_error_large.json         error_contains:out of range 异常-结果超限"

  # ========== file_reader ==========
  "file_reader  tool_input_file_reader.json        success                    正常-读取txt文件"
  "file_reader  tool_input_file_reader_error.json  error                      异常-文件不存在"
  "file_reader  file_reader_meta.json              success                    进阶-含元数据+摘要"
  "file_reader  file_reader_error_type.json        error_contains:only        异常-不支持的文件类型"

  # ========== local_file_search ==========
  "local_file_search  tool_input_file_search.json           success            正常-搜索txt/md"
  "local_file_search  tool_input_file_search_error.json     error              异常-目录不存在"
  "local_file_search  local_file_search_tfidf.json          success            进阶-TF-IDF评分模式"
  "local_file_search  local_file_search_regex.json          success            进阶-正则搜索"
  "local_file_search  local_file_search_csv.json            success            进阶-搜索CSV文件"

  # ========== table_analyzer ==========
  "table_analyzer  tool_input_table_analyzer.json          success              正常-分析CSV含统计"
  "table_analyzer  tool_input_table_analyzer_error.json    error                异常-CSV不存在"
  "table_analyzer  table_analyzer_no_describe.json         success              进阶-不生成统计摘要"

  # ========== format_converter ==========
  "format_converter  tool_input_format_converter.json        success              正常-转markdown"
  "format_converter  tool_input_format_converter_error.json  error                异常-不支持的格式"
  "format_converter  format_converter_auto.json              success              进阶-自动检测JSON输入"
  "format_converter  format_converter_no_auto.json           success              进阶-关闭自动检测(key→json)"

  # ========== code_executor ==========
  "code_executor  tool_input_code_executor.json              success              正常-执行代码"
  "code_executor  tool_input_code_executor_error.json        error                异常-危险操作(os.system)"
  "code_executor  tool_input_code_executor_error_attr.json   error                异常-禁止属性访问"
  "code_executor  code_executor_safe_modules.json            success              进阶-安全模块(math/random)"
  "code_executor  code_executor_syntax_error.json            error_contains:syntax 异常-语法错误"
  "code_executor  code_executor_infinite_loop.json           success              进阶-超时保护(环境相关)"
  "code_executor  code_executor_truncated.json               success              进阶-输出截断"
  "code_executor  code_executor_memory.json                  success              进阶-内存限制(环境相关)"

  # ========== read_and_convert (复合Skill) ==========
  "read_and_convert  tool_input_read_and_convert.json        success              正常-读取并转markdown"
  "read_and_convert  tool_input_read_and_convert_error.json  error                异常-源文件不存在"
  "read_and_convert  read_and_convert_json.json              success              进阶-读取并转json"
  "read_and_convert  read_and_convert_no_meta.json           success              进阶-关闭元数据+自动检测"

  # ========== B2 系统级测试 ==========
  "calculator  input_not_dict.json                     error_contains:JSON object 系统-非dict输入"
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
echo "  B2 Skill 完整功能一键测试 (共 $total 个用例)"
echo "============================================"
echo ""

declare -A RESULTS
declare -A DETAILS

for i in "${!TESTS[@]}"; do
  read -r skill input_file expect_type label <<< "${TESTS[$i]}"
  input_path="$DATA_DIR/$input_file"
  skill_outdir="$OUTDIR/${skill}_$(printf '%02d' $((i+1)))"
  mkdir -p "$skill_outdir"

  printf "  [%2d/%2d] %-20s %-24s ... " $((i+1)) $total "$skill" "$label"

  start=$(date +%s%N)
  output=$(cd "$SCRIPT_DIR" && python b2_run_skill.py \
    --skill "$skill" \
    --input "$input_path" \
    --outdir "$skill_outdir" 2>&1)
  exit_code=$?
  end=$(date +%s%N)
  elapsed_ms=$(( (end - start) / 1000000 ))

  # 解析结果文件
  result_file=$(echo "$output" | tail -1)
  if [ $exit_code -eq 0 ] && [ -f "$result_file" ]; then
    status=$(python3 -c "import json; print(json.load(open('$result_file'))['status'])" 2>/dev/null)
    error_msg=$(python3 -c "
import json
r = json.load(open('$result_file'))
e = r.get('error', {})
if isinstance(e, dict):
    msg = e.get('message', '') or e.get('error_message', '')
else:
    msg = str(e)
print(msg)
" 2>/dev/null)
  else
    status="crash"
    error_msg="$output"
  fi

  # 判断结果
  case "$expect_type" in
    success)
      if [ "$status" = "success" ]; then
        echo -e "${GREEN}PASS${NC} (${elapsed_ms}ms)"
        RESULTS["$i"]="PASS"
        ((pass++))
      else
        echo -e "${RED}FAIL${NC} (${elapsed_ms}ms, 期望success, 得到$status)"
        DETAILS["$i"]="期望success, 得到$status, error=$error_msg"
        RESULTS["$i"]="FAIL"
        ((fail++))
      fi
      ;;
    error)
      if [ "$status" = "error" ]; then
        echo -e "${GREEN}PASS${NC} (${elapsed_ms}ms, 预期异常)"
        RESULTS["$i"]="PASS"
        ((pass++))
      else
        echo -e "${RED}FAIL${NC} (${elapsed_ms}ms, 期望error, 得到$status)"
        DETAILS["$i"]="期望error, 得到$status"
        RESULTS["$i"]="FAIL"
        ((fail++))
      fi
      ;;
    error_contains:*)
      expected_text="${expect_type#error_contains:}"
      if [ "$status" = "error" ] && echo "$error_msg" | grep -iq "$expected_text"; then
        echo -e "${GREEN}PASS${NC} (${elapsed_ms}ms, 含预期关键词: $expected_text)"
        RESULTS["$i"]="PASS"
        ((pass++))
      else
        echo -e "${RED}FAIL${NC} (${elapsed_ms}ms, 期望error含'$expected_text', 得到status=$status msg=$error_msg)"
        DETAILS["$i"]="期望error含'$expected_text', 得到status=$status msg=$error_msg"
        RESULTS["$i"]="FAIL"
        ((fail++))
      fi
      ;;
  esac
done

# ============================================================
# 汇总表格
# ============================================================
echo ""
echo "============================================"
echo -e "  结果汇总"
echo "============================================"
echo ""
printf "  %-4s %-22s %-30s %s\n" "序号" "Skill" "用例" "结果"
printf "  %-4s %-22s %-30s %s\n" "----" "----------------------" "------------------------------" "------"

for i in "${!TESTS[@]}"; do
  read -r skill input_file expect_type label <<< "${TESTS[$i]}"
  result="${RESULTS[$i]}"
  if [ "$result" = "PASS" ]; then
    result_display="${GREEN}PASS${NC}"
  else
    result_display="${RED}FAIL${NC}"
  fi
  printf "  %-4s %-22s %-30s %b\n" "$((i+1))" "$skill" "$label" "$result_display"
  if [ "${DETAILS[$i]+isset}" ]; then
    echo "         ${RED}↳ ${DETAILS[$i]}${NC}"
  fi
done

echo ""
echo "  ----------------------------------------"
echo -e "  总计: $total  |  ${GREEN}通过: $pass${NC}  |  ${RED}失败: $fail${NC}"
echo ""

# 按 Skill 分组统计
echo "============================================"
echo -e "  按 Skill 统计"
echo "============================================"
echo ""
declare -A SKILL_TOTAL SKILL_PASS
for i in "${!TESTS[@]}"; do
  read -r skill input_file expect_type label <<< "${TESTS[$i]}"
  : "${SKILL_TOTAL["$skill"]:=0}" "${SKILL_PASS["$skill"]:=0}"
  SKILL_TOTAL["$skill"]=$((SKILL_TOTAL["$skill"] + 1))
  if [ "${RESULTS[$i]}" = "PASS" ]; then
    SKILL_PASS["$skill"]=$((SKILL_PASS["$skill"] + 1))
  fi
done
for skill in "${!SKILL_TOTAL[@]}"; do
  t=${SKILL_TOTAL["$skill"]}
  p=${SKILL_PASS["$skill"]:-0}
  f=$((t - p))
  if [ $f -eq 0 ]; then
    echo -e "  ${GREEN}${skill}: $p/$t${NC}"
  else
    echo -e "  ${YELLOW}${skill}: $p/$t (失败 $f)${NC}"
  fi
done
echo ""

# 保存日志
{
  echo "B2 完整功能测试结果 ($(date))"
  echo "总计: $total  通过: $pass  失败: $fail"
  echo ""
  for i in "${!TESTS[@]}"; do
    read -r skill input_file expect_type label <<< "${TESTS[$i]}"
    echo "  [$((i+1))] $skill — $label : ${RESULTS[$i]}"
    if [ "${DETAILS[$i]+isset}" ]; then
      echo "       ↳ ${DETAILS[$i]}"
    fi
  done
  echo ""
  echo "按 Skill 统计:"
  for skill in "${!SKILL_TOTAL[@]}"; do
    echo "  $skill: ${SKILL_PASS[$skill]:-0}/${SKILL_TOTAL[$skill]}"
  done
} > "$SUMMARY_LOG"

echo "详细日志已保存至: $SUMMARY_LOG"
echo ""

[ $fail -eq 0 ] && exit 0 || exit 1