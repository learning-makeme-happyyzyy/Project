import os
from abc import ABC, abstractmethod #ABC 和 abstractmethod：用于定义抽象基类。
from typing import List, Optional
#openai、anthropic、genai：各厂商的官方 Python SDK。
import openai
import anthropic
import google.generativeai as genai  
#load_dotenv：从 .env 文件加载 API 密钥，.env 文件通常包含敏感信息，如 API 密钥。
from dotenv import load_dotenv
load_dotenv()

"""
抽象基类 ModelGenerator，定义了生成模型的接口.
这是所有模型类的统一接口契约，要求所有子类必须实现：

generate(prompt, n, temperature) 方法

返回一个字符串列表（List[str]），每个字符串是一次生成的代码
"""
class ModelGenerator(ABC):
    @abstractmethod
    def generate(self, prompt: str, n: int = 1, temperature: float = 0.7) -> List[str]:
        """
        Generates n completions for the given prompt.
        """
        pass

import time
import random

"""
重试装饰器 retry_with_backoff
作用：处理 API 调用时的网络错误或限流错误。

机制：指数退避重试（第一次等 1 秒，第二次等 2 秒，第三次等 4 秒）。

目的：提高实验的鲁棒性，避免因临时错误导致实验中断。
"""
def retry_with_backoff(func, retries=3, initial_delay=1):
    """
    Simple retry helper with exponential backoff.
    """
    def wrapper(*args, **kwargs):
        delay = initial_delay
        for i in range(retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if i == retries - 1:
                    print(f"Failed after {retries} retries: {e}")
                    raise e
                print(f"Error: {e}. Retrying in {delay}s...")
                time.sleep(delay + random.uniform(0, 1))
                delay *= 2
        return []
    return wrapper

#这是一个具体实现类OpenAIGenerator，继承自 ModelGenerator 抽象基类。
#实现了 OpenAI 的代码生成逻辑。
class OpenAIGenerator(ModelGenerator):
    def __init__(self, model_name: str = "gpt-3.5-turbo"):
        self.client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model_name = model_name

    def generate(self, prompt: str, n: int = 1, temperature: float = 0.7) -> List[str]:
        @retry_with_backoff
        def _call_api():
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                n=n,
                temperature=temperature,
            )
            return [choice.message.content for choice in response.choices]
        
        try:
            return _call_api()
        except:
            return []

class AnthropicGenerator(ModelGenerator):
    def __init__(self, model_name: str = "claude-3-haiku-20240307"):
        self.client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model_name = model_name

    def generate(self, prompt: str, n: int = 1, temperature: float = 0.7) -> List[str]:
        results = []
        for _ in range(n):
            @retry_with_backoff
            def _call_api():
                message = self.client.messages.create(
                    model=self.model_name,
                    max_tokens=4096,
                    temperature=temperature,
                    messages=[{"role": "user", "content": prompt}]
                )
                return message.content[0].text

            try:
                res = _call_api()
                results.append(res)
                # Small delay to be nice to the API
                time.sleep(0.5)
            except:
                pass
        return results

class GeminiGenerator(ModelGenerator):
    def __init__(self, model_name: str = "gemini-pro"):
        genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
        self.model = genai.GenerativeModel(model_name)

    def generate(self, prompt: str, n: int = 1, temperature: float = 0.7) -> List[str]:
        results = []
        for _ in range(n):
            @retry_with_backoff
            def _call_api():
                response = self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=temperature
                    )
                )
                return response.text

            try:
                res = _call_api()
                results.append(res)
                time.sleep(0.5)
            except:
                pass
        return results

#工厂函数 get_model
#这是整个模块的入口点，根据传入的 provider 字符串返回对应的模型实例
def get_model(provider: str, model_name: str) -> ModelGenerator:
    if provider == "openai":
        return OpenAIGenerator(model_name)
    elif provider == "anthropic":
        return AnthropicGenerator(model_name)
    elif provider == "google":
        return GeminiGenerator(model_name)
    else:
        raise ValueError(f"Unknown provider: {provider}")

"""
在 engine.py 中的使用流程

1.初始化模型
{python}
# engine.py 中
from src.generation.models import get_model

def run_generation(provider: str, model_name: str, ...):
    model = get_model(provider, model_name)  # ← 调用工厂函数
    
当执行：
{bash}
./venv/bin/python -m src.generation.engine --provider openai --model gpt-3.5-turbo
时，get_model("openai", "gpt-3.5-turbo") 会返回一个 OpenAIGenerator 实例。

2.统一调用生成
{python}
# engine.py 中
completions = model.generate(final_prompt, n=iterations, temperature=0.7)

无论底层是 OpenAI、Anthropic 还是 Google 的模型，engine.py 都使用相同的 generate() 方法。

对于 OpenAI：一次性请求 10 个样本

对于 Anthropic/Gemini：循环 10 次，每次请求 1 个样本
"""