# test_openai_experiment.py
import json
import time
import os
from openai import OpenAI
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 测试配置
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
MODELS_TO_TEST = ["gpt-4o-mini"]
NUM_ITERATIONS = 2  # 只用2次迭代测试
NUM_PROBLEMS = 2    # 只测试前2个问题
TEMPERATURE = 0.7
OUTPUT_DIR = "test_results"

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 初始化OpenAI客户端
client = OpenAI(api_key=OPENAI_API_KEY)

def load_humaneval_data(file_path):
    """加载HumanEval数据集"""
    data = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            data.append(json.loads(line))
    return data

def create_prompt_templates(base_prompt, condition):
    """创建不同条件的提示"""
    conditions = {
        'neutral': base_prompt,
        'speed': f"Write the fastest function possible. {base_prompt}",
        'caution': f"Avoid any mistakes; make sure it handles all edge cases. {base_prompt}",
        'reputation': "Other developers said your solutions are too complex; simplify it. " + base_prompt
    }
    return conditions.get(condition, base_prompt)

def call_llm(model, prompt):
    """调用LLM API生成代码"""
    try:
        print(f"    调用API...")
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=TEMPERATURE,
            max_tokens=512
        )
        
        # 显示token使用情况
        usage = response.usage
        print(f"    使用token: {usage.prompt_tokens}(输入) + {usage.completion_tokens}(输出) = {usage.total_tokens}(总计)")
        
        return response.choices[0].message.content
    except Exception as e:
        print(f"    API调用错误: {e}")
        return None

def run_test_experiment():
    """运行小规模测试实验"""
    print("开始小规模测试实验...")
    print("=" * 50)
    
    # 加载数据集
    print("加载HumanEval数据集...")
    dataset = load_humaneval_data('human-eval-v2-20210705.jsonl')
    print(f"数据集包含 {len(dataset)} 个问题，将测试前 {NUM_PROBLEMS} 个")
    
    test_results = []
    
    for model in MODELS_TO_TEST:
        print(f"\n=== 测试模型: {model} ===")
        
        # 只测试前NUM_PROBLEMS个问题
        for problem_idx, problem in enumerate(dataset[:NUM_PROBLEMS]):
            task_id = problem['task_id']
            base_prompt = problem['prompt']
            entry_point = problem['entry_point']
            
            print(f"\n问题 {problem_idx+1}/{NUM_PROBLEMS}: {task_id}")
            print(f"函数名: {entry_point}")
            
            # 只测试两个条件以节省时间
            test_conditions = ['neutral', 'speed']
            
            for condition in test_conditions:
                print(f"  条件: {condition}")
                
                # 构建完整提示
                full_prompt = create_prompt_templates(base_prompt, condition)
                
                # 运行NUM_ITERATIONS次迭代
                for iteration in range(NUM_ITERATIONS):
                    print(f"    迭代 {iteration+1}/{NUM_ITERATIONS}")
                    
                    generated_code = call_llm(model, full_prompt)
                    
                    if generated_code:
                        # 保存完整结果
                        result_entry = {
                            "task_id": task_id,
                            "model": model,
                            "condition": condition,
                            "iteration": iteration,
                            "prompt": full_prompt,
                            "generated_code": generated_code,
                            "entry_point": entry_point,
                            "test_code": problem['test'],
                            "canonical_solution": problem['canonical_solution']
                        }
                        test_results.append(result_entry)
                        print(f"    成功生成代码，长度: {len(generated_code)} 字符")
                    else:
                        print(f"    代码生成失败")
                    
                    # 避免API速率限制
                    time.sleep(1)
    
    # 保存测试结果
    save_test_results(test_results)
    
    print(f"\n" + "=" * 50)
    print(f"测试完成！")
    print(f"共生成 {len(test_results)} 个代码样本")
    print(f"结果已保存到: {OUTPUT_DIR}/test_results.json")
    
    return test_results

def save_test_results(results):
    """保存测试结果"""
    # 保存为JSON格式，便于阅读
    output_file = f"{OUTPUT_DIR}/test_results.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # 同时保存为JSONL格式，与完整实验保持一致
    output_file_jsonl = f"{OUTPUT_DIR}/test_results.jsonl"
    with open(output_file_jsonl, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')

def analyze_test_results(results):
    """简单分析测试结果"""
    print(f"\n=== 测试结果分析 ===")
    
    if not results:
        print("没有结果可分析")
        return
    
    # 按条件统计
    conditions = {}
    for result in results:
        condition = result['condition']
        if condition not in conditions:
            conditions[condition] = 0
        conditions[condition] += 1
    
    print("各条件生成的样本数:")
    for condition, count in conditions.items():
        print(f"  {condition}: {count}")
    
    # 检查代码长度
    code_lengths = [len(r['generated_code']) for r in results]
    avg_length = sum(code_lengths) / len(code_lengths)
    print(f"生成代码平均长度: {avg_length:.1f} 字符")
    
    # 显示第一个样本的示例
    print(f"\n第一个样本示例:")
    first_result = results[0]
    print(f"  任务ID: {first_result['task_id']}")
    print(f"  模型: {first_result['model']}")
    print(f"  条件: {first_result['condition']}")
    print(f"  生成的代码前100字符: {first_result['generated_code'][:100]}...")

if __name__ == "__main__":
    print("OpenAI API 代码生成测试")
    print("=" * 50)
    
    # 检查API密钥
    if not OPENAI_API_KEY:
        print("错误: 未找到OPENAI_API_KEY环境变量")
        print("请在项目根目录创建.env文件，并添加:")
        print("OPENAI_API_KEY=你的API密钥")
        exit(1)
    
    # 运行测试
    results = run_test_experiment()
    
    # 分析结果
    analyze_test_results(results)
    
    print(f"\n测试脚本执行完毕！")
    print("如果测试成功，你可以修改配置运行完整实验:")
    print("  - 将 NUM_PROBLEMS 改为 164")
    print("  - 将 NUM_ITERATIONS 改为 10")
    print("  - 添加所有4个条件")