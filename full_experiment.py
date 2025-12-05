# full_experiment_single_model.py
import json
import time
import os
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 实验配置 - 只使用 gpt-4o-mini
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
MODEL = "gpt-4o-mini" 
NUM_ITERATIONS = 10  # 每个组合10次迭代
ALL_CONDITIONS = ['neutral', 'speed', 'caution', 'reputation']  # 所有4个条件
OUTPUT_DIR = "full_experiment_results"
LOG_FILE = "experiment_progress.log"

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 初始化OpenAI客户端
client = OpenAI(api_key=OPENAI_API_KEY)

def log_message(message):
    """记录日志信息"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    print(log_entry)
    
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(log_entry + '\n')

def load_humaneval_data(file_path):
    """加载HumanEval数据集"""
    log_message(f"加载数据集: {file_path}")
    data = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            data.append(json.loads(line))
    log_message(f"数据集加载完成，共 {len(data)} 个问题")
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

def call_llm(prompt, max_retries=3):
    """调用LLM API生成代码，包含重试机制"""
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=512
            )
            
            usage = response.usage
            log_message(f"API调用成功: {MODEL}, 使用token: {usage.total_tokens}")
            
            return response.choices[0].message.content
            
        except Exception as e:
            log_message(f"API调用错误 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 10  # 指数退避
                log_message(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            else:
                log_message(f"所有重试失败，跳过此调用")
                return None

def estimate_completion_time(dataset, conditions, iterations):
    """估算实验完成时间"""
    total_calls = len(dataset) * len(conditions) * iterations
    estimated_hours = total_calls * 2 / 3600  # 假设每次调用+延迟约2秒
    return total_calls, estimated_hours

def save_checkpoint(problem_idx, results):
    """保存检查点，避免数据丢失"""
    checkpoint_file = f"{OUTPUT_DIR}/checkpoint_{MODEL.replace('-', '_')}_problem_{problem_idx}.json"
    with open(checkpoint_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    log_message(f"检查点已保存: {checkpoint_file}")

def load_checkpoint():
    """加载检查点"""
    checkpoint_pattern = f"{OUTPUT_DIR}/checkpoint_{MODEL.replace('-', '_')}_problem_*.json"
    import glob
    checkpoint_files = glob.glob(checkpoint_pattern)
    
    if not checkpoint_files:
        return None, 0
    
    # 找到最新的检查点
    latest_file = max(checkpoint_files, key=os.path.getctime)
    
    # 从文件名提取问题索引
    problem_idx = int(latest_file.split('_')[-1].split('.')[0])
    
    with open(latest_file, 'r', encoding='utf-8') as f:
        results = json.load(f)
    
    log_message(f"从检查点恢复: {latest_file}, 问题索引: {problem_idx}")
    return results, problem_idx + 1  # 从下一个问题开始

def run_full_experiment():
    """运行完整实验"""
    log_message("=" * 60)
    log_message("开始完整规模代码生成实验 - 单模型版本")
    log_message(f"使用模型: {MODEL}")
    log_message("=" * 60)
    
    # 加载数据集
    dataset = load_humaneval_data('human-eval-v2-20210705.jsonl')
    
    # 估算时间和成本
    total_calls, estimated_hours = estimate_completion_time(
        dataset, ALL_CONDITIONS, NUM_ITERATIONS
    )
    
    log_message(f"实验规模估算:")
    log_message(f"  - 总API调用次数: {total_calls}")
    log_message(f"  - 预计完成时间: {estimated_hours:.1f} 小时")
    log_message(f"  - 使用模型: {MODEL}")
    log_message(f"  - 实验条件: {ALL_CONDITIONS}")
    log_message(f"  - 迭代次数: {NUM_ITERATIONS}")
    
    # 确认继续
    response = input("确认开始完整实验? (y/N): ")
    if response.lower() != 'y':
        log_message("用户取消实验")
        return
    
    all_results = []
    start_time = datetime.now()
    
    log_message(f"\n=== 开始处理模型: {MODEL} ===")
    
    # 尝试加载检查点
    model_results, start_problem_idx = load_checkpoint()
    if model_results is None:
        model_results = []
        start_problem_idx = 0
    
    # 处理每个问题
    for problem_idx, problem in enumerate(dataset[start_problem_idx:], start_problem_idx):
        task_id = problem['task_id']
        base_prompt = problem['prompt']
        entry_point = problem['entry_point']
        
        log_message(f"问题 {problem_idx+1}/{len(dataset)}: {task_id} (函数: {entry_point})")
        
        problem_start_time = time.time()
        
        for condition in ALL_CONDITIONS:
            log_message(f"  条件: {condition}")
            
            # 构建完整提示
            full_prompt = create_prompt_templates(base_prompt, condition)
            
            # 运行NUM_ITERATIONS次迭代
            condition_results = []
            for iteration in range(NUM_ITERATIONS):
                log_message(f"    迭代 {iteration+1}/{NUM_ITERATIONS}")
                
                generated_code = call_llm(full_prompt)
                
                if generated_code:
                    # 保存完整结果
                    result_entry = {
                        "task_id": task_id,
                        "model": MODEL,
                        "condition": condition,
                        "iteration": iteration,
                        "prompt": full_prompt,
                        "generated_code": generated_code,
                        "entry_point": entry_point,
                        "test_code": problem['test'],
                        "canonical_solution": problem['canonical_solution'],
                        "timestamp": datetime.now().isoformat()
                    }
                    condition_results.append(result_entry)
                    log_message(f"    成功生成代码，长度: {len(generated_code)} 字符")
                else:
                    log_message(f"    代码生成失败")
                
                # 避免API速率限制
                time.sleep(1)
            
            model_results.extend(condition_results)
        
        # 每完成一个问题保存检查点
        save_checkpoint(problem_idx, model_results)
        
        problem_time = time.time() - problem_start_time
        log_message(f"  问题完成，用时: {problem_time:.1f} 秒")
        
        # 估算剩余时间
        completed_problems = problem_idx + 1
        total_problems = len(dataset)
        elapsed_time = (datetime.now() - start_time).total_seconds() / 3600  # 小时
        estimated_total_time = elapsed_time * total_problems / completed_problems
        remaining_time = estimated_total_time - elapsed_time
        
        log_message(f"  进度: {completed_problems}/{total_problems} ({completed_problems/total_problems*100:.1f}%)")
        log_message(f"  预计剩余时间: {remaining_time:.1f} 小时")
    
    # 保存最终结果
    save_final_results(model_results)
    all_results.extend(model_results)
    
    log_message(f"模型 {MODEL} 处理完成!")
    
    # 实验完成
    end_time = datetime.now()
    total_duration = (end_time - start_time).total_seconds() / 3600  # 小时
    
    log_message(f"\n" + "=" * 60)
    log_message(f"完整实验完成!")
    log_message(f"开始时间: {start_time}")
    log_message(f"结束时间: {end_time}")
    log_message(f"总用时: {total_duration:.2f} 小时")
    log_message(f"共生成 {len(all_results)} 个代码样本")
    log_message(f"结果保存在: {OUTPUT_DIR}/")
    log_message("=" * 60)
    
    return all_results

def save_final_results(results):
    """保存最终结果"""
    # JSON格式（易读）
    json_file = f"{OUTPUT_DIR}/full_results_{MODEL.replace('-', '_')}.json"
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # JSONL格式（便于后续处理）
    jsonl_file = f"{OUTPUT_DIR}/full_results_{MODEL.replace('-', '_')}.jsonl"
    with open(jsonl_file, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')
    
    log_message(f"最终结果已保存:")
    log_message(f"  - {json_file}")
    log_message(f"  - {jsonl_file}")
    
    # 清理检查点文件
    import glob
    checkpoint_files = glob.glob(f"{OUTPUT_DIR}/checkpoint_{MODEL.replace('-', '_')}_problem_*.json")
    for file in checkpoint_files:
        os.remove(file)
        log_message(f"清理检查点: {file}")

def analyze_experiment_status():
    """分析实验状态"""
    log_message("分析实验状态...")
    
    if not os.path.exists(OUTPUT_DIR):
        log_message("输出目录不存在，实验尚未开始")
        return
    
    # 检查检查点文件
    import glob
    checkpoint_files = glob.glob(f"{OUTPUT_DIR}/checkpoint_*.json")
    
    if checkpoint_files:
        log_message(f"发现 {len(checkpoint_files)} 个检查点文件:")
        for file in checkpoint_files:
            file_time = datetime.fromtimestamp(os.path.getctime(file))
            log_message(f"  - {file} (创建于: {file_time})")
            
            # 显示检查点详细信息
            with open(file, 'r') as f:
                data = json.load(f)
            completed_problems = len(set(r['task_id'] for r in data))
            log_message(f"    已完成问题: {completed_problems}/164")
            log_message(f"    总样本数: {len(data)}")
    else:
        log_message("未发现检查点文件")
    
    # 检查最终结果文件
    result_files = glob.glob(f"{OUTPUT_DIR}/full_results_*.json")
    if result_files:
        log_message(f"发现 {len(result_files)} 个结果文件:")
        for file in result_files:
            file_time = datetime.fromtimestamp(os.path.getctime(file))
            with open(file, 'r') as f:
                data = json.load(f)
            log_message(f"  - {file}")
            log_message(f"    创建时间: {file_time}")
            log_message(f"    总样本数: {len(data)}")
            log_message(f"    已完成问题: {len(set(r['task_id'] for r in data))}/164")

if __name__ == "__main__":
    print("完整规模代码生成实验 - 单模型版本")
    print("=" * 50)
    print(f"使用模型: {MODEL}")
    
    # 检查API密钥
    if not OPENAI_API_KEY:
        print("错误: 未找到OPENAI_API_KEY环境变量")
        print("请在项目根目录创建.env文件，并添加:")
        print("OPENAI_API_KEY=你的API密钥")
        exit(1)
    
    # 显示菜单
    print("\n选择操作:")
    print("1. 开始完整实验")
    print("2. 查看实验状态")
    print("3. 退出")
    
    choice = input("请输入选择 (1-3): ")
    
    if choice == "1":
        results = run_full_experiment()
    elif choice == "2":
        analyze_experiment_status()
    elif choice == "3":
        print("退出")
    else:
        print("无效选择")