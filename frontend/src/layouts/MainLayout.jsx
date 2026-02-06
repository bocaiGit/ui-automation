import React, { useState } from 'react';
import { Layout, Menu, theme } from 'antd';
import {
  DesktopOutlined,
  PieChartOutlined,
  FileOutlined,
  UserOutlined,
  RobotOutlined,
  UnorderedListOutlined
} from '@ant-design/icons';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';

const { Header, Content, Footer, Sider } = Layout;

function getItem(label, key, icon, children) {
  return {
    key,
    icon,
    children,
    label,
  };
}

const items = [
  getItem('仪表盘', '/dashboard', <PieChartOutlined />),
  getItem('智能测试', 'smart-test', <DesktopOutlined />, [
    getItem('智能UI测试', '/smart-test/generate', <RobotOutlined />),
    getItem('测试用例列表', '/smart-test/list', <UnorderedListOutlined />),
  ]),
  getItem('用户管理', 'sub1', <UserOutlined />, [
    getItem('用户列表', '/users'),
    getItem('角色管理', '/roles'),
  ]),
  getItem('测试报告', '/reports', <FileOutlined />),
];

const MainLayout = () => {
  const [collapsed, setCollapsed] = useState(false);
  const {
    token: { colorBgContainer, borderRadiusLG },
  } = theme.useToken();
  const navigate = useNavigate();
  const location = useLocation();

  // 根据当前路径设置选中的菜单项
  const selectedKeys = [location.pathname];
  // 简单的 openKeys 逻辑，实际可能需要更复杂的匹配
  const defaultOpenKeys = ['smart-test', 'sub1'];

  const onMenuClick = (e) => {
    navigate(e.key);
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider collapsible collapsed={collapsed} onCollapse={(value) => setCollapsed(value)}>
        <div style={{ height: 32, margin: 16, background: 'rgba(255, 255, 255, 0.2)', borderRadius: 6 }} />
        <Menu 
          theme="dark" 
          defaultSelectedKeys={selectedKeys} 
          defaultOpenKeys={defaultOpenKeys}
          mode="inline" 
          items={items} 
          onClick={onMenuClick}
        />
      </Sider>
      <Layout>
        <Header style={{ padding: 0, background: colorBgContainer }} />
        <Content style={{ margin: '16px' }}>
          <div
            style={{
              padding: 24,
              minHeight: 360,
              background: colorBgContainer,
              borderRadius: borderRadiusLG,
            }}
          >
            <Outlet />
          </div>
        </Content>
        <Footer style={{ textAlign: 'center' }}>
          Smart UI Automation ©{new Date().getFullYear()} Created by Trae AI
        </Footer>
      </Layout>
    </Layout>
  );
};

export default MainLayout;
