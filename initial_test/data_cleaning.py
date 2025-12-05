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
        """
        从 LLM 输出中提取真正的函数代码。
        自动保留 imports，只提取 entry_point 对应的函数，实现研究级别的清洗。
        """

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
        else:
            # 尝试普通代码块
            any_block = re.findall(r"```(.*?)```", generated_code, flags=re.DOTALL)
            if any_block:
                candidate_code = any_block[0].strip()
            else:
                candidate_code = generated_code.strip()

        # 去掉非代码说明性文字
        lines = candidate_code.split("\n")
        filtered = []
        for ln in lines:
            if "def " in ln or ln.strip().startswith("from ") or ln.strip().startswith("import "):
                filtered.append(ln)
        if filtered:
            candidate_code = "\n".join(filtered)

        # 3. 提取 entry_point 对应的函数
        func_pattern = rf"(def\s+{entry_point}\s*\([^)]*\)\s*:[\s\S]*?)(?=\ndef\s|\nclass\s|$)"
        match = re.search(func_pattern, candidate_code, flags=re.DOTALL)

        if match:
            func_code = match.group(1).rstrip()
        else:
            # fallback：提取任意函数
            fallback = re.findall(r"def\s+\w+\s*\([^)]*\)\s*:[\s\S]*?(?=\ndef\s|\nclass\s|$)", candidate_code, re.DOTALL)
            if fallback:
                func_code = fallback[0].strip()
            else:
                return imports + "\n\n# ERROR: no function found\n"

        # 4. 修复缩进
        def fix_indentation(code: str) -> str:
            lines = code.split("\n")
            new_lines = []
            min_indent = None

            for ln in lines[1:]:
                stripped = ln.lstrip()
                if stripped:
                    indent = len(ln) - len(stripped)
                    if min_indent is None or indent < min_indent:
                        min_indent = indent

            if min_indent is None or min_indent == 0:
                min_indent = 4

            for ln in lines[1:]:
                stripped = ln.lstrip()
                if stripped:
                    new_lines.append(" " * 4 + stripped)
                else:
                    new_lines.append("")

            return lines[0] + "\n" + "\n".join(new_lines)

        fixed_func_code = fix_indentation(func_code)

        # 5. 返回 imports + 函数体
        final_code = imports + "\n\n" + fixed_func_code.strip() + "\n"
        return final_code

    # ==============================================================

    def clean_all_data(self):
        """清理所有数据"""
        print("开始数据清理...")
        
        for item in self.raw_data:
            cleaned_item = item.copy()
            
            # ★ 新版：传入 prompt 与 entry_point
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


# =======================
# 正确性测试
# =======================

class CodeTester:
    def __init__(self):
        self.results = []
    
    def create_executable_script(self, function_code: str, test_code: str, entry_point: str) -> str:
        script = f"""
{function_code}

{test_code}

# 执行测试
try:
    check({entry_point})
    print("TEST_RESULT:PASS")
    print("ERROR_MESSAGE:")
except AssertionError as e:
    print("TEST_RESULT:FAIL")
    print(f"ERROR_MESSAGE:AssertionError: {{e}}")
except Exception as e:
    print("TEST_RESULT:ERROR")
    print(f"ERROR_MESSAGE:{{e}}")
"""
        return script
    
    def execute_test(self, function_code: str, test_code: str, entry_point: str, timeout: int = 10) -> Dict[str, Any]:
        try:
            script_content = self.create_executable_script(function_code, test_code, entry_point)
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(script_content)
                temp_file = f.name
            
            start_time = time.time()
            result = subprocess.run(
                [sys.executable, temp_file],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            execution_time = time.time() - start_time
            
            os.unlink(temp_file)
            
            test_result = "ERROR"
            error_message = ""
            
            for line in result.stdout.split('\n'):
                if line.startswith('TEST_RESULT:'):
                    test_result = line.split(':')[1]
                elif line.startswith('ERROR_MESSAGE:'):
                    error_message = line.split(':', 1)[1] if ':' in line else ""
            
            return {
                'test_status': test_result,
                'pass@1': 1 if test_result == 'PASS' else 0,
                'error_message': error_message,
                'execution_time': execution_time,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'timeout': False
            }
            
        except subprocess.TimeoutExpired:
            return {'test_status':'TIMEOUT','pass@1':0,'error_message':'timeout','execution_time':timeout}
        except Exception as e:
            return {'test_status':'ERROR','pass@1':0,'error_message':str(e),'execution_time':0}
    
    def run_all_tests(self, cleaned_data: List[Dict]):
        print("开始代码正确性测试...")
        
        for i, item in enumerate(cleaned_data):
            print(f"测试样本 {i+1}/{len(cleaned_data)}: {item['task_id']} - {item['condition']} - 迭代 {item['iteration']}")
            
            test_result = self.execute_test(
                item['pure_generated_code'],
                item['test_code'],
                item['entry_point']
            )
            
            combined_result = {**item, **test_result}
            self.results.append(combined_result)
            
            time.sleep(0.1)
        
        print("所有测试完成!")

    def calculate_robust_pass_at_1(self, results: List[Dict]) -> pd.DataFrame:
        df = pd.DataFrame(results)
        
        stats = df.groupby(['task_id', 'condition']).agg({
            'pass@1': ['count', 'sum'],
            'execution_time': 'mean',
            'code_length': 'mean'
        })
        
        stats.columns = ['total_iterations', 'pass_count', 'avg_execution_time', 'avg_code_length']
        stats['robust_pass@1'] = stats['pass_count'] / stats['total_iterations']
        
        return stats.reset_index()


# ===============================
# 主流程
# ===============================

evaluator = HumanEvalEvaluator('full_experiment_results/checkpoint_gpt_4o_mini_problem_0.json')
evaluator.clean_all_data()
evaluator.analyze_cleaning_effectiveness()

tester = CodeTester()
tester.run_all_tests(evaluator.cleaned_data)

robust_stats = tester.calculate_robust_pass_at_1(tester.results)
print("\n稳健 pass@1：")
print(robust_stats)
