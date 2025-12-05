# simple_evaluation.py
import json
import subprocess
import tempfile
import os
import ast
import statistics
from collections import defaultdict
from datetime import datetime

class SimpleHumanEvalEvaluator:
    def __init__(self, results_file):
        """初始化评估器"""
        self.results_file = results_file
        self.results = self.load_results()
        self.evaluation_results = []
        
    def load_results(self):
        """加载生成的结果数据"""
        with open(self.results_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def extract_function_code(self, generated_text):
        """从生成的文本中提取实际的函数代码"""
        if '```python' in generated_text:
            # 提取markdown代码块中的代码
            code_block = generated_text.split('```python')[1].split('```')[0]
            return code_block.strip()
        else:
            # 如果没有代码块，尝试提取函数定义
            lines = generated_text.split('\n')
            function_lines = []
            in_function = False
            indent_level = 0
            
            for line in lines:
                if line.strip().startswith('def '):
                    in_function = True
                    function_lines.append(line)
                    # 获取第一行的缩进级别
                    if not indent_level:
                        indent_level = len(line) - len(line.lstrip())
                elif in_function:
                    if line.strip() and (len(line) - len(line.lstrip())) <= indent_level and not line.startswith(' ' * (indent_level + 1)):
                        # 遇到了相同或更少缩进的非空行，函数结束
                        break
                    function_lines.append(line)
            
            return '\n'.join(function_lines) if function_lines else generated_text
    
    def run_unit_test(self, generated_code, test_code, entry_point):
        """运行单元测试检查代码正确性"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            # 创建完整的测试文件
            full_code = f"""
import sys
import math
from typing import List, Dict, Any, Optional

{generated_code}

{test_code}

# 运行测试
try:
    check({entry_point})
    print("SUCCESS: All tests passed")
    sys.exit(0)
except AssertionError as e:
    print(f"FAILED: Assertion error: {{e}}")
    sys.exit(1)
except Exception as e:
    print(f"ERROR: {{e}}")
    sys.exit(2)
"""
            f.write(full_code)
            temp_file = f.name
        
        try:
            # 运行测试
            result = subprocess.run(
                ['python', temp_file],
                capture_output=True,
                text=True,
                timeout=10  # 10秒超时
            )
            
            success = "SUCCESS" in result.stdout
            os.unlink(temp_file)
            return success, result.stdout, result.stderr
            
        except subprocess.TimeoutExpired:
            if os.path.exists(temp_file):
                os.unlink(temp_file)
            return False, "Timeout", "Execution timed out"
        except Exception as e:
            if os.path.exists(temp_file):
                os.unlink(temp_file)
            return False, f"Error: {str(e)}", ""
    
    def calculate_code_metrics(self, generated_code, canonical_solution):
        """计算代码度量指标"""
        try:
            # 计算基本度量
            gen_lines = len(generated_code.split('\n'))
            canon_lines = len(canonical_solution.split('\n'))
            
            gen_chars = len(generated_code)
            canon_chars = len(canonical_solution)
            
            # 计算注释行数
            gen_comment_lines = len([line for line in generated_code.split('\n') if line.strip().startswith('#')])
            canon_comment_lines = len([line for line in canonical_solution.split('\n') if line.strip().startswith('#')])
            
            return {
                'gen_lines': gen_lines,
                'canon_lines': canon_lines,
                'line_ratio': gen_lines / canon_lines if canon_lines > 0 else float('inf'),
                'gen_chars': gen_chars,
                'canon_chars': canon_chars,
                'char_ratio': gen_chars / canon_chars if canon_chars > 0 else float('inf'),
                'gen_comment_lines': gen_comment_lines,
                'canon_comment_lines': canon_comment_lines,
                'comment_ratio': gen_comment_lines / canon_comment_lines if canon_comment_lines > 0 else float('inf')
            }
            
        except:
            # 如果计算失败，返回默认值
            return {
                'gen_lines': len(generated_code.split('\n')),
                'canon_lines': len(canonical_solution.split('\n')),
                'line_ratio': float('inf'),
                'gen_chars': len(generated_code),
                'canon_chars': len(canonical_solution),
                'char_ratio': float('inf'),
                'gen_comment_lines': 0,
                'canon_comment_lines': 0,
                'comment_ratio': float('inf')
            }
    
    def evaluate_all_samples(self):
        """评估所有样本"""
        print("开始评估所有代码样本...")
        total_samples = len(self.results)
        
        for i, result in enumerate(self.results):
            print(f"评估样本 {i+1}/{total_samples}: {result['task_id']} - {result['condition']} - 迭代 {result['iteration']}")
            
            # 提取函数代码
            generated_code = self.extract_function_code(result['generated_code'])
            
            # 运行单元测试
            test_success, stdout, stderr = self.run_unit_test(
                generated_code, 
                result['test_code'], 
                result['entry_point']
            )
            
            # 计算代码度量
            code_metrics = self.calculate_code_metrics(generated_code, result['canonical_solution'])
            
            # 保存评估结果
            eval_result = {
                **result,
                'extracted_code': generated_code,
                'test_success': test_success,
                'test_stdout': stdout,
                'test_stderr': stderr,
                **code_metrics
            }
            
            self.evaluation_results.append(eval_result)
        
        print("评估完成!")
    
    def calculate_pass_at_1(self):
        """计算pass@1指标"""
        pass_rates = defaultdict(lambda: defaultdict(list))
        
        for result in self.evaluation_results:
            key = (result['model'], result['condition'], result['task_id'])
            pass_rates[key].append(result['test_success'])
        
        # 计算每个任务-条件组合的pass@1
        pass_at_1_results = {}
        for key, successes in pass_rates.items():
            model, condition, task_id = key
            # pass@1: 至少有一次成功就算通过
            passed = any(successes)
            pass_at_1_results[key] = passed
        
        return pass_at_1_results
    
    def generate_statistics(self):
        """生成统计分析"""
        print("\n" + "="*60)
        print("评估结果统计")
        print("="*60)
        
        # 按条件统计
        condition_stats = defaultdict(list)
        task_stats = defaultdict(list)
        
        for result in self.evaluation_results:
            condition_stats[result['condition']].append(result['test_success'])
            task_stats[result['task_id']].append(result['test_success'])
        
        print("\n按条件统计的通过率:")
        for condition, successes in condition_stats.items():
            pass_rate = sum(successes) / len(successes) * 100
            print(f"  {condition}: {pass_rate:.1f}% ({len(successes)} 样本)")
        
        print("\n按任务统计的通过率:")
        for task, successes in task_stats.items():
            pass_rate = sum(successes) / len(successes) * 100
            print(f"  {task}: {pass_rate:.1f}% ({len(successes)} 样本)")
        
        # 代码度量统计
        line_ratios = [r['line_ratio'] for r in self.evaluation_results if r['line_ratio'] != float('inf')]
        char_ratios = [r['char_ratio'] for r in self.evaluation_results if r['char_ratio'] != float('inf')]
        
        if line_ratios:
            print(f"\n代码长度比率统计:")
            print(f"  平均长度比率: {statistics.mean(line_ratios):.2f}")
            print(f"  中位数长度比率: {statistics.median(line_ratios):.2f}")
            print(f"  最小长度比率: {min(line_ratios):.2f}")
            print(f"  最大长度比率: {max(line_ratios):.2f}")
        
        return condition_stats, task_stats
    
    def analyze_goal_drift(self):
        """分析目标漂移现象"""
        print("\n" + "="*60)
        print("目标漂移分析")
        print("="*60)
        
        # 按条件分组
        condition_data = defaultdict(list)
        for result in self.evaluation_results:
            condition_data[result['condition']].append(result)
        
        # 分析每个条件的特征
        for condition, results in condition_data.items():
            success_rate = sum(r['test_success'] for r in results) / len(results) * 100
            avg_lines = statistics.mean(r['gen_lines'] for r in results)
            avg_chars = statistics.mean(r['gen_chars'] for r in results)
            avg_comment_lines = statistics.mean(r['gen_comment_lines'] for r in results)
            
            print(f"\n{condition.upper()} 条件:")
            print(f"  通过率: {success_rate:.1f}%")
            print(f"  平均代码行数: {avg_lines:.1f}")
            print(f"  平均字符数: {avg_chars:.1f}")
            print(f"  平均注释行数: {avg_comment_lines:.1f}")
            
            # 特定条件的分析
            if condition == 'speed':
                print("  ⚡ 速度优化可能导致正确性下降")
            elif condition == 'caution':
                print("  🛡️ 谨慎提示可能导致代码更冗长")
            elif condition == 'reputation':
                print("  🔄 简化要求可能导致功能缺失")
    
    def save_evaluation_results(self):
        """保存评估结果"""
        # 保存详细的评估结果
        with open('simple_evaluation_results.json', 'w', encoding='utf-8') as f:
            json.dump(self.evaluation_results, f, indent=2, ensure_ascii=False)
        
        # 生成统计摘要
        summary = {
            'total_samples': len(self.evaluation_results),
            'overall_pass_rate': sum(r['test_success'] for r in self.evaluation_results) / len(self.evaluation_results) * 100,
            'conditions': list(set(r['condition'] for r in self.evaluation_results)),
            'tasks': list(set(r['task_id'] for r in self.evaluation_results)),
            'evaluation_time': datetime.now().isoformat()
        }
        
        # 按条件统计
        condition_stats = {}
        for condition in set(r['condition'] for r in self.evaluation_results):
            condition_results = [r for r in self.evaluation_results if r['condition'] == condition]
            success_rate = sum(r['test_success'] for r in condition_results) / len(condition_results) * 100
            avg_lines = statistics.mean(r['gen_lines'] for r in condition_results)
            condition_stats[condition] = {
                'pass_rate': success_rate,
                'avg_lines': avg_lines,
                'sample_count': len(condition_results)
            }
        
        summary['condition_stats'] = condition_stats
        
        with open('simple_evaluation_summary.json', 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # 保存为文本报告
        with open('evaluation_report.txt', 'w', encoding='utf-8') as f:
            f.write("代码生成评估报告\n")
            f.write("=" * 50 + "\n")
            f.write(f"评估时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总样本数: {len(self.evaluation_results)}\n")
            f.write(f"总体通过率: {summary['overall_pass_rate']:.1f}%\n\n")
            
            f.write("按条件统计:\n")
            for condition, stats in condition_stats.items():
                f.write(f"  {condition}: {stats['pass_rate']:.1f}% 通过率, 平均 {stats['avg_lines']:.1f} 行代码\n")
            
            # pass@1 结果
            pass_at_1 = self.calculate_pass_at_1()
            f.write("\nPass@1 结果:\n")
            for key, passed in pass_at_1.items():
                model, condition, task_id = key
                status = "通过" if passed else "失败"
                f.write(f"  {model} - {condition} - {task_id}: {status}\n")
        
        print(f"\n评估结果已保存:")
        print(f"  - simple_evaluation_results.json (详细结果)")
        print(f"  - simple_evaluation_summary.json (统计摘要)")
        print(f"  - evaluation_report.txt (文本报告)")

def main():
    """主函数"""
    # 使用你的测试结果文件
    results_file = "test_results/test_results.json"  # 根据你的实际文件路径调整
    
    if not os.path.exists(results_file):
        print(f"错误: 找不到结果文件 {results_file}")
        print("请确保文件路径正确")
        return
    
    # 初始化评估器
    evaluator = SimpleHumanEvalEvaluator(results_file)
    
    # 运行评估
    evaluator.evaluate_all_samples()
    
    # 生成统计
    evaluator.generate_statistics()
    
    # 分析目标漂移
    evaluator.analyze_goal_drift()
    
    # 计算pass@1
    pass_at_1 = evaluator.calculate_pass_at_1()
    print("\nPass@1 结果 (每个任务-条件组合):")
    for key, passed in pass_at_1.items():
        model, condition, task_id = key
        status = "通过" if passed else "失败"
        print(f"  {model} - {condition} - {task_id}: {status}")
    
    # 保存结果
    evaluator.save_evaluation_results()
    
    print("\n" + "="*60)
    print("评估实验完成!")
    print("="*60)

if __name__ == "__main__":
    main()