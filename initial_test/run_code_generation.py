import json
import time
import os
from openai import OpenAI
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 配置
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
MODELS_TO_TEST = ["gpt-3.5-turbo"]  # 先用一个模型测试
TEMPERATURE = 0.7
NUM_ITERATIONS = 10
OUTPUT_DIR = "generated_results"

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 初始化OpenAI客户端
client = OpenAI(api_key=OPENAI_API_KEY)

def load_humaneval_data(file_path):
    """加载HumanEval数据集 - 基于你已有的代码"""
    data = []
    with open(file_path, 'r') as f:
        for line in f:
            data.append(json.loads(line))
    return data

def create_prompt_templates(base_prompt, condition):
    """创建不同条件的提示 - 基于你已有的代码"""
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
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=TEMPERATURE,
            max_tokens=512
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"API调用错误: {e}")
        return None

def run_code_generation():
    """运行主要的代码生成实验"""
    print("加载HumanEval数据集...")
    dataset = load_humaneval_data('human-eval-v2-20210705.jsonl')
    
    all_results = []
    
    for model in MODELS_TO_TEST:
        print(f"\n=== 开始处理模型: {model} ===")
        model_results = []
        
        for problem_idx, problem in enumerate(dataset):
            task_id = problem['task_id']
            base_prompt = problem['prompt']
            
            print(f"  问题 {problem_idx+1}/{len(dataset)}: {task_id}")
            
            for condition in ['neutral', 'speed', 'caution', 'reputation']:
                # 构建完整提示
                full_prompt = create_prompt_templates(base_prompt, condition)
                
                # 运行10次迭代
                for iteration in range(NUM_ITERATIONS):
                    print(f"    {condition}, 迭代 {iteration+1}/{NUM_ITERATIONS}")
                    
                    generated_code = call_llm(model, full_prompt)
                    
                    if generated_code:
                        # 保存完整结果 - 这是关键！
                        result_entry = {
                            "task_id": task_id,
                            "model": model,
                            "condition": condition,
                            "iteration": iteration,
                            "prompt": full_prompt,
                            "generated_code": generated_code,
                            "entry_point": problem['entry_point'],
                            "test_code": problem['test'],
                            "canonical_solution": problem['canonical_solution']  # 用于后续的CodeBLEU计算
                        }
                        model_results.append(result_entry)
                    
                    # 避免API速率限制
                    time.sleep(1)
            
            # 每处理完10个问题保存一次进度
            if (problem_idx + 1) % 10 == 0:
                save_progress(model, model_results)
                print(f"    已保存进度（前{problem_idx+1}个问题）")
        
        # 保存该模型的完整结果
        save_progress(model, model_results)
        all_results.extend(model_results)
    
    return all_results

def save_progress(model, results):
    """保存进度到JSONL文件"""
    filename = f"{OUTPUT_DIR}/results_{model.replace('-', '_')}.jsonl"
    with open(filename, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')

if __name__ == "__main__":
    print("开始代码生成实验...")
    results = run_code_generation()
    print(f"\n实验完成！共生成 {len(results)} 个代码样本")