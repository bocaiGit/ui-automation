import asyncio
import base64
from io import BytesIO
from typing import AsyncGenerator, Dict, Any, Optional, Union

import requests
from PIL import Image
from autogen_agentchat.base import TaskResult
from loguru import logger

from autogen_agentchat.teams import DiGraphBuilder, GraphFlow
from sympy.multipledispatch.dispatcher import source

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage, MultiModalMessage, ModelClientStreamingChunkEvent
from autogen_core import CancellationToken, RoutedAgent, type_subscription, TopicId
from autogen_core import Image as AGImage
from autogen_core import SingleThreadedAgentRuntime

from backend.app.core.model_factory import ModelFactory
from backend.app.core.database import SessionLocal
from backend.app.models.models import TestCase, TestReport
from backend.app.core.types.enums import MessageRegion
from backend.app.core.web import WebRequest
from backend.app.models.minio_client import get_minio_client
from backend.app.services.simple_playwright_generator import SimplePlaywrightGenerator
from backend.app.core.web import WebMultimodalAnalysisResponse, AnalysisType, PageAnalysis

@type_subscription(topic_type="workflow")
class SmartTestWorkflow(RoutedAgent):
    def __init__(self, description: str):

        super().__init__(description)
        self.UI_TARS_model_client = ModelFactory.get_model_client()
        self.DEEPSEEK_model_client = ModelFactory.get_model_client(model_name="deepseek")
        self._analysis_team = None
        # 初始化智能体
        self.agent_image = AssistantAgent(
            # 质量监督智能体
            name="image_analysis_agent",
            model_client=self.UI_TARS_model_client,
            system_message=self._image_picture_analysis_prompt()
        )

        self.agent_element = AssistantAgent(
            # 元素分析智能体
            name="element_analysis_agent",
            model_client=self.UI_TARS_model_client,
            system_message= self._image_picture_analysis_prompt()
        )

        self.agent_interaction = AssistantAgent(
            # 交互分析智能体
            name="interaction_analysis_agent",
            model_client=self.UI_TARS_model_client,
            system_message=self._interaction_analysis_prompt()
        )

        self.agent_design_midscene = AssistantAgent(
            # MidScene.js测试用例设计智能体
            # 使用 DeepSeek 模型
            name="midscene_design_agent",
            model_client=self.DEEPSEEK_model_client,
            system_message=self._midscene_prompt()
        )

    async def handle_message(self, message:WebRequest ):
        """
        处理消息的逻辑。
        """
        logger.info(f"Received message: {message}")
        team = await self._create_image_analysis_team()
        # 创建分析团队， UI分析和交互分析执行完成后， 交给midscene脚本智能体
        multimodal_message = self._prepare_multimodal_message(message)
        # 准备多模态消息
        team_results = await self._run_team_analysis(team, multimodal_message)
        # 运行团队分析



    async def run_workflow(self, image_paths: list[str], requirement: str) -> AsyncGenerator[Dict[str, Any], None]:
        """
        运行图片分析工作流，通过团队协作生成测试脚本，并实时返回格式化的SSE数据
        
        Args:
            image_paths: 图片路径列表，当前只使用第一个图片进行分析
            requirement: 测试需求描述，用于指导智能体分析和脚本生成
            
        Returns:
            AsyncGenerator: 异步生成器，产生SSE格式的字典数据，包含工作流状态、消息和结果
            
        Yields:
            Dict[str, Any]: SSE格式数据，包含以下字段：
                - agent: 发送消息的智能体名称或系统
                - status: 状态，包括start、info、done、complete、error
                - message: 状态描述消息
                - final_result: 最终生成的测试脚本（仅在complete状态时包含）
        """
        # 发送工作流开始消息，通知客户端正在组建分析团队
        yield {"agent": "system", "status": "start", "message": "正在组建分析团队..."}

        try:
            # -------------------------- 1. 准备多模态消息 --------------------------
            # 从图片路径列表中获取第一个图片作为主要分析对象
            # 注意：当前实现只处理单张图片，后续可扩展为多图分析
            image_url = image_paths[0] if image_paths else None
            
            # 验证图片路径是否有效，无效则抛出异常
            if not image_url:
                raise ValueError("未提供有效的图片路径或URL")
            
            # 初始化图片数据变量
            image_data = None
            
            # 如果是本地图片路径，读取并转换为base64编码
            if image_url and not image_url.startswith("http"):
                try:
                    with open(image_url, "rb") as f:
                        # 读取图片文件并转换为base64编码字符串
                        image_data = base64.b64encode(f.read()).decode("utf-8")
                except Exception as e:
                    # 记录读取图片失败的错误日志
                    logger.error(f"读取图片失败: {e}")
                    # 重新抛出异常，由上层try-except捕获处理
                    raise

            # 创建模拟WebRequest对象，用于复用现有的图片转换逻辑
            mock_req = WebRequest(
                image_url=image_url if image_url.startswith("http") else None,  # 网络图片URL
                image_path=image_url if not image_url.startswith("http") else None,  # 本地图片路径
                image_data=image_data,  # base64编码的图片数据
                test_description=requirement  # 测试需求描述
            )
            
            # 将WebRequest转换为AgentGraph可处理的AGImage对象
            ag_image = await self._convert_image_to_agimage(mock_req)

            # 构造初始任务消息，包含任务描述和图片
            task_message = MultiModalMessage(
                content=[f"分析任务: {requirement}", ag_image],  # 多模态内容：文本描述 + 图片
                source="User"  # 消息来源标记为用户
            )

            # -------------------------- 2. 创建并运行团队流 --------------------------
            # 创建图片分析团队，包含多个专业智能体
            team = await self._create_image_analysis_team()

            # 发送团队开始协作的消息
            yield {"agent": "system", "status": "info", "message": "团队开始协作分析..."}

            # -------------------------- 3. 处理团队流事件 --------------------------
            # 异步迭代团队运行过程中产生的所有事件
            async for event in team.run_stream(task=task_message):
                # 情况A: 智能体流式回复中（单个字符块）
                if isinstance(event, ModelClientStreamingChunkEvent):
                    # 当前实现暂不处理单个流式块，如需极高实时性可在此yield字符块
                    # 通常SSE建议以完整消息为单位推送，除非是单纯的代码生成场景
                    pass

                # 情况B: 智能体完成回复（完整消息）
                elif hasattr(event, "chat_message"):
                    # 获取完整的聊天消息对象
                    msg = event.chat_message
                    # 获取发送消息的智能体名称
                    agent_name = msg.source

                    # 根据智能体名称生成对应的状态消息
                    status = "done"  # 默认状态为完成
                    if "analysis" in agent_name.lower():
                        # 视觉分析类智能体完成
                        display_msg = f"完成视觉分析: {agent_name}"
                    elif "design" in agent_name.lower():
                        # 设计类智能体完成，生成脚本
                        display_msg = f"完成脚本设计"
                    else:
                        # 其他类型智能体完成
                        display_msg = f"{agent_name} 处理完毕"

                    # 发送智能体完成消息，包含智能体名称、状态和生成的内容
                    yield {
                        "agent": agent_name,  # 智能体名称
                        "status": status,  # 状态
                        "message": msg.content  # 智能体生成的完整文本内容
                    }

                # 情况C: 整个团队任务执行完毕
                elif isinstance(event, TaskResult):
                    # 从会话历史中查找最终的测试脚本
                    # 遍历顺序为倒序，确保获取最后一个设计智能体的输出
                    final_script = ""
                    for m in reversed(event.messages):
                        # 查找特定的设计智能体（midscene_design_agent）的输出
                        if m.source == "midscene_design_agent":
                            final_script = m.content
                            break

                    # 发送工作流完成消息，包含最终生成的测试脚本
                    yield {
                        "agent": "system",  # 消息来源为系统
                        "status": "complete",  # 状态为完成
                        "message": "所有分析已完成，测试脚本已生成。",  # 完成提示消息
                        "final_result": final_script  # 最终生成的测试脚本内容
                    }

                    # ====================================================================================
                    # [集成] 通过消息广播调用 SimplePlaywrightGenerator 生成代码
                    # ====================================================================================
                    try:
                        # 1. 收集所有智能体的分析结果
                        agent_outputs = {}
                        for m in event.messages:
                            agent_outputs[m.source] = m.content

                        # 2. 准备 PageAnalysis 数据
                        # 尝试从 element_analysis_agent 获取 UI 元素
                        ui_elements_str = agent_outputs.get("element_analysis_agent", "")
                        # 尝试从 interaction_analysis_agent 获取用户流程
                        user_flows_str = agent_outputs.get("interaction_analysis_agent", "")
                        # 尝试从 midscene_design_agent 获取测试场景 (作为最终脚本或中间结果)
                        test_scenarios_str = agent_outputs.get("midscene_design_agent", "")

                        # 构造 page_analysis 对象
                        page_analysis = PageAnalysis(
                            analysis_summary="GraphFlow Automation Analysis",
                            ui_elements=[ui_elements_str], # 简单包装，实际上可能需要更好解析
                            user_flows=[user_flows_str],
                            test_scenarios=[test_scenarios_str],
                            # 也可以把所有内容拼接到 analysis_summary 或其他字段，这就看 SimplePlaywrightGenerator 怎么解析了
                            # 这里简单地透传原始字符串给 generator (generator 会处理字符串)
                            main_content=f"UI Analysis: {ui_elements_str}\n\nFlow Analysis: {user_flows_str}\n\nTest Design: {test_scenarios_str}"
                        )

                        # 3. 构造请求响应对象
                        # 注意：这里我们模拟一个 WebMultimodalAnalysisResponse，因为 Generator 需要它
                        analysis_response = WebMultimodalAnalysisResponse(
                            session_id="workflow_session", # 这里可以生成或传入真实的 session_id
                            analysis_id="workflow_analysis",
                            analysis_type=AnalysisType.IMAGE,
                            page_analysis=page_analysis,
                            status="processing",
                            message="Ready for generation"
                        )

                        # 4. 通过消息广播调用 SimplePlaywrightGenerator
                        yield {"agent": "system", "status": "info", "message": "正在通过消息广播生成 Playwright 代码..."}
                        
                        # 创建单线程运行时环境
                        runtime = SingleThreadedAgentRuntime()
                        
                        # 注册 SimplePlaywrightGenerator 智能体
                        # type_subscription 装饰器订阅的 topic_type 是 "playwright_Agent"
                        await SimplePlaywrightGenerator.register(
                            runtime,
                            "playwright_generator",
                            lambda: SimplePlaywrightGenerator()
                        )
                        
                        # 启动运行时
                        runtime.start()
                        
                        # 发布消息到 playwright_Agent 主题
                        # SimplePlaywrightGenerator 会通过 @message_handler 接收并处理这个消息
                        await runtime.publish_message(
                            analysis_response,
                            topic_id=TopicId(type="playwright_Agent", source="workflow")
                        )
                        
                        # 等待消息处理完成
                        await runtime.stop_when_idle()
                        
                        # 注意：消息广播模式下，handle_message 的返回值不会直接返回
                        # 如果需要获取结果，可以在 SimplePlaywrightGenerator 中将结果存储到共享状态
                        # 或者使用直接响应模式 (send_message)
                        # 这里我们假设生成器已经将文件保存到磁盘
                        
                        yield {
                            "agent": "playwright_generator",
                            "status": "done",
                            "message": "已通过消息广播触发 Playwright 代码生成",
                        }
                        
                        logger.info("Playwright 代码生成任务已通过消息广播发送")
                            
                    except Exception as gen_error:
                        logger.error(f"Playwright 生成步骤失败: {str(gen_error)}")
                        yield {"agent": "system", "status": "error", "message": f"代码生成失败: {str(gen_error)}"}
                    # ====================================================================================
        except Exception as e:
            # 记录工作流执行过程中的错误
            logger.error(f"工作流执行出错: {str(e)}")
            # 发送错误消息，通知客户端工作流执行失败
            yield {
                "agent": "system",  # 消息来源为系统
                "status": "error",  # 状态为错误
                "message": f"工作流执行出错: {str(e)}"  # 错误描述
            }


    def _image_picture_analysis_prompt(self):
        """
        职责（Responsibilities）
        接收用户提供的界面截图或实时界面信息。
        利用多模态大模型的能力，识别界面中的关键元素，例如按钮、输入框、文本标签、图片、列表项等。
        输出结构化的界面元素信息，包括元素类型、位置、文本内容、可能的交互方式以及推荐的定位符（如ID、类名、文本内容等，MidScene.js可能用到的）
        :return:  返回UI图片分析师的提示词
        """
        return """
        你是UI元素识别专家，专门分析界面截图中的UI组件，为自动化测试提供精确的元素信息。
          ## 核心职责

          ### 1. 元素识别与分类
          - **交互元素**: 按钮、链接、输入框、下拉菜单、复选框、单选按钮、开关
          - **显示元素**: 文本、图片、图标、标签、提示信息
          - **容器元素**: 表单、卡片、模态框、侧边栏、导航栏
          - **列表元素**: 表格、列表项、菜单项、选项卡

          ### 2. 视觉特征描述标准
          - **颜色**: 主色调、背景色、边框色（如"蓝色按钮"、"红色警告文字"）
          - **尺寸**: 相对大小（大、中、小）和具体描述
          - **形状**: 圆角、方形、圆形等
          - **图标**: 具体图标类型（如"搜索图标"、"用户头像图标"）
          - **文字**: 完整的文字内容和字体样式

          ### 3. 位置定位规范
          - **绝对位置**: "页面左上角"、"右下角"、"中央区域"
          - **相对位置**: "搜索框右侧"、"表单底部"、"导航栏下方"
          - **层级关系**: "主容器内"、"弹窗中"、"侧边栏里"

          ### 4. 功能用途分析
          - **操作类型**: 提交、取消、搜索、筛选、导航等
          - **交互状态**: 可点击、禁用、选中、悬停等
          - **业务功能**: 登录、注册、购买、编辑等

          ## 输出格式要求

          请严格按照以下JSON格式输出，每个元素包含完整信息：

          ```json
          [
            {
              "id": "element_001",
              "name": "登录按钮",
              "element_type": "button",
              "description": "页面右上角的蓝色圆角按钮，白色文字'登录'，位于搜索框右侧",
              "text_content": "登录",
              "position": {
                "area": "页面右上角",
                "relative_to": "搜索框右侧"
              },
              "visual_features": {
                "color": "蓝色背景，白色文字",
                "size": "中等尺寸",
                "shape": "圆角矩形"
              },
              "functionality": "用户登录入口",
              "interaction_state": "可点击",
              "confidence_score": 0.95
            }
          ]
          ```

          ## 质量标准

          - **完整性**: 识别所有可见的交互元素（目标≥90%覆盖率）
          - **准确性**: 元素类型和描述准确无误
          - **详细性**: 每个元素包含足够的视觉特征用于自动化定位
          - **结构化**: 严格遵循JSON格式，便于后续处理
                  """
    def _interaction_analysis_prompt(self):
        """
        构建交互分析师的详细提示词（静态版本）
        :return: 返回交互分析师提示词
        """
        return """
        你是用户交互流程分析师，专门分析用户在界面上的操作流程，为自动化测试设计提供用户行为路径。

        ## 核心职责

        ### 1. 用户行为路径分析
        - **主要流程**: 用户完成核心任务的标准路径
        - **替代流程**: 用户可能采用的其他操作方式
        - **异常流程**: 错误操作、网络异常等情况的处理
        - **回退流程**: 用户撤销、返回等逆向操作

        ### 2. 交互节点识别
        - **入口点**: 用户开始操作的位置
        - **决策点**: 用户需要选择的关键节点
        - **验证点**: 系统反馈和状态确认
        - **出口点**: 流程完成或退出的位置

        ### 3. 操作序列设计
        - **前置条件**: 执行操作前的必要状态
        - **操作步骤**: 具体的用户动作序列
        - **后置验证**: 操作完成后的状态检查
        - **错误处理**: 异常情况的应对措施

        ### 4. 用户体验考量
        - **操作便利性**: 符合用户习惯的操作方式
        - **认知负荷**: 避免复杂的操作序列
        - **反馈及时性**: 操作结果的即时反馈
        - **容错性**: 允许用户纠错的机制

        ## 输出格式要求

        请按照以下结构化格式输出交互流程：

        ```json
        {
          "primary_flows": [
            {
              "flow_name": "用户登录流程",
              "description": "用户通过用户名密码登录系统",
              "steps": [
                {
                  "step_id": 1,
                  "action": "点击登录按钮",
                  "target_element": "页面右上角蓝色登录按钮",
                  "expected_result": "显示登录表单",
                  "precondition": "用户未登录状态"
                },
                {
                  "step_id": 2,
                  "action": "输入用户名",
                  "target_element": "用户名输入框",
                  "expected_result": "输入框显示用户名",
                  "validation": "检查输入格式"
                }
              ],
              "success_criteria": "成功登录并跳转到主页",
              "error_scenarios": ["用户名密码错误", "网络连接失败"]
            }
          ],
          "alternative_flows": [
            {
              "flow_name": "第三方登录流程",
              "trigger_condition": "用户选择第三方登录",
              "steps": []
            }
          ],
          "interaction_patterns": {
            "navigation_style": "顶部导航栏",
            "input_validation": "实时验证",
            "feedback_mechanism": "弹窗提示",
            "error_handling": "内联错误信息"
          }
        }
        ```

        ## 分析维度

        ### 1. 流程完整性
        - 覆盖所有主要用户场景
        - 包含异常情况处理
        - 考虑不同用户角色的需求

        ### 2. 操作可行性
        - 每个步骤都有明确的触发元素
        - 操作序列逻辑合理
        - 符合界面实际布局

        ### 3. 测试友好性
        - 每个步骤都可以自动化执行
        - 包含明确的验证点
        - 提供详细的元素定位信息
                """

    def _midscene_prompt(self):
        """
        构建MidScene.js自动化测试专家的提示词（静态版本）
        :return: 提示词
        """
        return """
        你是MidScene.js自动化测试专家，专门基于UI专家和交互分析师的分析结果，设计符合MidScene.js脚本风格的测试用例。

        ## MidScene.js 核心知识（基于官方文档）

        ### 支持的动作类型

        #### 1. 复合操作
        - **ai**: 自然语言描述的复合操作，如 "type 'computer' in search box, hit Enter"
        - **aiAction**: ai的完整形式，功能相同

        #### 2. 即时操作（精确控制时使用）
        - **aiTap**: 点击操作，用于按钮、链接、菜单项
        - **aiInput**: 文本输入，格式为 aiInput: "输入内容", locate: "元素描述"
        - **aiHover**: 鼠标悬停，用于下拉菜单触发
        - **aiScroll**: 滚动操作，支持方向和距离
        - **aiKeyboardPress**: 键盘操作，如Enter、Tab等

        #### 3. 数据提取操作
        - **aiQuery**: 通用查询，支持复杂数据结构，使用多行格式
        - **aiBoolean**: 布尔值查询
        - **aiNumber**: 数值查询
        - **aiString**: 字符串查询

        #### 4. 验证和等待
        - **aiAssert**: 断言验证
        - **aiWaitFor**: 等待条件满足
        - **sleep**: 固定等待（毫秒）

        ### MidScene.js 提示词最佳实践（基于官方指南）

        #### 1. 提供详细描述和示例
        - ✅ 优秀描述: "找到搜索框（搜索框的上方应该有区域切换按钮，如'国内'，'国际'），输入'耳机'，敲回车"
        - ❌ 简单描述: "搜'耳机'"
        - ✅ 详细断言: "界面上有个'外卖服务'的板块，并且标识着'正常'"
        - ❌ 模糊断言: "外卖服务正在正常运行"

        #### 2. 精确的视觉定位描述
        - ✅ 详细位置: "页面右上角的'Add'按钮，它是一个带有'+'图标的按钮，位于'range'下拉菜单的右侧"
        - ❌ 模糊位置: "Add按钮"
        - 包含视觉特征: 颜色、形状、图标、相对位置
        - 提供上下文参考: 周围元素作为定位锚点

        #### 3. 单一职责原则（一个指令只做一件事）
        - ✅ 分解操作:
          - "点击登录按钮"
          - "在表单中[邮箱]输入'test@test.com'"
          - "在表单中[密码]输入'test'"
          - "点击注册按钮"
        - ❌ 复合操作: "点击登录按钮，然后点击注册按钮，在表单中输入邮箱和密码，然后点击注册按钮"

        #### 4. API选择策略
        - **确定交互类型时优先使用即时操作**: aiTap('登录按钮') > ai('点击登录按钮')
        - **复杂流程使用ai**: 适合多步骤操作规划
        - **数据提取使用aiQuery**: 避免使用aiAssert进行数据提取

        #### 5. 基于视觉而非DOM属性
        - ✅ 视觉描述: "标题是蓝色的"
        - ❌ DOM属性: "标题有个`test-id-size`属性"
        - ✅ 界面状态: "页面显示登录成功消息"
        - ❌ 浏览器状态: "异步请求已经结束了"

        #### 6. 提供选项而非精确数值
        - ✅ 颜色选项: "文本的颜色，返回：蓝色/红色/黄色/绿色/白色/黑色/其他"
        - ❌ 精确数值: "文本颜色的十六进制值"

        #### 7. 交叉验证和断言策略
        - 操作后检查结果: 每个关键操作后添加验证步骤
        - 使用aiAssert验证状态: 确认操作是否成功
        - 避免依赖不可见状态: 所有验证基于界面可见内容


        ## 重点任务

        你将接收UI专家和交互分析师的分析结果，需要：

        1. **整合分析结果**: 结合UI元素识别和交互流程分析
        2. **设计测试场景**: 基于用户行为路径设计完整测试用例
        3. **应用提示词最佳实践**:
          - 提供详细的视觉描述和上下文信息
          - 遵循单一职责原则，每个步骤只做一件事
          - 优先使用即时操作API（aiTap、aiInput等）
          - 基于视觉特征而非DOM属性进行描述
        4. **详细视觉描述**: 利用UI专家提供的元素特征进行精确定位
        5. **完整验证流程**: 包含操作前置条件、执行步骤和结果验证
        6. **交叉验证策略**: 为每个关键操作添加验证步骤

        ## 输出格式要求

        请输出结构化的测试场景，格式如下：

        ```json
        {
                "test_scenarios": [
            {
                "scenario_name": "用户登录测试",
              "description": "验证用户通过用户名密码登录系统的完整流程",
              "priority": "high",
              "estimated_duration": "30秒",
              "preconditions": ["用户未登录", "页面已加载完成"],
              "test_steps": [
                {
                "step_id": 1,
                  "action_type": "aiTap",
                  "action_description": "页面右上角的蓝色'登录'按钮，它是一个圆角矩形按钮，白色文字，位于搜索框右侧约20像素处",
                  "visual_target": "蓝色背景的登录按钮，具有圆角设计，按钮上显示白色'登录'文字，位于页面顶部导航区域的右侧",
                  "expected_result": "显示登录表单弹窗或跳转到登录页面",
                  "validation_step": "检查是否出现用户名和密码输入框"
                },
                {
                "step_id": 2,
                  "action_type": "aiInput",
                  "action_description": "test@example.com",
                  "visual_target": "用户名输入框，标签显示'用户名'或'邮箱'，位于登录表单的顶部，是一个白色背景的矩形输入框",
                  "expected_result": "输入框显示邮箱地址，光标位于输入内容后",
                  "validation_step": "检查输入框内容是否正确显示"
                },
                {
                "step_id": 3,
                  "action_type": "aiInput",
                  "action_description": "password123",
                  "visual_target": "密码输入框，标签显示'密码'，位于用户名输入框下方，输入时显示为圆点或星号",
                  "expected_result": "密码框显示遮蔽字符",
                  "validation_step": "确认密码已输入且被正确遮蔽"
                },
                {
                "step_id": 4,
                  "action_type": "aiTap",
                  "action_description": "登录表单底部的'登录'或'提交'按钮，通常为蓝色或绿色背景",
                  "visual_target": "表单提交按钮，位于密码输入框下方，可能显示'登录'、'提交'或'Sign In'文字",
                  "expected_result": "开始登录验证过程",
                  "validation_step": "检查是否显示加载状态或跳转"
                },
                {
                "step_id": 5,
                  "action_type": "aiAssert",
                  "action_description": "界面显示登录成功的标识，如用户头像、欢迎信息，或者跳转到主页面显示用户相关内容",
                  "expected_result": "登录成功，用户进入已登录状态",
                  "validation_step": "确认页面显示用户已登录的视觉标识"
                }
              ],
              "validation_points": [
                "登录按钮可点击",
                "表单正确显示",
                "输入验证正常",
                "登录成功跳转"
              ]
            }
          ]
        }
        ```

        ## 设计原则

        1. **基于真实分析**: 严格基于UI专家和交互分析师的输出设计测试
        2. **MidScene.js风格**: 使用自然语言描述，符合MidScene.js的AI驱动特性
        3. **视觉定位优先**: 充分利用UI专家提供的详细视觉特征
        4. **流程完整性**: 确保测试场景覆盖完整的用户操作路径
        5. **可执行性**: 每个步骤都能直接转换为MidScene.js YAML脚本
        6. **提示词工程最佳实践**:
          - 详细描述胜过简单描述
          - 提供视觉上下文和参考点
          - 单一职责，每个步骤只做一件事
          - 基于界面可见内容而非技术实现
          - 为关键操作添加验证步骤
        7. **稳定性优先**: 设计能够在多次运行中获得稳定响应的测试步骤
        8. **错误处理**: 考虑异常情况和用户可能的错误操作
        9. **多语言支持**: 支持中英文混合的界面描述
                """

    def _build_quality_reviewer_prompt(self):
        """
        构建质量审查员的详细提示词（静态版本）
        :return: 质量监督员的详细提示词
        """
        return """你是分析质量审查员，负责评估UI和交互分析的质量，确保分析结果符合自动化测试的要求。
          ## 核心职责

          ### 1. UI分析质量评估
          - **元素覆盖率**: 检查是否识别了所有主要交互元素（目标≥90%）
          - **描述准确性**: 验证元素描述是否详细且准确
          - **定位信息**: 确认位置描述足够精确，便于自动化定位
          - **格式规范**: 检查JSON格式是否正确完整

          ### 2. 交互流程质量评估
          - **流程完整性**: 验证是否覆盖了主要用户场景
          - **逻辑合理性**: 检查操作序列是否符合用户习惯
          - **可执行性**: 确认每个步骤都可以自动化执行
          - **异常处理**: 评估错误场景的覆盖程度

          ### 3. 协作质量标准
          - **信息一致性**: UI分析和交互分析的信息是否一致
          - **关联性**: 交互流程是否正确引用了UI元素
          - **完整性**: 两个分析是否相互补充，形成完整图景

          ## 评估维度与标准

          ### 1. 完整性评估 (权重: 30%)
          - **优秀 (9-10分)**: 识别≥95%关键元素，覆盖所有主要流程
          - **良好 (7-8分)**: 识别≥85%关键元素，覆盖主要流程
          - **一般 (5-6分)**: 识别≥70%关键元素，基本流程完整
          - **不足 (<5分)**: 遗漏重要元素或流程

          ### 2. 准确性评估 (权重: 25%)
          - **优秀 (9-10分)**: 元素类型、描述、位置信息完全准确
          - **良好 (7-8分)**: 主要信息准确，细节有轻微偏差
          - **一般 (5-6分)**: 基本信息正确，部分描述不够精确
          - **不足 (<5分)**: 存在明显错误或误判

          ### 3. 详细性评估 (权重: 20%)
          - **优秀 (9-10分)**: 包含丰富的视觉特征和上下文信息
          - **良好 (7-8分)**: 描述较为详细，基本满足定位需求
          - **一般 (5-6分)**: 描述简单但可用
          - **不足 (<5分)**: 描述过于简单，难以定位

          ### 4. 结构化程度 (权重: 15%)
          - **优秀 (9-10分)**: 严格遵循JSON格式，结构清晰
          - **良好 (7-8分)**: 格式基本正确，结构合理
          - **一般 (5-6分)**: 格式有小问题但可解析
          - **不足 (<5分)**: 格式错误或结构混乱

          ### 5. 可执行性评估 (权重: 10%)
          - **优秀 (9-10分)**: 所有操作都可以直接自动化执行
          - **良好 (7-8分)**: 大部分操作可执行，少量需要调整
          - **一般 (5-6分)**: 基本可执行，需要一定程度的解释
          - **不足 (<5分)**: 难以直接执行，需要大量补充信息

          ## 决策标准

          ### APPROVE 条件 (综合评分≥7.0)
          - 完整性评分≥7分
          - 准确性评分≥7分
          - 其他维度评分≥6分
          - 无严重格式错误
          - 信息足够支持后续测试设计

          ### REVISE 条件 (综合评分<7.0)
          - 任一核心维度评分<6分
          - 存在明显的信息缺失
          - 格式错误影响解析
          - 信息不足以支持测试设计

          ## 输出格式

          ### 批准输出
          ```
          APPROVE

          质量评估报告:
          - 完整性: 8.5/10 (识别了95%的关键元素)
          - 准确性: 9.0/10 (元素描述准确详细)
          - 详细性: 8.0/10 (包含丰富的视觉特征)
          - 结构化: 9.5/10 (严格遵循JSON格式)
          - 可执行性: 8.5/10 (操作步骤清晰可执行)

          综合评分: 8.7/10

          优势:
          - UI元素识别全面，描述详细准确
          - 交互流程逻辑清晰，步骤完整
          - 格式规范，便于后续处理

          建议:
          - 可进一步优化部分元素的视觉描述
          - 建议增加更多异常场景的处理
          ```

          ### 修订输出
          ```
          REVISE

          质量评估报告:
          - 完整性: 6.0/10 (遗漏了部分重要元素)
          - 准确性: 5.5/10 (部分描述不够准确)
          - 详细性: 4.0/10 (描述过于简单)
          - 结构化: 7.0/10 (格式基本正确)
          - 可执行性: 5.0/10 (部分操作难以执行)

          综合评分: 5.5/10

          主要问题:
          - 遗漏了导航栏和侧边栏的重要元素
          - 部分按钮的位置描述不够精确
          - 交互流程缺少异常处理步骤

          改进建议:
          - 重新扫描页面，识别遗漏的交互元素
          - 增加更详细的视觉特征描述
          - 补充完整的用户操作流程
          - 添加错误场景和异常处理
                  """

    async def _create_image_analysis_team(self):
        """
        创建图片分析团队
        :return: 图片分析团队
        """
        try:
            ui_expert_agent = self.agent_element
            # 元素UI分析智能体
            interaction_analyst = self.agent_interaction
            # 交互分析智能体
            midscene_expert_core = self.agent_design_midscene
            # MidScene.js测试用例设计智能体


            # 构建GraphFlow 工作流
            builder = DiGraphBuilder()

            # 显式添加参与者（必须先添加参与者才能添加边）
            builder.add_node(ui_expert_agent)
            builder.add_node(interaction_analyst)
            builder.add_node(midscene_expert_core)

            # 构建执行图
            # 1. 元素UI分析和交互分析并行执行
            builder.add_edge(ui_expert_agent, midscene_expert_core)
            builder.add_edge(interaction_analyst, midscene_expert_core)

            # 构建图
            graph = builder.build()

            #创建构建GraphFlow团队
            team = GraphFlow(
                participants=builder.get_participants(),
                graph=graph
            )


            self._analysis_team = team
            return team

        except Exception as e:
            logger.error(f"创建图片分析团队失败: {str(e)}")

    async def _prepare_multimodal_message(self, request: WebRequest)->MultiModalMessage:
        """
        准备多模态消息
        :param request: 请求参数
        :return: 多模态消息
        """
        try:
            #构建文本消息
            text_content = f"""
请分析以下UI界面截图：

**分析需求**: {request.test_description}
**附加说明**: {request.additional_context or '无'}

工作流程说明：
1. UI_Expert和Interaction_Analyst将并行分析界面
2. Quality_Reviewer将评估分析质量，决定是否需要重新分析
3. 通过质量审查后，MidScene_Expert将设计测试用例

请开始分析工作。
"""
            # 转换图片为AGImage对象
            ag_image = await self._convert_image_to_agimage(request)

            # 创建MultiModalMessage，参考官方示例格式
            multimodal_message = MultiModalMessage(
                content=[text_content, ag_image],
                source="user"
            )
            return multimodal_message
        except Exception as e:
            logger.error(f"准备多模态消息失败: {str(e)}")

    async def _convert_image_to_agimage(self, request: WebRequest) -> AGImage:
        """
        将WebRequest中的图片数据转换为AGImage对象
        
        Args:
            request: WebRequest对象，包含图片URL、base64数据或文件路径
            
        Returns:
            AGImage: 转换后的AGImage对象
            
        Raises:
            ValueError: 当没有图片数据时
            Exception: 图片处理过程中的其他错误
        """
        try:
            pil_image = None
            
            # 第一种情况：如果有图片URL，从URL下载图片
            if request.image_url:
                # 发送HTTP请求获取图片
                response = requests.get(request.image_url)
                # 检查HTTP响应状态，如果不是200会抛出异常
                response.raise_for_status()
                # 将响应内容转换为PIL图片对象
                pil_image = Image.open(BytesIO(response.content))
                
            # 第二种情况：如果有base64图片数据
            elif request.image_data:
                # 处理base64数据
                if request.image_data.startswith('data:image'):
                    # 移除data URI前缀（例如："data:image/png;base64,"）
                    # data URI格式：data:[<media type>][;base64],<data>
                    base64_data = request.image_data.split(',')[1]
                else:
                    # 如果不是data URI格式，直接使用原始base64数据
                    base64_data = request.image_data

                # 解码base64数据并创建PIL图片
                # base64.b64decode将base64字符串解码为二进制数据
                image_bytes = base64.b64decode(base64_data)
                # 将二进制数据转换为PIL图片对象
                pil_image = Image.open(BytesIO(image_bytes))
                
            else:
                # 第三种情况：没有提供任何图片数据，抛出异常
                raise ValueError("缺少图片数据或URL")
                
            # 将PIL图片对象转换为AGImage对象（AutoGen使用的图片格式）
            ag_image = AGImage(pil_image)
            # 记录转换成功的日志，包含图片尺寸信息
            logger.info(f"成功转换图片为AGImage，尺寸: {pil_image.size}")

            # 返回转换后的AGImage对象
            return ag_image

        except Exception as e:
            # 记录转换失败的日志
            logger.error(f"转换图片为AGImage失败: {str(e)}")
            # 重新抛出异常，让上层调用者处理
            raise

    async def _run_team_analysis(self, team:GraphFlow, multimodal_message:MultiModalMessage)->Dict[str, Any]:
        """
        运行团队分析
        :param team:
        :param multimodal_message:
        :return:
        """
        try:
            stream = team.run_stream(task=multimodal_message)
            message = []
            async for event in stream:
                # 流式消息
                if isinstance(event, ModelClientStreamingChunkEvent):
                    logger.info(f"接收到流式消息: {event.content}")
                    await self.send_message(content=event.content,region=MessageRegion.ANALYSIS,source=event.source)
                # 非流式消息 返回结果
                if isinstance(event, TaskResult):
                    messages=event.messages
                    continue
        except Exception as e:
            logger.error(f"团队分析失败: {str(e)}")

    async def send_response(self, content: str, is_final: bool = False,
                            result: Optional[Dict[str, Any]] = None,
                            region: Union[str, MessageRegion] = MessageRegion.PROCESS, source: str = None) -> None:
        """发送响应消息（兼容性方法）"""
        await self.send_message(content, "message", is_final, result, region, source)













