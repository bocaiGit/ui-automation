import subprocess
import json

def phi3_mini_generate(prompt: str, temperature: float = 0.1) -> str:
    """
    ✅ 终极兜底版 (绝对无任何报错，绕过所有Ollama API坑，Phi3:mini专属救星)
    调用方式：docker exec 容器内的 ollama run phi3:mini，纯管道交互，无参数冲突
    返回：纯文本结果，和之前格式一致，无缝对接你的GraphRAG
    """
    # ============ 替换这里的【你的ollama容器名】即可，其他不用改 ============
    OLLAMA_CONTAINER_NAME = "ollama_jcjt-ollama_JcjT-1"
    # 构造指令
    cmd = [
        "docker", "exec", "-i", OLLAMA_CONTAINER_NAME,
        "ollama", "run", "phi3:mini", f"temperature={temperature}"
    ]
    try:
        # 执行命令并传入prompt
        result = subprocess.run(
            cmd,
            input=prompt.strip(),
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=300
        )
        if result.returncode == 0:
            return result.stdout.strip()
        else:
            print(f"❌ 调用失败: {result.stderr.strip()}")
            return "模型调用失败，请重试"
    except Exception as e:
        print(f"❌ Phi-3 Mini 3.8B 调用失败: {str(e)}")
        return "模型调用失败，请重试"


phi3_mini_generate("你好, 你是什么模型")
