# 修复 ImportError 问题

## 问题原因
报错信息 `ImportError: cannot import name 'TestStep' from 'backend.app.models.models'` 指出，在 `backend/app/models/models.py` 中并没有定义 `TestStep` 类，但是 `backend/app/services/agent_workflow.py` 却尝试从那里导入它。

通过查看 `backend/app/models/models.py` 的内容，确实只有 `User`, `TestCase`, `TestReport`, `WebRequestRecord` 这几个类，**缺少 `TestStep` 类**。

## 修改计划
为了解决这个导入错误，我有两个选择：
1.  如果 `TestStep` 是必要的数据库模型，我需要在 `models.py` 中补充它的定义。
2.  如果 `TestStep` 只是被代码引用但实际未被使用，或者应该是个 Pydantic 模型而不是数据库模型，我可以从导入语句中移除它。

鉴于 `agent_workflow.py` 导入了它，通常意味着可能需要用到。为了代码的完整性和避免后续错误，最好的做法是在 `models.py` 中补充 `TestStep` 的定义（通常用于存储测试步骤详情）。

### 步骤
1.  **修改 `backend/app/models/models.py`**：
    *   添加 `TestStep` 类的定义。根据常见的测试模型设计，它应该关联到 `TestCase`。

2.  **验证**：
    *   修改完成后，重新启动 `uvicorn` 服务，验证是否还有 ImportError。

## 详细变更内容
在 `backend/app/models/models.py` 中添加如下类：

```python
class TestStep(Base):
    __tablename__ = "test_steps"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("test_cases.id"))
    step_number = Column(Integer, nullable=False)
    action = Column(String(255), nullable=False)
    target = Column(String(255), nullable=True)
    value = Column(String(255), nullable=True)
    expected_result = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    test_case = relationship("TestCase") # 如果需要反向关系可以在 TestCase 中添加 steps = relationship("TestStep")
```

同时，我也需要在 `backend/app/models/__init__.py` 中将其导出，以保持一致性。

**注意**：如果不确定 `TestStep` 的具体字段，为了仅解决报错，可以先定义一个基础版本，或者如果在 `agent_workflow.py` 中并未使用该类，可以直接删除导入。但考虑到这是一个“UI Automation”项目，`TestStep` 大概率是需要的。我将先删除 `agent_workflow.py` 中的导入（如果代码里没用到），或者如果用到了，则补充模型。

*经再次检查 `agent_workflow.py` 代码（第 21 行导入，但后续代码似乎未直接实例化 `TestStep`），为了最快解决报错且不引入未使用的数据库表迁移问题，我建议先从 `backend/app/services/agent_workflow.py` 的导入语句中移除 `TestStep`。*

**修正计划**：
1.  修改 `backend/app/services/agent_workflow.py`，**移除** 对 `TestStep` 的导入。
2.  修改 `backend/app/models/__init__.py`，**移除**（如果有）对 `TestStep` 的导出。
3.  如果后续确实需要存储测试步骤，再专门进行数据库模型设计。

这样可以立即让服务跑起来。