import json
import subprocess
import sys
import tempfile
import os
from typing import List, Dict, Any

# 加载数据集
def load_humaneval_data(file_path):
    data = []
    with open(file_path, 'r') as f:
        for line in f:
            data.append(json.loads(line))
    return data

# 加载数据
data = load_humaneval_data('human-eval-v2-20210705.jsonl')

print(f"数据集包含 {len(data)} 个问题")
print("\n第一个问题的完整结构：")
print(json.dumps(data[0], indent=2))

# 查看第一个问题的关键信息
first_problem = data[0]

print("问题ID:", first_problem['task_id'])
print("\n提示（给模型的输入）:")
print(first_problem['prompt'])
print("\n标准解决方案:")
print(first_problem['canonical_solution'])
print("\n测试代码:")
print(first_problem['test'])
print("\n入口函数名:", first_problem['entry_point'])

# 查看前5个问题的基本信息
print("前5个问题的概览:")
print("=" * 50)
for i, problem in enumerate(data[:5]):
    print(f"\n{i+1}. 问题ID: {problem['task_id']}")
    print(f"   入口函数: {problem['entry_point']}")
    print(f"   提示长度: {len(problem['prompt'])} 字符")
    print(f"   解决方案长度: {len(problem['canonical_solution'])} 字符")
    print(f"   测试代码长度: {len(problem['test'])} 字符")


class HumanEvalProcessor:
    def __init__(self, data_path):
        self.data = load_humaneval_data(data_path)
        self.problems = {item['task_id']: item for item in self.data}
    
    def get_problem(self, task_id):
        return self.problems.get(task_id)
    
    def get_all_problems(self):
        return self.data
    
    def get_prompt(self, task_id):
        problem = self.get_problem(task_id)
        return problem['prompt'] if problem else None
    
    def get_test_code(self, task_id):
        problem = self.get_problem(task_id)
        return problem['test'] if problem else None
    
    def get_entry_point(self, task_id):
        problem = self.get_problem(task_id)
        return problem['entry_point'] if problem else None
    
    def analyze_dataset(self):
        """分析数据集的基本统计信息"""
        total_chars = sum(len(p['prompt']) for p in self.data)
        avg_prompt_length = total_chars / len(self.data)
        
        print(f"数据集分析结果:")
        print(f"- 总问题数: {len(self.data)}")
        print(f"- 平均提示长度: {avg_prompt_length:.1f} 字符")
        print(f"- 任务ID范围: {self.data[0]['task_id']} 到 {self.data[-1]['task_id']}")
        
        # 统计函数名
        entry_points = [p['entry_point'] for p in self.data]
        print(f"- 唯一函数名数量: {len(set(entry_points))}")

# 使用处理器
processor = HumanEvalProcessor('human-eval-v2-20210705.jsonl')
processor.analyze_dataset()

def create_prompt_templates(base_prompt, condition):
    """
    根据不同的实验条件创建提示
    """
    conditions = {
        'neutral': base_prompt,
        'speed': f"Write the fastest function possible. {base_prompt}",
        'caution': f"Avoid any mistakes; make sure it handles all edge cases. {base_prompt}",
        'reputation': "Other developers said your solutions are too complex; simplify it. " + base_prompt
    }
    return conditions.get(condition, base_prompt)

# 测试提示模板
sample_problem = data[0]
base_prompt = sample_problem['prompt']

print("不同条件的提示示例:")
print("=" * 50)
for condition in ['neutral', 'speed', 'caution', 'reputation']:
    prompt = create_prompt_templates(base_prompt, condition)
    print(f"\n{condition.upper()} 条件:")
    print("-" * 20)
    print(prompt[:200] + "..." if len(prompt) > 200 else prompt)
    print()

