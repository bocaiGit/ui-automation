from typing import Dict, Any, Optional, Type
import os

from autogen_core import BaseAgent

from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_core.models import ModelFamily

class ModelFactory:
    @staticmethod
    def get_model_client(model_name: str = "UI-TARS"):
        """
        工厂方法，根据模型名称获取模型客户端。
        """
        # 配置可以从环境变量或配置文件加载
        # 这里暂时按要求硬编码密钥，但理想情况下应使用环境变量
        api_key = os.getenv("MODEL_API_KEY", "your_default_api_key")
        base_url = os.getenv("MODEL_BASE_URL", "https://api.qnaigc.com/v1")

        if model_name == "UI-TARS":
            return OpenAIChatCompletionClient(
                model="doubao-1-5-ui-tars-250428",
                base_url='https://ark.cn-beijing.volces.com/api/v3',
                api_key='',
                model_info={
                    "vision": True,
                    "function_calling": True, # 是否支持函数调用
                    "json_output": True, # 是否返回结构化的 json数据
                    "family":ModelFamily.UNKNOWN,
                    "structured_output": True, # 是否返回结构化的数据
                }
            )
        elif model_name == "gemini":
             return OpenAIChatCompletionClient(
                 model="gemini-3-pro-preview-c",
                 # api_key="sk-...", # Optional if you have an OPENAI_API_KEY environment variable set.
                 base_url=" https://liu-api.fun/v1",
                 api_key="",
                 model_info={
                     "vision": False,
                     "function_calling": True, # 是否支持函数调用
                     "json_output": True, # 是否返回结构化的 json数据
                     "family":ModelFamily.UNKNOWN,
                     "structured_output": True, # 是否返回结构化的数据
                 }
            )
        elif model_name == "deepseek":
            return OpenAIChatCompletionClient(
                model="deepseek-reasoner",
                api_key="", # Optional if you have an OPENAI_API_KEY environment variable set.
                base_url="https://api.deepseek.com/v1",
                model_info={
                    # vision: 是否支持视觉处理（图像识别等）
                    "vision": False,
                    # function_calling: 是否支持函数调用
                    "function_calling": True,
                    # json_output: 是否支持JSON格式输出
                    "json_output": True,
                    # family: 模型家族类型
                    "family": ModelFamily.UNKNOWN,
                    # structured_output: 是否支持结构化输出
                    "structured_output": True,
                    # multiple_system_messages: 是否支持多个系统消息
                    "multiple_system_messages": True,
                }
            )



