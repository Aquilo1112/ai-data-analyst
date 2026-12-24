
import os

from dotenv import load_dotenv
from openai import OpenAI


# 读取项目根目录下的 .env
load_dotenv()


API_KEY = os.getenv("SILICONFLOW_API_KEY")
BASE_URL = os.getenv(
    "SILICONFLOW_BASE_URL",
    "https://api.siliconflow.cn/v1"
)
MODEL = os.getenv(
    "SILICONFLOW_MODEL",
    "Qwen/Qwen3-8B"
)

# Qwen3 系列默认开启隐藏思考链，会让一次解释生成耗时约 90 秒。
# 默认关闭思考链，如需恢复可在 .env 中设置 SILICONFLOW_ENABLE_THINKING=true
ENABLE_THINKING = os.getenv(
    "SILICONFLOW_ENABLE_THINKING",
    "false"
).strip().lower() in ("1", "true", "yes", "on")

REQUEST_TIMEOUT = float(os.getenv("SILICONFLOW_TIMEOUT", "90"))

_client = None


def get_client():
    """
    初始化并复用 SiliconFlow 客户端，避免每次提问重复建连。
    """

    global _client

    if not API_KEY:
        raise ValueError(
            "未找到 SILICONFLOW_API_KEY，请检查 .env 文件"
        )

    if _client is None:
        _client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=REQUEST_TIMEOUT,
        )

    return _client


def chat_completion(
    messages,
    temperature=0.1
):
    """
    调用大模型并返回文本回答。

    messages 示例：
    [
        {"role": "system", "content": "你是一个数据分析助手"},
        {"role": "user", "content": "帮我分析销售额"}
    ]
    """

    try:
        client = get_client()

        kwargs = {
            "model": MODEL,
            "messages": messages,
            "temperature": temperature,
            "timeout": REQUEST_TIMEOUT,
        }

        if not ENABLE_THINKING and "Qwen3" in MODEL:
            kwargs["extra_body"] = {"enable_thinking": False}

        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as first_error:
            # 若当前模型/网关不支持 enable_thinking 参数，自动回退为普通调用
            if "extra_body" in kwargs:
                kwargs.pop("extra_body")
                response = client.chat.completions.create(**kwargs)
            else:
                raise first_error

        content = response.choices[0].message.content

        if not content:
            raise ValueError("模型返回了空内容")

        return content

    except Exception as e:
        raise RuntimeError(
            f"大模型调用失败：{str(e)}"
        ) from e


def chat_completion_stream(
    messages,
    temperature=0.1
):
    """
    流式调用大模型，逐段返回文本。
    用于前端打字机效果，避免长时间空白等待。
    """

    try:
        client = get_client()

        kwargs = {
            "model": MODEL,
            "messages": messages,
            "temperature": temperature,
            "timeout": REQUEST_TIMEOUT,
            "stream": True,
        }

        if not ENABLE_THINKING and "Qwen3" in MODEL:
            kwargs["extra_body"] = {"enable_thinking": False}

        try:
            stream = client.chat.completions.create(**kwargs)
        except Exception as first_error:
            if "extra_body" in kwargs:
                kwargs.pop("extra_body")
                stream = client.chat.completions.create(**kwargs)
            else:
                raise first_error

        for chunk in stream:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta

            if delta and delta.content:
                yield delta.content

    except Exception as e:
        raise RuntimeError(
            f"大模型调用失败：{str(e)}"
        ) from e
