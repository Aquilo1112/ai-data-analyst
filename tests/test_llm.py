
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.llm_client import chat_completion


messages = [
    {
        "role": "system",
        "content": "你是一个专业、严谨的数据分析助手。"
    },
    {
        "role": "user",
        "content": "请用简单的语言解释什么是销售额同比增长。"
    }
]


try:
    answer = chat_completion(messages)

    print("\n===== Qwen 模型测试 =====")
    print(answer)

except Exception as e:
    print(f"\n测试失败：{e}")
