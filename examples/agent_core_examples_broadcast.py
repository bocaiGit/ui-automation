# -*- coding: utf-8 -*-
# 基于消息广播的方式实现的多智能体协同
import asyncio

from autogen_core import message_handler, MessageContext, SingleThreadedAgentRuntime, RoutedAgent, AgentId, \
    type_subscription, TopicId
from pydantic import BaseModel, Field
from pydantic.dataclasses import dataclass
from sympy.multipledispatch.dispatcher import source
from tenacity import sleep



class MessageA (BaseModel):
    task : str




class MessageB (BaseModel):
    task : str




@type_subscription("topicA")
class ImageAnalyzerAgent(RoutedAgent):
    """
    图片分析智能体
    """

    def __init__(self):
        super().__init__(description="图片分析智能体")

    @message_handler
    async def handle_my_message(self, message: MessageB, ctx: MessageContext) -> None:
        print("图片分析已完成")
        print(message.task)
        a = MessageA(task="开始生成测试用例222")
        # await self.send_message(a, AgentId("test_case_agent", "default"))
        # 类似工作流， 图片智能体分析完成后， 可以将分析结果发给测试用例智能体
        # 测试用例智能体收到图片分析结果后， 可以生成测试用例
        await self.publish_message(a, topic_id=TopicId(type="topicB",source="test_case_agent"))
        # 发送消息给测试用例智能体,通过广播的方式

@type_subscription("topicB")
class TestCaseAgent(RoutedAgent):
    """
    测试用例智能体
    """

    def __init__(self):
        super().__init__(description="测试用例智能体")

    @message_handler
    async def handle_my_message(self, message: MessageA, ctx: MessageContext) -> None:
        print("测试用例已生成")
        print(message.task)





async def main():
    runtime = SingleThreadedAgentRuntime()
    # 运行时环境
    await ImageAnalyzerAgent.register( runtime, "image_analyzer_agent", lambda: ImageAnalyzerAgent() )
    await TestCaseAgent.register( runtime, "test_case_agent", lambda: TestCaseAgent() )
    # 注册到SingleThreadedAgentRuntime中, 注册智能体到运行时环境

    runtime.start()
    # 启动运行时环境: 运行智能体
    b = MessageB(task="开始图片分析")
    # 通过广播的方式发送消息
    await runtime.publish_message(b, topic_id=TopicId(type="topicA",source="image_analyzer_agent"))
    # 由于上方限制了只能处理MessageB类型的消息, 所以这里必须这样传参数
    # type为topicA订阅主题， source为图片分析智能体名称


    # await runtime.send_message(b, AgentId("image_analyzer_agent", "default"))
    # # 由于上方限制了只能处理MessageB类型的消息, 所以这里必须这样传参数
    # # 发送消息给图片分析智能体
    # a = MessageA(task="开始生成测试用例")
    # await runtime.send_message(a, AgentId("test_case_agent", "default"))
    # await runtime.stop()
    # # 停止运行时环境: 停止运行智能体,这里是直接退出，因为上方的消息是异步执行，所以不会阻塞，就会直接退出，导致错误
    await runtime.stop_when_idle()
    # 停止运行时环境: 停止运行智能体,这里是等待所有任务完成再退出


asyncio.run(main())





