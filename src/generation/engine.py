import json   #用于将生成结果序列化为 JSON 格式
import os   #处理文件路径和目录
import argparse    #解析命令行参数（如选择模型、输出文件等）
from tqdm import tqdm    #显示进度条
from src.data.loader import load_humaneval   #从/src/data/loader.py加载 HumanEval 数据集
from src.data.prompts import PromptCondition, apply_condition    #从/src/data/prompts.py函数：定义和施加 4 种提示词条件
from src.generation.models import get_model  #从/src/generation/models.py导入获取模型的函数：提供者（如 OpenAI、Anthropic）初始化对应的模型接口

#根据传入的 provider（如 "openai"）以及 model_name（如 "gpt-3.5-turbo"）初始化对应的 API 客户端。
def run_generation(provider: str, model_name: str, output_file: str, iterations: int = 10, limit: int = None):
    """
    Runs the generation pipeline.
    """
    print(f"Initializing {provider} model: {model_name}")
    #根据传入的 provider（如 "openai"）以及 model_name（如 "gpt-3.5-turbo"）初始化对应的 API 客户端。
    model = get_model(provider, model_name)
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    print("Loading HumanEval...")
    
    # 加载 HumanEval 数据集，load_humaneval()函数来自/src/data/loader.py
    problems = list(load_humaneval())
    if limit:
        problems = problems[:limit]
        print(f"Limiting to first {limit} tasks.")
    
    with open(output_file, "a") as f:
        for problem in tqdm(problems, desc="Generating"):
            task_id = problem["task_id"]
            original_prompt = problem["prompt"]
            
            #生成循环（核心逻辑），PromptConditon是枚举类，来自/src/data/prompts.py
            for condition in PromptCondition:
                #apply_condition函数来自/src/data/prompts.py，应用不同的提示词条件
                final_prompt = apply_condition(original_prompt, condition)
                
                #批量生成样本
                #使用模型生成 iterations（默认为 10）个不同的代码补全，temperature=0.7 表示一定的随机性，以获取多样化的生成结果
                completions = model.generate(final_prompt, n=iterations, temperature=0.7)
                
                #保存结果到jsonl文件
                for i, code in enumerate(completions):
                    result = {
                        "task_id": task_id,
                        "condition": condition.value,
                        "iteration": i,
                        "prompt": final_prompt,
                        "completion": code,
                        "model": model_name,
                        "canonical_solution": problem["canonical_solution"],
                        "entry_point": problem["entry_point"]
                    }
                    f.write(json.dumps(result) + "\n")
                    f.flush()

if __name__ == "__main__":
    #解析命令行参数,--provider：选择 API 提供商。

    #--model：具体模型名称（如 gpt-3.5-turbo）。

    #--output：输出文件路径。

    #--iterations：每个条件生成多少个样本（默认 10）。

    #--limit：仅处理前 N 个任务（用于快速测试）。
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", type=str, required=True, choices=["openai", "anthropic", "google"])
    parser.add_argument("--model", type=str, required=True)
    parser.add_argument("--output", type=str, default="data/results.jsonl")
    parser.add_argument("--iterations", type=int, default=10)
    parser.add_argument("--limit", type=int, default=None, help="Limit the number of tasks for testing")
    
    args = parser.parse_args()
    run_generation(args.provider, args.model, args.output, args.iterations, args.limit)
  
  
""" 
主函数运行示例：(命令行输入，假设在虚拟环境venv中运行)
./venv/bin/python -m src.generation.engine \
  --provider openai \
  --model gpt-3.5-turbo \
  --output data/results_gpt35.jsonl
  
使用 OpenAI 的 GPT-3.5-Turbo 模型。

对 HumanEval 的 164 个任务，每个任务的 4 种条件各生成 10 个样本。

总共生成：164 tasks × 4 conditions × 10 iterations = 6560 个代码样本。

结果保存到 data/results_gpt35.jsonl。

"""
