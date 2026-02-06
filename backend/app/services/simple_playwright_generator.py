"""
简化版 Playwright 代码生成器
负责根据多模态分析结果生成 MidScene.js + Playwright 测试代码
"""
from autogen_core._routed_agent import RoutedAgent
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage, ModelClientStreamingChunkEvent
from autogen_agentchat.base import TaskResult
from autogen_core import message_handler, type_subscription, MessageContext, TopicId
from autogen_core import CancellationToken, RoutedAgent, type_subscription


from loguru import logger


from backend.app.core.model_factory import ModelFactory
from backend.app.core.web import WebMultimodalAnalysisResponse

# 默认输出目录：当前文件所在目录的父级目录 -> ui-testing-public -> e2e
# E:\Python\ui-automation\backend\app\services\simple_playwright_generator.py
# -> E:\Python\ui-automation\backend\app\ui-testing-public\e2e
CURRENT_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = CURRENT_DIR.parent / "ui-testing-public" / "e2e"

@type_subscription(topic_type="playwright_Agent")
class SimplePlaywrightGenerator(RoutedAgent):
    """简化版 Playwright 代码生成器"""

    def __init__(self, description: str = "Playwright代码生成智能体", output_dir: Optional[Path] = None):
        """
        初始化生成器
        :param description: 智能体描述
        :param output_dir: 代码生成输出目录，默认为 backend/app/ui-testing-public/e2e
        """
        super().__init__(description)
        self.output_dir = output_dir or DEFAULT_OUTPUT_DIR
        self.model_client = ModelFactory.get_model_client(model_name="deepseek")
        self.agent = self._create_agent()
        logger.info(f"SimplePlaywrightGenerator 初始化完成，输出目录: {self.output_dir}")

    def _create_agent(self) -> AssistantAgent:
        """创建代码生成智能体"""
        return AssistantAgent(
            name="simple_playwright_generator",
            system_message=self._build_prompt_template(),
            model_client=self.model_client,
            model_client_stream=True
        )

    def _build_prompt_template(self) -> str:
        """构建 Prompt 模板 (保留原始逻辑)"""
        return """
你是MidScene.js + Playwright测试代码生成专家，专门根据UI分析结果生成高质量的可直接运行的自动化测试代码。

## MidScene.js + Playwright 集成规范（基于官方文档）

### 核心概念
MidScene.js是基于AI的UI自动化测试框架，与Playwright完美集成：
- 官方文档: https://midscenejs.com/zh/integrate-with-playwright.html
- 核心优势: 无需传统选择器，使用AI理解页面内容
- 适用场景: Web应用端到端测试

### 标准fixture.ts（官方推荐）
```typescript
import { test as base } from "@playwright/test";
import type { PlayWrightAiFixtureType } from "@midscene/web/playwright";
import { PlaywrightAiFixture } from "@midscene/web/playwright";
import 'dotenv/config';

export const test = base.extend<PlayWrightAiFixtureType>(PlaywrightAiFixture({
  waitForNetworkIdleTimeout: 20000, // 可选，交互过程中等待网络空闲的超时时间
}));
```

### MidScene.js API（基于官方示例）

#### 1. 基础AI操作
```typescript
// ai/aiAction - 通用AI交互（推荐优先使用）
await ai('type "Headphones" in search box, hit Enter');
await ai('click the blue login button in top right corner');

// aiTap - 点击操作
await aiTap('搜索按钮');

// aiInput - 输入操作
await aiInput('Headphones', '搜索框');

// aiHover - 悬停操作
await aiHover('导航菜单');

// aiKeyboardPress - 键盘操作
await aiKeyboardPress('Enter');

// aiScroll - 滚动操作
await aiScroll({ direction: 'down', scrollType: 'untilBottom' }, '搜索结果列表');
```

#### 2. 查询操作
```typescript
// aiQuery - 结构化数据查询（注意格式）
const items = await aiQuery<Array<{itemTitle: string, price: number}>>(
  '{itemTitle: string, price: Number}[], find item in list and corresponding price'
);

// 特定类型查询
const price = await aiNumber('What is the price of the first headphone?');
const isExpensive = await aiBoolean('Is the price of the headphones more than 1000?');
const name = await aiString('What is the name of the first headphone?');
const location = await aiLocate('What is the location of the first headphone?');
```

#### 3. 验证和等待
```typescript
// aiWaitFor - 等待条件
await aiWaitFor('there is at least one headphone item on page');
await aiWaitFor('搜索结果列表已加载', { timeoutMs: 5000 });

// aiAssert - 断言验证
await aiAssert('There is a category filter on the left');
await aiAssert('页面顶部显示用户头像和用户名');
```

### 官方示例代码模板（基于ebay-search.spec.ts）
```typescript
import { expect } from "@playwright/test";
import { test } from "./fixture";

test.beforeEach(async ({ page }) => {
  page.setViewportSize({ width: 1280, height: 768 });
  await page.goto("https://www.ebay.com");
  await page.waitForLoadState("networkidle");
});

test("search headphone on ebay", async ({
  ai,
  aiQuery,
  aiAssert,
  aiWaitFor,
  aiNumber,
  aiBoolean,
  aiString,
  aiLocate,
}) => {
  // 👀 使用ai进行复合操作
  await ai('type "Headphones" in search box, hit Enter');

  // 👀 等待加载完成
  await aiWaitFor("there is at least one headphone item on page");

  // 👀 查询商品信息（注意格式）
  const items = await aiQuery<Array<{itemTitle: string, price: number}>>(
    "{itemTitle: string, price: Number}[], find item in list and corresponding price"
  );

  // 👀 特定类型查询
  const isMoreThan1000 = await aiBoolean("Is the price of the headphones more than 1000?");
  const price = await aiNumber("What is the price of the first headphone?");
  const name = await aiString("What is the name of the first headphone?");
  const location = await aiLocate("What is the location of the first headphone?");

  // 👀 验证结果
  console.log("headphones in stock", items);
  expect(items?.length).toBeGreaterThan(0);

  // 👀 AI断言
  await aiAssert("There is a category filter on the left");
});
```

## MidScene.js 最佳实践（基于官方指南）

### 1. 提示词优化
- ✅ 详细描述: "找到搜索框（搜索框的上方应该有区域切换按钮），输入'耳机'，敲回车"
- ❌ 简单描述: "搜'耳机'"
- ✅ 具体断言: "界面左侧有类目筛选功能"
- ❌ 模糊断言: "有筛选功能"

### 2. API使用策略
- **ai操作优先**: 用于复合操作，如 `ai('type "text" in input, click button')`
- **即时操作补充**: aiTap、aiInput等用于精确控制
- **查询格式标准**: aiQuery使用 `{field: type}[]` 格式

### 3. 数据查询格式
```typescript
// 正确格式（基于官方示例）
const items = await aiQuery<Array<{itemTitle: string, price: number}>>(
  "{itemTitle: string, price: Number}[], find item in list and corresponding price"
);

// 错误格式
const items = await aiQuery("获取商品列表");
```

### 4. 等待和验证
- 使用自然语言描述等待条件
- 断言使用具体的视觉描述
- 结合console.log输出调试信息

## 代码生成要求

### 1. **输出格式**
- 直接输出完整的TypeScript测试文件
- 不要包装在JSON或其他格式中
- 确保代码可以直接运行

### 2. **代码结构**
- 包含完整的import语句
- 使用test.beforeEach设置页面
- 测试函数包含所有必要的AI操作参数

### 3. **最佳实践**
- 优先使用ai进行复合操作
- 为aiQuery提供准确的TypeScript类型
- 添加适当的console.log用于调试
- 使用expect进行标准断言

### 4. **视觉描述**
- 基于界面可见内容而非DOM属性
- 包含位置、颜色、文本等特征
- 提供足够的上下文信息

请根据UI分析结果，严格按照官方示例格式生成可直接运行的MidScene.js + Playwright测试代码。
"""

    @message_handler
    async def handle_message(self, message: WebMultimodalAnalysisResponse, ctx: MessageContext) -> None:
        """
        执行代码生成任务（通过消息广播调用）
        :param message: UI分析结果数据 (WebMultimodalAnalysisResponse 类型)
        :param ctx: 消息上下文
        """
        try:
            # 1. 准备任务描述
            task_desc = self._prepare_task_description(message) 
            
            # 2. 运行 Agent
            logger.info("开始生成 Playwright 代码...")
            result_content = ""
            
            # 使用 run_stream 获取流式结果（虽然这里我们只关心最终结果，但保持与示例一致）
            # 或者直接使用 run() 如果不需要流式
            # 这里参考 agent_workflow，使用 run_stream 并收集内容
            async for event in self.agent.run_stream(task=task_desc):
                if isinstance(event, TextMessage):
                    result_content = event.content
                elif isinstance(event, TaskResult):
                    # 从 TaskResult 中获取最后的 TextMessage
                    # 通常 autogen_agentchat 的 AssistantAgent 会在 TaskResult 前发送 TextMessage
                    # 或者我们可以遍历 event.messages
                    pass

            # 3. 处理生成内容
            if not result_content:
                # 尝试再次确保内容获取，如果流式没捕获到，可能在 TaskResult.messages[-1].content
                # 简单起见，AssistantAgent run_stream 通常会 yield TextMessage
                pass
            
            # 解析代码块
            processed_result = self._process_generated_content(result_content)
            
            # 4. 保存文件
            file_paths = self._save_files(processed_result["test_content"])
            
            # 在消息广播模式下，不返回值，而是通过日志记录结果
            logger.info(f"Playwright 代码生成完成，文件路径: {file_paths}")
            logger.info(f"生成时间: {datetime.now().isoformat()}")

        except Exception as e:
            logger.error(f"代码生成失败: {e}")
            raise

    def _prepare_task_description(self, analysis_data: Any) -> str:
        """准备任务描述"""
        # 尝试提取 page_analysis，兼容对象或字典
        if hasattr(analysis_data, 'page_analysis'):
            page_analysis = analysis_data.page_analysis
            # page_analysis 是 Pydantic 对象，使用 getattr 获取属性
            if hasattr(page_analysis, '__dict__') or hasattr(page_analysis, 'model_fields'):
                # Pydantic 模型或普通对象
                title = getattr(page_analysis, 'page_title', None) or getattr(page_analysis, 'analysis_summary', 'Unknown Page')
                ui_elements = getattr(page_analysis, 'ui_elements', '') or ''
                user_flows = getattr(page_analysis, 'user_flows', '') or ''
                test_scenarios = getattr(page_analysis, 'test_scenarios', '') or ''
                # 尝试获取 main_content 作为补充
                main_content = getattr(page_analysis, 'main_content', '') or ''
            elif isinstance(page_analysis, dict):
                # 字典类型
                title = page_analysis.get('page_title', 'Unknown Page')
                ui_elements = page_analysis.get('ui_elements', '')
                user_flows = page_analysis.get('user_flows', '')
                test_scenarios = page_analysis.get('test_scenarios', '')
                main_content = page_analysis.get('main_content', '')
            else:
                title = "Unknown Page"
                ui_elements = str(page_analysis)
                user_flows = ""
                test_scenarios = ""
                main_content = ""
        elif isinstance(analysis_data, dict):
            # 假设直接传入了包含 page_analysis 的字典，或者直接就是扁平的结构
            page_analysis = analysis_data.get('page_analysis', analysis_data)
            if isinstance(page_analysis, dict):
                title = page_analysis.get('page_title', 'Unknown Page')
                ui_elements = page_analysis.get('ui_elements', '')
                user_flows = page_analysis.get('user_flows', '')
                test_scenarios = page_analysis.get('test_scenarios', '')
                main_content = page_analysis.get('main_content', '')
            else:
                 # 这种情况下可能无法解析，给个默认值
                title = "Unknown Page"
                ui_elements = str(analysis_data)
                user_flows = ""
                test_scenarios = ""
                main_content = ""
        else:
            # 字符串或其他
            return f"基于以下分析结果生成代码：\n{str(analysis_data)}"

        # 将列表转换为字符串（如果是列表的话）
        if isinstance(ui_elements, list):
            ui_elements = '\n'.join(str(item) for item in ui_elements)
        if isinstance(user_flows, list):
            user_flows = '\n'.join(str(item) for item in user_flows)
        if isinstance(test_scenarios, list):
            test_scenarios = '\n'.join(str(item) for item in test_scenarios)

        summary = f"""
## 页面基本信息
- **标题**: {title}

## 分析结果
### UI元素:
{ui_elements}
### 交互流程:
{user_flows}
### 测试场景:
{test_scenarios}

基于以上结果，请生成 MidScene.js + Playwright 测试脚本。
"""
        return summary

    def _process_generated_content(self, content: str) -> Dict[str, str]:
        """提取代码块"""
        code_blocks = re.findall(r'```(?:typescript|ts)\n(.*?)\n```', content, re.DOTALL)
        
        test_content = content
        if code_blocks:
            test_content = code_blocks[0]
            
        return {
            "test_content": test_content
        }

    def _save_files(self, test_content: str) -> Dict[str, str]:
        """保存文件到默认目录"""
        try:
            # 确保目录存在
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_generated_{timestamp}.spec.ts"
            file_path = self.output_dir / filename
            
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(test_content)
                
            logger.info(f"测试文件已保存: {file_path}")
            return {"test_file": str(file_path)}
            
        except Exception as e:
            logger.error(f"保存文件失败: {e}")
            return {}
