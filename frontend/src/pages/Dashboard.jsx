import React from 'react';
import { Typography } from 'antd';

const { Title, Paragraph } = Typography;

const Dashboard = () => {
  return (
    <div>
      <Title level={2}>欢迎使用智能 UI 自动化平台</Title>
      <Paragraph>
        在这里，您可以利用 AI 驱动的工具来自动生成和管理 UI 测试用例。
      </Paragraph>
      <Paragraph>
        请从左侧菜单选择 <b>智能测试</b> 开始您的体验。
      </Paragraph>
    </div>
  );
};

export default Dashboard;
