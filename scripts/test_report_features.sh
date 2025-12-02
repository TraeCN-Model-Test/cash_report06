#!/bin/bash

# 多维度收支分析与自定义报表功能测试脚本
# 测试所有核心功能模块

echo "==========================================="
echo "多维度收支分析与自定义报表功能测试"
echo "==========================================="
echo ""

# 测试1: 时间维度支持测试
echo "测试1: 时间维度支持测试"
echo "-------------------------------------------"
echo "1.1 按天生成报表"
uv run cashlog report custom -d daily -p 2025-10-01 -o text
echo ""

echo "1.2 按周生成报表"
uv run cashlog report custom -d weekly -p 2025-W40 -o text
echo ""

echo "1.3 按季度生成报表"
uv run cashlog report custom -d quarterly -p 2025-Q4 -o text
echo ""

echo "1.4 按年生成报表"
uv run cashlog report custom -d yearly -p 2025 -o text
echo ""

echo "1.5 自定义时间区间"
uv run cashlog report custom -s 2025-10-01 -e 2025-10-31 -o text
echo ""

read -p "测试1完成，按回车键继续..."
echo ""

# 测试2: 分类筛选功能测试
echo "测试2: 分类筛选功能测试"
echo "-------------------------------------------"
echo "2.1 单分类筛选（餐饮）"
uv run cashlog report custom -d monthly -p 2025-10 -c "餐饮" -o text
echo ""

echo "2.2 多分类筛选（餐饮,交通）"
uv run cashlog report custom -d monthly -p 2025-10 -c "餐饮,交通" -o text
echo ""

echo "2.3 无效分类测试（预期失败）"
uv run cashlog report custom -d monthly -p 2025-10 -c "不存在的分类" -o text
echo ""

read -p "测试2完成，按回车键继续..."
echo ""

# 测试3: 自定义字段功能测试
echo "测试3: 自定义字段功能测试"
echo "-------------------------------------------"
echo "3.1 选择金额和分类字段"
uv run cashlog report custom -d monthly -p 2025-10 -f "金额,分类" -o text
echo ""

echo "3.2 选择金额、分类和日期字段"
uv run cashlog report custom -d monthly -p 2025-10 -f "金额,分类,日期" -o text
echo ""

echo "3.3 选择所有字段"
uv run cashlog report custom -d monthly -p 2025-10 -f "金额,分类,待办ID,日期,交易描述" -o text
echo ""

echo "3.4 无效字段测试（预期失败）"
uv run cashlog report custom -d monthly -p 2025-10 -f "不存在的字段" -o text
echo ""

read -p "测试3完成，按回车键继续..."
echo ""

# 测试4: 环比计算功能测试
echo "测试4: 环比计算功能测试"
echo "-------------------------------------------"
echo "4.1 月度环比数据"
uv run cashlog report custom -d monthly -p 2025-10 -co -o text
echo ""

echo "4.2 季度环比数据"
uv run cashlog report custom -d quarterly -p 2025-Q4 -co -o text
echo ""

echo "4.3 年度环比数据"
uv run cashlog report custom -d yearly -p 2025 -co -o text
echo ""

read -p "测试4完成，按回车键继续..."
echo ""

# 测试5: 组合功能测试
echo "测试5: 组合功能测试"
echo "-------------------------------------------"
echo "5.1 时间区间+分类筛选"
uv run cashlog report custom -s 2025-10-01 -e 2025-10-31 -c "餐饮,交通" -o text
echo ""

echo "5.2 时间维度+自定义字段+环比"
uv run cashlog report custom -d monthly -p 2025-10 -f "金额,分类,日期" -co -o text
echo ""

echo "5.3 所有功能组合"
uv run cashlog report custom -d weekly -p 2025-W40 -c "餐饮,交通" -f "金额,分类,日期" -co -o text
echo ""

read -p "测试5完成，按回车键继续..."
echo ""

# 测试6: 输出格式测试
echo "测试6: 输出格式测试"
echo "-------------------------------------------"
echo "6.1 Markdown格式输出"
uv run cashlog report custom -d monthly -p 2025-10 -o markdown
echo ""

echo "6.2 保存到文件"
uv run cashlog report custom -d monthly -p 2025-10 --save-to-file
echo "文件已保存为: report_custom_monthly_2025-10.text"
echo ""

read -p "测试6完成，按回车键继续..."
echo ""

# 测试7: 边界条件测试
echo "测试7: 边界条件测试"
echo "-------------------------------------------"
echo "7.1 无效的时间周期格式（预期失败）"
uv run cashlog report custom -d monthly -p "无效格式" -o text
echo ""

echo "7.2 结束日期早于开始日期（预期失败）"
uv run cashlog report custom -s 2025-10-31 -e 2025-10-01 -o text
echo ""

echo "7.3 无数据的时间段"
uv run cashlog report custom -d daily -p 2099-12-31 -o text
echo ""

read -p "测试7完成，按回车键继续..."
echo ""

# 测试8: CLI命令帮助测试
echo "测试8: CLI命令帮助测试"
echo "-------------------------------------------"
echo "8.1 report命令帮助"
uv run cashlog report --help
echo ""

echo "8.2 custom命令帮助"
uv run cashlog report custom --help
echo ""

read -p "测试8完成，按回车键继续..."
echo ""

# 完成测试
echo "==========================================="
echo "所有功能测试已完成！"
echo "==========================================="
echo ""
echo "测试总结："
echo "- 时间维度：支持daily/weekly/monthly/quarterly/yearly/自定义区间"
echo "- 分类筛选：支持单/多分类筛选及分类有效性校验"
echo "- 自定义字段：支持金额,分类,待办ID,日期,交易描述"
echo "- 环比计算：支持按时间维度匹配基准并计算增长百分比"
echo "- 输出格式：支持text和markdown格式"
echo "- 边界条件：包含错误处理和异常情况处理"
echo ""
echo "请检查测试结果是否符合预期。"
echo 