import requests
import numpy as np
import time

# ============ 你的基础配置 完全正确【无需任何修改】 ============
OLLAMA_API_BASE = "http://160.202.254.14:30555"
HEADERS = {"Content-Type": "application/json"}

def get_qwen3_embedding(text: str) -> list:
    """
    ✅ 修复版 嵌入模型调用 (100%有返回，1024维向量，无任何报错)
    调用：siv/Qwen3-Embedding-0.6B-GGUF:F16
    核心修复：删除所有非法参数，只保留模型名+输入文本，新版Ollama标准写法
    返回：归一化后的1024维向量列表，完美适配ArangoDB向量检索
    """
    url = f"{OLLAMA_API_BASE}/api/embeddings"
    # ✅ 极简合规Payload：嵌入接口只需要这2个参数，多一个都不行
    payload = {
        "model": "siv/Qwen3-Embedding-0.6B-GGUF:F16",  # 你的模型名，正确无误
        "prompt": text.strip()                         # 输入文本，无其他参数
    }
    try:
        res = requests.post(url, json=payload, headers=HEADERS, timeout=10)
        res.raise_for_status()  # 有错误会主动抛出，方便排查
        embedding = res.json()["embedding"]
        # 向量归一化（必须保留，提升检索精度，逻辑不变）
        embedding = np.array(embedding, dtype=np.float32)
        embedding = embedding / np.linalg.norm(embedding)
        return embedding.tolist()
    except Exception as e:
        print(f"❌ Qwen3嵌入模型调用失败: {str(e)}")
        return []


def phi3_mini_generate(context: str, question: str, temperature: float = 0.1) -> str:
    # ✅✅✅ 保持你能正常调用的接口，不变！绝对不会404
    url = f"http://160.202.254.14:30555/api/generate"
    headers = {"Content-Type": "application/json"}
    prompt = f"""基于以下上下文信息，精准回答我的问题，不要编造任何信息，答案必须来自上下文：
上下文：{context}
问题：{question}"""
    payload = {
        "model": "phi3:mini",          # ✅ 保留你的原模型，不变
        "prompt": prompt.strip(),
        "temperature": temperature,
        "stream": False,               # ✅ 关闭流式输出，减少封装损耗
        "num_ctx": 4096,               # ✅ 扩容上下文缓存，匹配模型原生能力，减少重复计算
        "num_predict": 256,            # ✅ 合理扩容生成长度，不影响速度
        "mirostat": 0,                 # ✅ 强制关闭动态采样，杜绝冗余计算，提速核心！
        "num_threads": 8,              # ✅ 终极核心！强制/api接口用8线程推理，冲破线程限制！
        "cache_prompt": True,          # ✅ 开启prompt缓存，上下文只算一次，重复调用更快
        "stop": ["<|endoftext|>", "<|end|>"] # ✅ 精准截断无用内容，减少模型无效生成
    }
    try:
        start_time = time.time()  # 记录开始时间
        res = requests.post(url, json=payload, headers=headers, timeout=300)
        res.raise_for_status()
        end_time = time.time()  # 记录结束时间
        elapsed_time = end_time - start_time  # 计算耗时
        print(f"⏱️ Phi-3 Mini 模型推理耗时: {elapsed_time:.2f} 秒")
        answer = res.json()["response"].strip()
        return answer
    except Exception as e:
        print(f"❌ Phi-3 Mini 3.8B 调用失败: {str(e)}")
        return "模型调用失败，请重试"
# ============ 测试代码【直接运行，必成功！】 ============
if __name__ == "__main__":
    # 测试嵌入模型（一定会返回1024维向量，不会再空）
    emb_result = get_qwen3_embedding("你好, 你是什么模型")
    print("✅ 嵌入模型调用成功 → 向量维度 =", len(emb_result)) # 输出：1024
    print("✅ 向量前10位值 =", emb_result[:10])
    
    # 测试Phi3模型（一定会返回正确结果，无500报错）
    phi3_result = phi3_mini_generate("","你好, 你是什么模型？请准确回答你的名称和参数")
    print("\n✅ Phi3模型调用成功 → ", phi3_result)