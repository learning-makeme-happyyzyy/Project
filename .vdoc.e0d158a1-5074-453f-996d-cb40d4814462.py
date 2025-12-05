# type: ignore
# flake8: noqa
import json
import re
import ast
import pandas as pd
from typing import List, Dict, Any
import subprocess
import sys
import tempfile
import os
import time

class HumanEvalEvaluator:
    def __init__(self, data_file: str):
        self.data_file = data_file
        self.raw_data = self.load_data()
        self.cleaned_data = []
        
    def load_data(self) -> List[Dict]:
        """加载原始数据"""
        with open(self.data_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    # ==============================================================
    # ★★★★★ 完全健壮的提取函数（已整合） ★★★★★
    # ==============================================================
    def extract_pure_function(self, generated_code: str, prompt: str, entry_point: str) -> str:

    print(f"\n=== 调试信息 ===")
    print(f"入口点: {entry_point}")

    # 1. 从 prompt 中提取 import 行
    import_lines = []
    for line in prompt.split("\n"):
        stripped = line.strip()
        if stripped.startswith("import ") or stripped.startswith("from "):
            import_lines.append(line)
    imports = "\n".join(import_lines)

    # 2. 优先提取 ```python ... ``` 代码块
    python_block = re.findall(r"```python(.*?)```", generated_code, flags=re.DOTALL)
    
    if python_block:
        candidate_code = python_block[0].strip()
        print(f"找到Python代码块，长度: {len(candidate_code)}")
    else:
        # 尝试普通代码块
        any_block = re.findall(r"```(.*?)```", generated_code, flags=re.DOTALL)
        if any_block:
            candidate_code = any_block[0].strip()
            print(f"找到普通代码块，长度: {len(candidate_code)}")
        else:
            candidate_code = generated_code.strip()
            print(f"使用原始代码，长度: {len(candidate_code)}")

    # 3. 修复正则表达式 - 简化匹配逻辑
    print(f"候选代码前300字符:\n{candidate_code[:300]}")
    
    # 策略1: 直接匹配从函数定义开始到文件结束
    func_pattern = rf"def\s+{entry_point}\s*\([^)]*\)\s*:[\s\S]*"
    match = re.search(func_pattern, candidate_code, flags=re.DOTALL)

    if match:
        func_code = match.group(0).rstrip()
        print(f"✅ 成功匹配函数，提取长度: {len(func_code)}")
        
        # 清理掉可能的多余内容（如后面的示例使用）
        if "if __name__ == \"__main__\":" in func_code:
            func_code = func_code.split("if __name__ == \"__main__\":")[0].rstrip()
            print(f"清理了 __main__ 部分")
            
    else:
        print(f"❌ 精确匹配失败，尝试简单匹配任何函数")
        # 简单匹配：任何函数定义到文件结束
        simple_pattern = r"def\s+\w+\s*\([^)]*\)\s*:[\s\S]*"
        simple_match = re.search(simple_pattern, candidate_code, flags=re.DOTALL)
        
        if simple_match:
            func_code = simple_match.group(0).rstrip()
            print(f"✅ 简单匹配成功，提取长度: {len(func_code)}")
        else:
            print(f"❌ 所有匹配都失败")
            return imports + "\n\n# ERROR: no function found\n"

    # 4. 修复缩进 - 简化版本
    def fix_indentation(code: str) -> str:
        lines = code.split("\n")
        if len(lines) <= 1:
            return code
            
        # 保持第一行（函数定义）不变
        result_lines = [lines[0]]
        
        # 处理函数体内的行
        for line in lines[1:]:
            stripped = line.lstrip()
            if stripped:
                # 统一缩进为4个空格
                result_lines.append(" " * 4 + stripped)
            else:
                result_lines.append("")
                
        return "\n".join(result_lines)

    fixed_func_code = fix_indentation(func_code)
    print(f"修复缩进后长度: {len(fixed_func_code)}")

    # 5. 返回 imports + 函数体
    final_code = imports + "\n\n" + fixed_func_code.strip() + "\n"
    print(f"最终代码长度: {len(final_code)}")
    return final_code

    # ==============================================================

    def clean_all_data(self):
        """清理所有数据"""
        print("开始数据清理...")
        
        for item in self.raw_data:
            cleaned_item = item.copy()
            
            pure_code = self.extract_pure_function(
                generated_code=item['generated_code'],
                prompt=item['prompt'],
                entry_point=item['entry_point']
            )

            cleaned_item['pure_generated_code'] = pure_code
            cleaned_item['code_length'] = len(pure_code)
            cleaned_item['has_function_def'] = 'def ' in pure_code
            
            self.cleaned_data.append(cleaned_item)
        
        print(f"数据清理完成，共处理 {len(self.cleaned_data)} 个样本")
        
    def analyze_cleaning_effectiveness(self):
        """分析清理效果"""
        total_samples = len(self.cleaned_data)
        has_function_def = sum(1 for item in self.cleaned_data if item['has_function_def'])
        
        print(f"\n清理效果分析:")
        print(f"总样本数: {total_samples}")
        print(f"成功提取函数定义的样本: {has_function_def} ({has_function_def/total_samples*100:.1f}%)")
        
        print(f"\n清理示例:")
        for i, item in enumerate(self.cleaned_data[:2]):
            print(f"\n--- 示例 {i+1} ---")
            print(f"原始代码长度: {len(item['generated_code'])} 字符")
            print(f"清理后长度: {len(item['pure_generated_code'])} 字符")
            print(f"清理后代码预览: {item['pure_generated_code'][:200]}...")

# 运行
evaluator = HumanEvalEvaluator('full_experiment_results/checkpoint_gpt_4o_mini_problem_0.json')
evaluator.clean_all_data()
evaluator.analyze_cleaning_effectiveness()



