import React from 'react';
import { Table, Tag, Space, Button } from 'antd';

const columns = [
  {
    title: '用例ID',
    dataIndex: 'id',
    key: 'id',
  },
  {
    title: '标题',
    dataIndex: 'title',
    key: 'title',
  },
  {
    title: '状态',
    dataIndex: 'status',
    key: 'status',
    render: (_, { status }) => {
        let color = 'geekblue';
        if (status === 'passed') color = 'green';
        if (status === 'failed') color = 'volcano';
        return (
            <Tag color={color} key={status}>
                {status.toUpperCase()}
            </Tag>
        );
    },
  },
  {
    title: '创建时间',
    dataIndex: 'created_at',
    key: 'created_at',
  },
  {
    title: '操作',
    key: 'action',
    render: (_, record) => (
      <Space size="middle">
        <Button type="link">查看详情</Button>
        <Button type="link" danger>删除</Button>
      </Space>
    ),
  },
];

const data = [
  {
    key: '1',
    id: 'TC-001',
    title: '登录功能验证',
    status: 'passed',
    created_at: '2025-12-29 10:00:00',
  },
  {
    key: '2',
    id: 'TC-002',
    title: '商品搜索流程',
    status: 'draft',
    created_at: '2025-12-29 11:30:00',
  },
];

const TestCaseList = () => <Table columns={columns} dataSource={data} />;

export default TestCaseList;
