# -*- coding: utf-8 -*-
import ollama
from pymilvus import MilvusClient, DataType

# ====================== 你的环境配置（只需要修改这里的【服务器IP】即可，其他全部默认） ======================
SERVER_IP = "160.202.254.14"  # 替换成你的服务器公网IP/内网IP
OLLAMA_URL = f"http://{SERVER_IP}:30555"
EMBEDDING_MODEL = "siv/Qwen3-Embedding-0.6B-GGUF:F16"
MILVUS_URL = f"tcp://{SERVER_IP}:30556"
VECTOR_DIM = 1024  # 模型固定输出1024维向量，严禁修改！
COLLECTION_NAME = "text_vector_db"  # Milvus的表名，可自定义

# ====================== 1. 初始化连接配置 ======================
# 配置Ollama客户端，连接你的本地Ollama服务
ollama_client = ollama.Client(host=OLLAMA_URL)

# 配置Milvus客户端，连接你的Milvus服务（无账号密码，直接连接）
milvus_client = MilvusClient(uri=MILVUS_URL)

# ====================== 2. 定义核心函数：调用Ollama生成向量 ======================
def get_embedding(text: str) -> list[float]:
    """
    调用你的嵌入模型，生成文本的向量
    :param text: 输入的中文文本/句子/段落
    :return: 1024维的向量数组（float类型，可直接写入Milvus）
    """
    # 调用ollama嵌入模型，官方标准写法，无任何封装，稳定可靠
    response = ollama_client.embeddings(
        model=EMBEDDING_MODEL,
        prompt=text
    )
    # 返回纯向量数组，这是我们需要的核心数据
    return response["embedding"]

# ====================== 3. 创建Milvus向量表（如果表不存在） ======================
def create_milvus_collection():
    """创建向量表，表结构：主键ID + 文本内容 + 1024维向量"""
    if not milvus_client.has_collection(collection_name=COLLECTION_NAME):
        # 创建表的核心配置，维度必须是1024，和模型匹配
        milvus_client.create_collection(
            collection_name=COLLECTION_NAME,
            dimension=VECTOR_DIM,
            auto_id=False,  # 手动指定ID，方便管理
            primary_field_name="id",  # 主键字段
            primary_field_type=DataType.INT64,  # 主键类型
            vector_field_name="text_vector",  # 向量字段名
            metric_type="L2",  # 相似度计算方式：L2(欧氏距离)，适合绝大多数场景
            index_type="IVF_FLAT"  # 索引类型，新手首选，稳定无错，检索速度快
        )
        print(f"✅ 成功创建Milvus向量表: {COLLECTION_NAME}")
    else:
        print(f"ℹ️ Milvus向量表 {COLLECTION_NAME} 已存在，无需重新创建")

# ====================== 4. 批量插入文本+向量到Milvus ======================
def insert_text_to_milvus(text_list: list, id_list: list):
    """
    批量插入数据
    :param text_list: 待插入的文本列表，例如：["文本1", "文本2", "文本3"]
    :param id_list: 对应文本的唯一ID列表，例如：[1,2,3]
    """
    # 批量生成向量
    vectors = [get_embedding(text) for text in text_list]
    # 构造插入的数据格式
    data = [
        {"id": id_list[i], "text_content": text_list[i], "text_vector": vectors[i]}
        for i in range(len(text_list))
    ]
    # 插入到Milvus
    milvus_client.insert(collection_name=COLLECTION_NAME, data=data)
    print(f"✅ 成功插入 {len(text_list)} 条文本数据到Milvus")

# ====================== 5. 核心功能：向量相似度检索（最常用） ======================
def search_similar_text(query_text: str, top_k: int = 5):
    """
    根据输入文本，检索Milvus中最相似的文本
    :param query_text: 检索的文本（例如："什么是向量数据库？"）
    :param top_k: 返回最相似的前N条结果
    :return: 相似度排序的结果列表
    """
    # 生成检索文本的向量
    query_vector = get_embedding(query_text)
    # 执行向量检索
    results = milvus_client.search(
        collection_name=COLLECTION_NAME,
        data=[query_vector],
        limit=top_k,
        output_fields=["text_content"],  # 返回文本内容字段
    )
    # 格式化输出结果
    print(f"\n🔍 检索文本: {query_text}")
    print(f"📊 最相似的 {top_k} 条结果（相似度由高到低）:")
    for idx, res in enumerate(results[0]):
        # 相似度得分：L2距离越小，相似度越高
        similarity_score = 1 / (1 + res["distance"])
        print(f"{idx+1}. 文本内容: {res['entity']['text_content']} | 相似度: {similarity_score:.4f} | 数据ID: {res['id']}")
    return results

# ====================== 主函数：执行全链路测试 ======================
if __name__ == "__main__":
    # 1. 创建向量表
    create_milvus_collection()

    # 2. 准备测试文本（可替换成你自己的业务文本/知识库内容）
    test_texts = [
        "向量数据库Milvus是一款开源的高性能向量检索引擎，专门用于存储和检索向量数据",
        "Ollama是一个轻量级的大模型部署工具，可以快速运行各种LLM和嵌入模型",
        "嵌入模型的作用是将文本转换成数值向量，方便进行相似度计算",
        "RAG检索增强生成是将向量检索和大模型结合的AI应用架构",
        "Python是开发AI应用的主流编程语言，拥有丰富的第三方库支持"
    ]
    test_ids = [1, 2, 3, 4, 5]  # 对应文本的唯一ID

    # 3. 插入文本+向量到Milvus
    insert_text_to_milvus(test_texts, test_ids)

    # 4. 执行向量相似度检索（核心测试）
    search_query = "什么是Milvus向量数据库？"  # 检索的问题
    search_similar_text(search_query, top_k=3)

    # ====================== 附赠：常用运维操作（按需取消注释使用） ======================
    # # 删除Milvus表（测试完成后清理数据用）
    # milvus_client.drop_collection(collection_name=COLLECTION_NAME)
    # print(f"✅ 已删除向量表: {COLLECTION_NAME}")

    # # 查看表中的数据总量
    # count = milvus_client.count_collection(collection_name=COLLECTION_NAME)
    # print(f"ℹ️ 表中共有 {count} 条数据")