import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import { Upload, Button, Input, Form, Typography, Card, Row, Col, Steps, message, Alert, Divider } from 'antd';
import { UploadOutlined, InboxOutlined, GlobalOutlined, LinkOutlined, PictureOutlined } from '@ant-design/icons';

const { Title, Text } = Typography;
const { Dragger } = Upload;
const { TextArea } = Input;

const SmartGenerate = () => {
  const [fileList, setFileList] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [logs, setLogs] = useState([]);
  const [generatedScript, setGeneratedScript] = useState('');
  const logContainerRef = useRef(null);

  // 自动滚动到底部
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  const fileToBase64 = (file) => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.readAsDataURL(file);
      reader.onload = () => resolve(reader.result);
      reader.onerror = error => reject(error);
    });
  };

  const onFinish = async (values) => {
    console.log('Received values of form: ', values);
    setAnalyzing(true);
    setLogs([]); // 清空日志
    setGeneratedScript(''); // 清空上次生成的脚本

    try {
      let imageData = null;
      if (fileList.length > 0) {
        imageData = await fileToBase64(fileList[0]);
      }

      const payload = {
        web_url: values.web_url,
        target_url: values.target_url,
        image_url: values.image_url,
        image_data: imageData,
        test_description: values.test_description,
        image_path: values.image_path, // 可选
        generate_formats: ["yaml"]
      };
      console.log('Request Payload:', payload);
      
      // 使用 axios 处理流式响应
      let buffer = '';
      let lastLength = 0;

      await axios.post('http://127.0.0.1:8001/api/smart-test', payload, {
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}`
        },
        onDownloadProgress: (progressEvent) => {
          const fullResponse = progressEvent.event.target.response;
          const newChunk = fullResponse.substring(lastLength);
          lastLength = fullResponse.length;

          buffer += newChunk;
          const lines = buffer.split('\n\n'); // SSE 事件通常以双换行符分隔
          buffer = lines.pop(); // 保留最后一个可能不完整的块

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const jsonStr = line.substring(6);
                const eventData = JSON.parse(jsonStr);
                setLogs(prev => [...prev, eventData]);
                
                // 如果是完成事件，提取最终脚本并格式化
                if (eventData.status === 'complete' && eventData.final_result) {
                    let finalContent = eventData.final_result;
                    try {
                        // 尝试移除可能存在的 markdown 代码块标记
                        if (typeof finalContent === 'string') {
                            const jsonMatch = finalContent.match(/```json\n([\s\S]*?)\n```/) || finalContent.match(/```\n([\s\S]*?)\n```/);
                            if (jsonMatch) {
                                finalContent = jsonMatch[1];
                            }
                            // 尝试解析并格式化 JSON
                            const parsed = JSON.parse(finalContent);
                            finalContent = JSON.stringify(parsed, null, 2);
                        }
                    } catch (e) {
                        console.warn('Failed to format final result JSON:', e);
                        // 如果解析失败，保留原始内容（可能是纯文本或 yaml）
                    }
                    setGeneratedScript(finalContent);
                }
              } catch (e) {
                console.error('JSON Parse Error:', e);
              }
            }
          }
        }
      });

    } catch (error) {
      console.error('Error:', error);
      message.error(`任务执行出错: ${error.message}`);
      setLogs(prev => [...prev, { agent: 'system', status: 'error', message: `错误: ${error.message}` }]);
    } finally {
      setAnalyzing(false);
    }
  };

  const uploadProps = {
    onRemove: (file) => {
      const index = fileList.indexOf(file);
      const newFileList = fileList.slice();
      newFileList.splice(index, 1);
      setFileList(newFileList);
    },
    beforeUpload: (file) => {
      setFileList([file]); // 限制为单文件，或者 [...fileList, file]
      return false;
    },
    fileList,
    maxCount: 1, // 暂时限制单文件
  };

  // 根据日志计算当前步骤
  const getCurrentStep = () => {
    if (logs.length === 0) return 0;
    const lastLog = logs[logs.length - 1];
    if (lastLog.status === 'complete') return 3;
    
    // 简单的映射逻辑，可以根据实际 agent 名称调整
    if (lastLog.agent === 'image_analysis_agent') return 1;
    if (lastLog.agent === 'element_analysis_agent' || lastLog.agent === 'interaction_analysis_agent') return 2;
    if (lastLog.agent === 'midscene_design_agent') return 3;
    if (lastLog.agent === 'code_generation_agent') return 3;
    
    return 1;
  };

  return (
    <div style={{ paddingBottom: '24px' }}>
      <Title level={3}>智能 UI 测试生成</Title>
      <Row gutter={24}>
        <Col span={12}>
          <Card title="1. 配置任务参数" bordered={false}>
            <Form onFinish={onFinish} layout="vertical">
              <Form.Item label="测试页面 URL (Web URL)" name="web_url">
                <Input prefix={<GlobalOutlined />} placeholder="请输入被测页面的 URL" />
              </Form.Item>
              
              <Form.Item label="目标 URL (Target URL)" name="target_url" tooltip="如果与测试页面不同，可填写">
                <Input prefix={<LinkOutlined />} placeholder="请输入目标 URL" />
              </Form.Item>

              <Form.Item label="图片来源 (三选一)" style={{ marginBottom: 0 }}>
                <Form.Item name="images" help="支持上传本地截图">
                    <Dragger {...uploadProps} listType="picture" height={120}>
                        <p className="ant-upload-drag-icon">
                            <InboxOutlined />
                        </p>
                        <p className="ant-upload-text">点击或拖拽上传截图</p>
                    </Dragger>
                </Form.Item>
                
                <Form.Item name="image_url" label="或 图片 URL">
                    <Input prefix={<PictureOutlined />} placeholder="请输入图片的远程 URL" />
                </Form.Item>

                 {/* image_path 通常用于后端已有文件，这里作为可选的高级参数，或者隐藏 */}
                 {/* <Form.Item name="image_path" label="或 服务器文件路径">
                    <Input placeholder="服务器上的绝对路径" />
                </Form.Item> */}
              </Form.Item>

              <Form.Item 
                label="测试需求描述" 
                name="test_description"
                rules={[{ required: true, message: '请输入测试需求描述' }]}
              >
                <TextArea rows={4} placeholder="例如：验证登录功能，输入正确的用户名和密码应跳转至首页；输入错误密码应提示错误信息。" />
              </Form.Item>

              <Form.Item>
                <Button type="primary" htmlType="submit" loading={analyzing} block size="large">
                  开始智能分析
                </Button>
              </Form.Item>
            </Form>
          </Card>
        </Col>
        
        <Col span={12}>
          <Card title="2. 智能体协作进度" bordered={false} style={{ marginBottom: 24 }}>
            <Steps
              direction="vertical"
              current={getCurrentStep()}
              items={[
                { title: '任务初始化', description: '准备工作流环境' },
                { title: '视觉理解', description: 'UI-TARS 分析页面结构与组件' },
                { title: '交互设计', description: '分析用户交互路径与元素功能' },
                { title: '用例生成', description: 'DeepSeek 生成 MidScene.js 测试代码' },
              ]}
            />
          </Card>
          
          <Card title="实时执行日志" bordered={false} bodyStyle={{ padding: 0 }}>
             <div 
                ref={logContainerRef}
                style={{ 
                    height: '300px', 
                    overflowY: 'auto', 
                    padding: '16px', 
                    backgroundColor: '#1e1e1e', 
                    color: '#e0e0e0',
                    fontFamily: 'Consolas, Monaco, monospace',
                    fontSize: '13px',
                    borderRadius: '0 0 8px 8px'
                }}
             >
                {logs.length === 0 && <div style={{ color: '#666', textAlign: 'center', marginTop: '40px' }}>暂无日志，请开始任务...</div>}
                {logs.map((log, index) => (
                    <div key={index} style={{ marginBottom: '8px', borderBottom: '1px solid #333', paddingBottom: '4px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: '#888', marginBottom: '2px' }}>
                            <span>[{log.agent || 'System'}]</span>
                            <span>{log.status?.toUpperCase()}</span>
                        </div>
                        <div style={{ whiteSpace: 'pre-wrap' }}>
                            {log.message}
                        </div>
                    </div>
                ))}
                {analyzing && (
                    <div style={{ color: '#4caf50', marginTop: '10px' }}>
                        <span className="typing-cursor">_</span> 正在处理中...
                    </div>
                )}
             </div>
          </Card>
        </Col>
      </Row>

      {/* 新增生成结果展示框 - 全宽显示 */}
      <Row gutter={24} style={{ marginTop: 24 }}>
        <Col span={24}>
          <Card title="生成结果 (MidScene.js Script)" bordered={false}>
             <TextArea 
                value={generatedScript}
                rows={12}
                placeholder="任务完成后，生成的测试脚本将显示在这里..."
                style={{ fontFamily: 'Consolas, Monaco, monospace', backgroundColor: '#f5f5f5' }}
                readOnly
             />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default SmartGenerate;
