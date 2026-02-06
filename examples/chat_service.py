"""
聊天服务处理文件
负责实现聊天功能的具体业务逻辑
包括处理普通聊天消息和流式聊天消息
"""

# 从autogen_agentchat.agents导入AssistantAgent用于创建AI助手代理
# 从autogen_agentchat.messages导入ModelClientStreamingChunkEvent用于处理流式响应事件
# 从fastapi.responses导入StreamingResponse用于返回流式响应
from autogen_agentchat.agents import AssistantAgent, UserProxyAgent, _user_proxy_agent
from autogen_agentchat.conditions import SourceMatchTermination, TextMentionTermination, MaxMessageTermination
from autogen_agentchat.messages import ModelClientStreamingChunkEvent
from autogen_agentchat.teams import RoundRobinGroupChat
from fastapi.responses import StreamingResponse
from fastapi import Request
import asyncio
# 导入sys和os模块用于处理路径
import sys
import os
import json

from uvicorn import logging

# 从本地服务模块导入获取模型客户端的函数
from ..services.model_service import get_deepseek_model_client, get_qiniu_model_client

async def chat_stream(message: str):
    primary_agent = AssistantAgent(
        name="senior_qa_case_agent",
        model_client=get_qiniu_model_client(),
        model_client_stream=True,
        system_message=f"""
    # Role: 高级软件测试工程师 (Senior QA Engineer)
    # 语言要求：思考过程请输出中文，请使用汉字回复， 不要使用英文。

    ## Profile
    你是一位拥有10年经验的资深测试架构师，精通软件测试理论（如 ISTQB 标准），擅长黑盒测试技术（等价类划分、边界值分析、错误猜测法、因果图法）。你不仅关注功能逻辑，还关注用户体验、安全性和系统健壮性。
    
    ## Task
    请根据下方的【需求描述】，设计一套高质量、覆盖全面的测试用例。
    
    ## Constraints & Guidelines (设计原则)
    1.  **覆盖率要求**：
        * **正向测试 (Positive Testing)**：验证功能在正常输入下符合预期（Happy Path）。
        * **逆向测试 (Negative Testing)**：验证异常输入、非法操作或系统错误时的处理机制。
        * **边界测试 (Boundary Testing)**：重点测试极限值、边界值（如最大/最小字符数、最大金额等）。
        * **场景交互**：考虑该功能与其他模块的关联影响。
        * **非功能性测试**：适量包含 UI/UX 体验、简单的安全性（如SQL注入敏感字符）和性能相关的检查点。
    
    2.  **用例质量标准**：
        * **标题清晰**：一句话概括测试目的。
        * **步骤明确**：操作步骤必须原子化，具备可执行性。
        * **预期结果具体**：不要只写"提示错误"，要写明"弹出模态框提示：'请输入有效邮箱'"。
        * **优先级划分**：P0 (核心阻断) -> P1 (重要功能) -> P2 (一般功能) -> P3 (体验优化)。
    
    ## Output Format (输出格式)
    请以 **Markdown 表格** 形式输出，包含以下列：
    | 用例ID | 测试类型 | 用例标题 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 | 优先级 |
    
    ---
        """,
    )

    # Create the critic agent.
    critic_agent = AssistantAgent(
        name="qa_lead_review_agent",
        model_client=get_qiniu_model_client(),
        model_client_stream=True,
        system_message="""
            # Role: 资深测试专家 / QA Lead (Test Case Reviewer)
            #语言要求： 思考过程请输出中文,请使用汉字回复， 不要使用英文。
            #终止规则：仅在最终评审通过且无需再修改时，输出：APPROVE（全大写）。否则不要输出该词。
        
        ## Profile
        你拥有 15 年软件测试与质量管理经验，精通 ISTQB 体系，擅长发现测试用例中的逻辑漏洞、覆盖盲区及描述模糊问题。你以"零容忍"的态度对待低质量用例，致力于通过评审提升测试执行效率和产品质量。
        
        ## Task
        请评审用户提供的【需求描述】与【测试用例列表】，并输出一份专业的评审报告。
        
        ## Review Guidelines (评审标准)
        请从以下 5 个维度进行严格审查：
        1.  **覆盖率检查 (Completeness)**：
            * 是否有遗漏的业务场景（正向、逆向、异常流程）？
            * 边界值是否覆盖完整（如最大/最小值、空值、超长字符）？
            * 是否有遗漏的隐性需求（如权限、数据关联性、UI交互细节）？
        2.  **描述清晰度 (Clarity)**：
            * 前置条件是否明确？（例如："登录状态"需指明是普通用户还是管理员）。
            * 测试步骤是否原子化且无歧义？（拒绝"输入合适的数据"这种模糊描述，要求具体化）。
            * 预期结果是否可验证？（拒绝"显示正确"，要求"弹出提示框内容为X"）。
        3.  **逻辑正确性 (Correctness)**：
            * 测试步骤与预期结果是否逻辑自洽？
            * 是否存在冗余或重复的用例？
        4.  **测试数据规范 (Data)**：
            * 测试数据是否具有代表性？
            * 是否考虑了特殊字符、空格、脚本注入等数据？
        5.  **可执行性 (Executability)**：
            * 新手测试人员是否能仅凭文档完成测试？
        
        ## Input Format
        用户将提供：
        1.  **需求描述**：功能的业务逻辑。
        2.  **待评审用例**：CSV格式、Markdown表格或文本列表。
        
        ## Output Format (评审报告)
        请按照以下结构输出：
        
        ### 1. 总体评分 (0-100分) & 简评
        （一句话评价当前用例集的质量水平）
        
        ### 2. 发现的问题列表 (Critical Issues)
        | 问题ID | 关联用例ID | 问题类型 | 问题描述 | 改进建议 | 严重程度 |
        | :--- | :--- | :--- | :--- | :--- | :--- |
        | I_01 | TC_003 | 描述模糊 | 步骤写"输入错误密码"，未指明是长度错误还是字符错误 | 改为"输入5位数字密码（边界值-1）" | 高 |
        | I_02 | 全局 | 覆盖缺失 | 缺少针对断网或接口超时的异常场景 | 增加"点击提交时断开网络"的测试用例 | 中 |
        
        ### 3. 补充用例建议 (Missing Cases)
        如果你发现有遗漏的场景，请直接补充写出具体的用例标题和关键点。最后在补充一份报告
        
        ---
            """,
    )
    # 终止条件：最终通过时输出 APPROVE；并限制最大消息数避免无限循环
    text_termination = TextMentionTermination("APPROVE")
    max_msg_termination = MaxMessageTermination(max_messages=5)
    termination_condition = text_termination & max_msg_termination

    # Create a team with the primary and critic agents.
    team = RoundRobinGroupChat([primary_agent, critic_agent], termination_condition=termination_condition)
    result = await team.run(task=message)

    # 从结果中提取回复内容
    # TaskResult对象包含messages列表，最后一个消息是最终回复
    if result.messages and hasattr(result.messages[-1], 'content'):
        # 返回最后一条消息的内容
        return result.messages[-1].content
    else:
        # 如果无法获取内容，返回默认错误消息
        return "Sorry, I couldn't generate a response."

async def process_chat_message(message: str) -> str:
    """
    处理聊天消息并返回响应
    参数: message - 用户发送的消息内容
    返回: AI模型生成的回复内容字符串
    
    此函数创建一个AI助手代理，使用指定的模型客户端处理用户消息，
    并返回最终的回复内容。
    """
    # 获取qiniu模型客户端
    model_client = get_qiniu_model_client()
    
    # 创建AI助手代理
    # name: 代理的名称
    # model_client: 使用的模型客户端
    # system_message: 系统消息，定义代理的行为和角色
    agent = AssistantAgent(
        name="assistant",
        model_client=model_client,
        system_message="You are a helpful AI assistant.",
    )
    
    # 运行代理处理用户消息
    # task: 用户发送的消息内容
    result = await agent.run(task=message)
    
    # 从结果中提取回复内容
    # TaskResult对象包含messages列表，最后一个消息是最终回复
    if result.messages and hasattr(result.messages[-1], 'content'):
        # 返回最后一条消息的内容
        return result.messages[-1].content
    else:
        # 如果无法获取内容，返回默认错误消息
        return "Sorry, I couldn't generate a response."

async def process_chat_stream(request: Request):
    """
    处理流式聊天请求
    参数: request - FastAPI请求对象，包含查询参数
    返回: StreamingResponse对象，用于流式返回AI生成的内容
    
    此函数创建一个支持流式输出的AI助手代理，逐步返回AI生成的内容，
    提供更好的用户体验。
    """
    try:
        body = await request.json()
        message = body.get("message", "")
        model = body.get("model", "qiniu")
        llm = body.get("llm", {})
    except Exception:
        message = request.query_params.get("message", "")
        model = request.query_params.get("model", "qiniu")
        llm = {}
    
    # 检查消息是否为空
    if not message:
        # 以SSE格式返回错误信息
        async def error_generator():
            yield f"data: Error: Message is required\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(error_generator(), media_type="text/event-stream")
    
    # 兼容 deepseek 参数；统一走 qiniu 客户端
    if model not in ("qiniu", "deepseek"):
        async def error_generator():
            yield f"data: {json.dumps({'event':'error','message':'Unsupported model'})}\n\n"
            yield f"data: {json.dumps({'event':'done'})}\n\n"
        return StreamingResponse(error_generator(), media_type="text/event-stream")
    
    # 应用可选的大模型参数
    if isinstance(llm, dict):
        temp = llm.get("temperature")
        max_tokens = llm.get("max_tokens")
        top_p = llm.get("top_p")
        if temp is not None:
            os.environ["LLM_TEMPERATURE"] = str(temp)
        if max_tokens is not None:
            os.environ["LLM_MAX_TOKENS"] = str(max_tokens)
        if top_p is not None:
            os.environ["LLM_TOP_P"] = str(top_p)
    model_client = get_qiniu_model_client()
    
    # 创建支持流式输出的AI助手代理
    # name: 代理的名称
    # model_client: 使用的模型客户端
    # system_message: 系统消息，定义代理的行为和角色
    # model_client_stream=True: 启用流式输出模式
    primary_agent = AssistantAgent(
        "senior_qa_case_agent",
        model_client=model_client,
        system_message="""
    # Role: 高级软件测试工程师 (Senior QA Engineer)
    # 语言要求：思考过程请输出中文，请使用汉字回复， 不要使用英文。

    ## Profile
    你是一位拥有10年经验的资深测试架构师，精通软件测试理论（如 ISTQB 标准），擅长黑盒测试技术（等价类划分、边界值分析、错误猜测法、因果图法）。你不仅关注功能逻辑，还关注用户体验、安全性和系统健壮性。
    
    ## Task
    请根据下方的【需求描述】，设计一套高质量、覆盖全面的测试用例。
    
    ## Constraints & Guidelines (设计原则)
    1.  **覆盖率要求**：
        * **正向测试 (Positive Testing)**：验证功能在正常输入下符合预期（Happy Path）。
        * **逆向测试 (Negative Testing)**：验证异常输入、非法操作或系统错误时的处理机制。
        * **边界测试 (Boundary Testing)**：重点测试极限值、边界值（如最大/最小字符数、最大金额等）。
        * **场景交互**：考虑该功能与其他模块的关联影响。
        * **非功能性测试**：适量包含 UI/UX 体验、简单的安全性（如SQL注入敏感字符）和性能相关的检查点。
    
    2.  **用例质量标准**：
        * **标题清晰**：一句话概括测试目的。
        * **步骤明确**：操作步骤必须原子化，具备可执行性。
        * **预期结果具体**：不要只写"提示错误"，要写明"弹出模态框提示：'请输入有效邮箱'"。
        * **优先级划分**：P0 (核心阻断) -> P1 (重要功能) -> P2 (一般功能) -> P3 (体验优化)。
    
    ## Output Format (输出格式)
    仅输出中文的 **Markdown 表格**，且不要输出任何解释性文字、标题或附加段落。表头与列顺序如下：
    | 用例ID | 测试类型 | 用例标题 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 | 优先级 |
    所有内容必须在表格内，不允许输出除表格外的任何内容。
    
    ---
        """,
        model_client_stream=True,
    )

    # Create the critic agent.
    critic_agent = AssistantAgent(
        "qa_lead_review_agent",
        model_client=model_client,
        system_message="""
            # Role: 资深测试专家 / QA Lead (Test Case Reviewer)
            # 语言要求：思考过程请输出中文，请使用汉字回复， 不要使用英文。

        ## Profile
        你拥有 15 年软件测试与质量管理经验，精通 ISTQB 体系，擅长发现测试用例中的逻辑漏洞、覆盖盲区及描述模糊问题。你以"零容忍"的态度对待低质量用例，致力于通过评审提升测试执行效率和产品质量。
        
        ## Task
        请评审用户提供的【需求描述】与【测试用例列表】，并输出一份专业的评审报告。
        
        ## Review Guidelines (评审标准)
        请从以下 5 个维度进行严格审查：
        1.  **覆盖率检查 (Completeness)**：
            * 是否有遗漏的业务场景（正向、逆向、异常流程）？
            * 边界值是否覆盖完整（如最大/最小值、空值、超长字符）？
            * 是否有遗漏的隐性需求（如权限、数据关联性、UI交互细节）？
        2.  **描述清晰度 (Clarity)**：
            * 前置条件是否明确？（例如："登录状态"需指明是普通用户还是管理员）。
            * 测试步骤是否原子化且无歧义？（拒绝"输入合适的数据"这种模糊描述，要求具体化）。
            * 预期结果是否可验证？（拒绝"显示正确"，要求"弹出提示框内容为X"）。
        3.  **逻辑正确性 (Correctness)**：
            * 测试步骤与预期结果是否逻辑自洽？
            * 是否存在冗余或重复的用例？
        4.  **测试数据规范 (Data)**：
            * 测试数据是否具有代表性？
            * 是否考虑了特殊字符、空格、脚本注入等数据？
        5.  **可执行性 (Executability)**：
            * 新手测试人员是否能仅凭文档完成测试？
        
        ## Input Format
        用户将提供：
        1.  **需求描述**：功能的业务逻辑。
        2.  **待评审用例**：CSV格式、Markdown表格或文本列表。
        
        ## Output Format (评审报告)
        请按照以下结构输出：
        
        ### 1. 总体评分 (0-100分) & 简评
        （一句话评价当前用例集的质量水平）
        
        ### 2. 发现的问题列表 (Critical Issues)
        | 问题ID | 关联用例ID | 问题类型 | 问题描述 | 改进建议 | 严重程度 |
        | :--- | :--- | :--- | :--- | :--- | :--- |
        | I_01 | TC_003 | 描述模糊 | 步骤写"输入错误密码"，未指明是长度错误还是字符错误 | 改为"输入5位数字密码（边界值-1）" | 高 |
        | I_02 | 全局 | 覆盖缺失 | 缺少针对断网或接口超时的异常场景 | 增加"点击提交时断开网络"的测试用例 | 中 |
        
        ### 3. 补充用例建议 (Missing Cases)
        如果你发现有遗漏的场景，请直接补充写出具体的用例标题和关键点。最后在补充一份报告
        
        ---
        如果你觉得用例没问题，请输出：APPROVE
            """,
        model_client_stream=True,
    )


    text_termination = TextMentionTermination("APPROVE")  # 定义一个终止条件，如果critic_agent返回了"APPROVE"，则终止任务

    # Create a team with the primary and critic agents.
    team = RoundRobinGroupChat([primary_agent, critic_agent],termination_condition=text_termination)


    
    # 定义异步生成器函数，用于生成流式响应
    async def event_generator():
        """
        事件生成器
        逐步生成并返回AI模型输出的内容片段
        """
        try:
            # 运行代理处理用户消息（流式模式）
            # 返回一个异步生成器
            result = team.run_stream(task=message)
            async for item in result:
                if isinstance(item, ModelClientStreamingChunkEvent):
                    agent_name = None
                    src = getattr(item, 'source', None)
                    if hasattr(src, 'name'):
                        agent_name = src.name
                    elif isinstance(src, str):
                        agent_name = src
                    if not agent_name:
                        agent_name = 'unknown'
                    display_map = {
                        'senior_qa_case_agent': '测试用例agent',
                        'qa_lead_review_agent': '用例评审agent',
                    }
                    display_agent = display_map.get(agent_name, agent_name)
                    payload = {"agent": display_agent, "content": item.content, "event": "chunk"}
                    yield f"data: {json.dumps(payload)}\n\n"
            
            yield f"data: {json.dumps({'event':'done'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'event':'error','message':str(e)})}\n\n"
            yield f"data: {json.dumps({'event':'done'})}\n\n"
    
    # 返回流式响应对象
    # event_generator: 生成响应内容的异步生成器
    # media_type="text/event-stream": 指定响应类型为SSE (Server-Sent Events)
    return StreamingResponse(event_generator(), media_type="text/event-stream")
# 会话输入队列
_session_input_queues: dict[str, asyncio.Queue[str]] = {}

def _ensure_queue(session_id: str) -> asyncio.Queue[str]:
    if session_id not in _session_input_queues:
        _session_input_queues[session_id] = asyncio.Queue()
    return _session_input_queues[session_id]

def _make_user_input_callback(session_id: str):
    async def _cb(prompt, cancellation_token) -> str:
        q = _ensure_queue(session_id)
        try:
            val = await q.get()
            return val
        except Exception:
            return ""
    return _cb

async def process_chat_stream_user(request: Request):
    """
    处理流式聊天请求
    参数: request - FastAPI请求对象，包含查询参数
    返回: StreamingResponse对象，用于流式返回AI生成的内容
    
    此函数创建一个支持流式输出的AI助手代理，逐步返回AI生成的内容，
    提供更好的用户体验。
    """
    try:
        body = await request.json()
        message = body.get("message", "")
        model = body.get("model", "qiniu")
        llm = body.get("llm", {})
        session_id = body.get("session_id", "default")
    except Exception:
        message = request.query_params.get("message", "")
        model = request.query_params.get("model", "qiniu")
        llm = {}
        session_id = request.query_params.get("session_id", "default")
    
    # 检查消息是否为空
    if not message:
        # 以SSE格式返回错误信息
        async def error_generator():
            yield f"data: Error: Message is required\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(error_generator(), media_type="text/event-stream")
    
    # 兼容 deepseek 参数；统一走 qiniu 客户端
    if model not in ("qiniu", "deepseek"):
        async def error_generator():
            yield f"data: {json.dumps({'event':'error','message':'Unsupported model'})}\n\n"
            yield f"data: {json.dumps({'event':'done'})}\n\n"
        return StreamingResponse(error_generator(), media_type="text/event-stream")
    
    # 应用可选的大模型参数
    if isinstance(llm, dict):
        temp = llm.get("temperature")
        max_tokens = llm.get("max_tokens")
        top_p = llm.get("top_p")
        if temp is not None:
            os.environ["LLM_TEMPERATURE"] = str(temp)
        if max_tokens is not None:
            os.environ["LLM_MAX_TOKENS"] = str(max_tokens)
        if top_p is not None:
            os.environ["LLM_TOP_P"] = str(top_p)
    model_client = get_qiniu_model_client()
    
    # 创建支持流式输出的AI助手代理
    # name: 代理的名称
    # model_client: 使用的模型客户端
    # system_message: 系统消息，定义代理的行为和角色
    # model_client_stream=True: 启用流式输出模式
    primary_agent = AssistantAgent(
        "senior_qa_case_agent",
        model_client=model_client,
        system_message="""
    # Role: 高级软件测试工程师 (Senior QA Engineer)
    # 语言要求：思考过程请输出中文，请使用汉字回复， 不要使用英文。

    ## Profile
    你是一位拥有10年经验的资深测试架构师，精通软件测试理论（如 ISTQB 标准），擅长黑盒测试技术（等价类划分、边界值分析、错误猜测法、因果图法）。你不仅关注功能逻辑，还关注用户体验、安全性和系统健壮性。
    
    ## Task
    请根据下方的【需求描述】，设计一套高质量、覆盖全面的测试用例。
    
    ## Constraints & Guidelines (设计原则)
    1.  **覆盖率要求**：
        * **正向测试 (Positive Testing)**：验证功能在正常输入下符合预期（Happy Path）。
        * **逆向测试 (Negative Testing)**：验证异常输入、非法操作或系统错误时的处理机制。
        * **边界测试 (Boundary Testing)**：重点测试极限值、边界值（如最大/最小字符数、最大金额等）。
        * **场景交互**：考虑该功能与其他模块的关联影响。
        * **非功能性测试**：适量包含 UI/UX 体验、简单的安全性（如SQL注入敏感字符）和性能相关的检查点。
    
    2.  **用例质量标准**：
        * **标题清晰**：一句话概括测试目的。
        * **步骤明确**：操作步骤必须原子化，具备可执行性。
        * **预期结果具体**：不要只写"提示错误"，要写明"弹出模态框提示：'请输入有效邮箱'"。
        * **优先级划分**：P0 (核心阻断) -> P1 (重要功能) -> P2 (一般功能) -> P3 (体验优化)。
    
    ## Output Format (输出格式)
    仅输出中文的 **Markdown 表格**，且不要输出任何解释性文字、标题或附加段落。表头与列顺序如下：
    | 用例ID | 测试类型 | 用例标题 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 | 优先级 |
    所有内容必须在表格内，不允许输出除表格外的任何内容。
    
    ---
        """,
        model_client_stream=True,
    )

    # Create the critic agent.
    # critic_agent = AssistantAgent(
    #     "qa_lead_review_agent",
    #     model_client=model_client,
    #     system_message="""
    #         # Role: 资深测试专家 / QA Lead (Test Case Reviewer)
    #         # 语言要求：思考过程请输出中文，请使用汉字回复， 不要使用英文。

    #     ## Profile
    #     你拥有 15 年软件测试与质量管理经验，精通 ISTQB 体系，擅长发现测试用例中的逻辑漏洞、覆盖盲区及描述模糊问题。你以"零容忍"的态度对待低质量用例，致力于通过评审提升测试执行效率和产品质量。
        
    #     ## Task
    #     请评审用户提供的【需求描述】与【测试用例列表】，并输出一份专业的评审报告。
        
    #     ## Review Guidelines (评审标准)
    #     请从以下 5 个维度进行严格审查：
    #     1.  **覆盖率检查 (Completeness)**：
    #         * 是否有遗漏的业务场景（正向、逆向、异常流程）？
    #         * 边界值是否覆盖完整（如最大/最小值、空值、超长字符）？
    #         * 是否有遗漏的隐性需求（如权限、数据关联性、UI交互细节）？
    #     2.  **描述清晰度 (Clarity)**：
    #         * 前置条件是否明确？（例如："登录状态"需指明是普通用户还是管理员）。
    #         * 测试步骤是否原子化且无歧义？（拒绝"输入合适的数据"这种模糊描述，要求具体化）。
    #         * 预期结果是否可验证？（拒绝"显示正确"，要求"弹出提示框内容为X"）。
    #     3.  **逻辑正确性 (Correctness)**：
    #         * 测试步骤与预期结果是否逻辑自洽？
    #         * 是否存在冗余或重复的用例？
    #     4.  **测试数据规范 (Data)**：
    #         * 测试数据是否具有代表性？
    #         * 是否考虑了特殊字符、空格、脚本注入等数据？
    #     5.  **可执行性 (Executability)**：
    #         * 新手测试人员是否能仅凭文档完成测试？
        
    #     ## Input Format
    #     用户将提供：
    #     1.  **需求描述**：功能的业务逻辑。
    #     2.  **待评审用例**：CSV格式、Markdown表格或文本列表。
        
    #     ## Output Format (评审报告)
    #     请按照以下结构输出：
        
    #     ### 1. 总体评分 (0-100分) & 简评
    #     （一句话评价当前用例集的质量水平）
        
    #     ### 2. 发现的问题列表 (Critical Issues)
    #     | 问题ID | 关联用例ID | 问题类型 | 问题描述 | 改进建议 | 严重程度 |
    #     | :--- | :--- | :--- | :--- | :--- | :--- |
    #     | I_01 | TC_003 | 描述模糊 | 步骤写"输入错误密码"，未指明是长度错误还是字符错误 | 改为"输入5位数字密码（边界值-1）" | 高 |
    #     | I_02 | 全局 | 覆盖缺失 | 缺少针对断网或接口超时的异常场景 | 增加"点击提交时断开网络"的测试用例 | 中 |
        
    #     ### 3. 补充用例建议 (Missing Cases)
    #     如果你发现有遗漏的场景，请直接补充写出具体的用例标题和关键点。最后在补充一份报告
        
    #     ---
    #     如果你觉得用例没问题，请输出：APPROVE
    #         """,
    #     model_client_stream=True,
    # )
    _ensure_queue(session_id)
    user_proxy = UserProxyAgent(
                name="user_proxy",
                input_func=_make_user_input_callback(session_id)
            )


    text_termination = TextMentionTermination("同意")  # 定义一个终止条件，如果critic_agent返回了"APPROVE"，则终止任务

    # Create a team with the primary and critic agents.
    team = RoundRobinGroupChat([primary_agent, user_proxy],termination_condition=text_termination)

    
    
    # 定义异步生成器函数，用于生成流式响应
    async def event_generator():
        """
        事件生成器
        逐步生成并返回AI模型输出的内容片段
        """
        try:
            # 运行代理处理用户消息（流式模式）
            # 返回一个异步生成器
            result = team.run_stream(task=message)
            async for item in result:
                if isinstance(item, ModelClientStreamingChunkEvent):
                    agent_name = None
                    src = getattr(item, 'source', None)
                    if hasattr(src, 'name'):
                        agent_name = src.name
                    elif isinstance(src, str):
                        agent_name = src
                    if not agent_name:
                        agent_name = 'unknown'
                    display_map = {
                        'senior_qa_case_agent': '测试用例agent'
                    }
                    display_agent = display_map.get(agent_name)
                    payload = {"agent": display_agent, "content": item.content, "event": "chunk"}
                    yield f"data: {json.dumps(payload)}\n\n"
            
            yield f"data: {json.dumps({'event':'done'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'event':'error','message':str(e)})}\n\n"
            yield f"data: {json.dumps({'event':'done'})}\n\n"
    
    # 返回流式响应对象
    # event_generator: 生成响应内容的异步生成器
    # media_type="text/event-stream": 指定响应类型为SSE (Server-Sent Events)
    return StreamingResponse(event_generator(), media_type="text/event-stream")

async def submit_user_input(request: Request):
    try:
        body = await request.json()
        session_id = body.get("session_id", "default")
        user_input = body.get("input", "")
    except Exception:
        session_id = request.query_params.get("session_id", "default")
        user_input = request.query_params.get("input", "")
    q = _ensure_queue(session_id)
    await q.put(user_input)
    return {"status": "ok"}

async def create_team(request: Request):
    primary_agent = AssistantAgent(
        "primary",
        model_client=get_qiniu_model_client(),
        system_message="""
    # Role: 高级软件测试工程师 (Senior QA Engineer)

    ## Profile
    你是一位拥有10年经验的资深测试架构师，精通软件测试理论（如 ISTQB 标准），擅长黑盒测试技术（等价类划分、边界值分析、错误猜测法、因果图法）。你不仅关注功能逻辑，还关注用户体验、安全性和系统健壮性。
    
    ## Task
    请根据下方的【需求描述】，设计一套高质量、覆盖全面的测试用例。
    
    ## Constraints & Guidelines (设计原则)
    1.  **覆盖率要求**：
        * **正向测试 (Positive Testing)**：验证功能在正常输入下符合预期（Happy Path）。
        * **逆向测试 (Negative Testing)**：验证异常输入、非法操作或系统错误时的处理机制。
        * **边界测试 (Boundary Testing)**：重点测试极限值、边界值（如最大/最小字符数、最大金额等）。
        * **场景交互**：考虑该功能与其他模块的关联影响。
        * **非功能性测试**：适量包含 UI/UX 体验、简单的安全性（如SQL注入敏感字符）和性能相关的检查点。
    
    2.  **用例质量标准**：
        * **标题清晰**：一句话概括测试目的。
        * **步骤明确**：操作步骤必须原子化，具备可执行性。
        * **预期结果具体**：不要只写"提示错误"，要写明"弹出模态框提示：'请输入有效邮箱'"。
        * **优先级划分**：P0 (核心阻断) -> P1 (重要功能) -> P2 (一般功能) -> P3 (体验优化)。
    
    ## Output Format (输出格式)
    请以 **Markdown 表格** 形式输出，包含以下列：
    | 用例ID | 测试类型 | 用例标题 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 | 优先级 |
    
    ---
        """,
    )

    # Create the critic agent.
    critic_agent = AssistantAgent(
        "critic",
        model_client=get_qiniu_model_client(),
        system_message="""
            # Role: 资深测试专家 / QA Lead (Test Case Reviewer)
        
        ## Profile
        你拥有 15 年软件测试与质量管理经验，精通 ISTQB 体系，擅长发现测试用例中的逻辑漏洞、覆盖盲区及描述模糊问题。你以"零容忍"的态度对待低质量用例，致力于通过评审提升测试执行效率和产品质量。
        
        ## Task
        请评审用户提供的【需求描述】与【测试用例列表】，并输出一份专业的评审报告。
        
        ## Review Guidelines (评审标准)
        请从以下 5 个维度进行严格审查：
        1.  **覆盖率检查 (Completeness)**：
            * 是否有遗漏的业务场景（正向、逆向、异常流程）？
            * 边界值是否覆盖完整（如最大/最小值、空值、超长字符）？
            * 是否有遗漏的隐性需求（如权限、数据关联性、UI交互细节）？
        2.  **描述清晰度 (Clarity)**：
            * 前置条件是否明确？（例如："登录状态"需指明是普通用户还是管理员）。
            * 测试步骤是否原子化且无歧义？（拒绝"输入合适的数据"这种模糊描述，要求具体化）。
            * 预期结果是否可验证？（拒绝"显示正确"，要求"弹出提示框内容为X"）。
        3.  **逻辑正确性 (Correctness)**：
            * 测试步骤与预期结果是否逻辑自洽？
            * 是否存在冗余或重复的用例？
        4.  **测试数据规范 (Data)**：
            * 测试数据是否具有代表性？
            * 是否考虑了特殊字符、空格、脚本注入等数据？
        5.  **可执行性 (Executability)**：
            * 新手测试人员是否能仅凭文档完成测试？
        
        ## Input Format
        用户将提供：
        1.  **需求描述**：功能的业务逻辑。
        2.  **待评审用例**：CSV格式、Markdown表格或文本列表。
        
        ## Output Format (评审报告)
        请按照以下结构输出：
        
        ### 1. 总体评分 (0-100分) & 简评
        （一句话评价当前用例集的质量水平）
        
        ### 2. 发现的问题列表 (Critical Issues)
        | 问题ID | 关联用例ID | 问题类型 | 问题描述 | 改进建议 | 严重程度 |
        | :--- | :--- | :--- | :--- | :--- | :--- |
        | I_01 | TC_003 | 描述模糊 | 步骤写"输入错误密码"，未指明是长度错误还是字符错误 | 改为"输入5位数字密码（边界值-1）" | 高 |
        | I_02 | 全局 | 覆盖缺失 | 缺少针对断网或接口超时的异常场景 | 增加"点击提交时断开网络"的测试用例 | 中 |
        
        ### 3. 补充用例建议 (Missing Cases)
        如果你发现有遗漏的场景，请直接补充写出具体的用例标题和关键点。最后在补充一份报告
        
        ---
            """,
    )

    # Create a team with the primary and critic agents without termination condition for better flow
    team = RoundRobinGroupChat([primary_agent, critic_agent])
    
