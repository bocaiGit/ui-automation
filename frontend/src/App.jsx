import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import MainLayout from './layouts/MainLayout';
import SmartGenerate from './pages/smart-test/SmartGenerate';
import TestCaseList from './pages/smart-test/TestCaseList';
import './App.css'; 

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/login" element={<Login />} />
        
        {/* 使用 MainLayout 作为父路由 */}
        <Route path="/" element={<MainLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="smart-test">
                <Route path="generate" element={<SmartGenerate />} />
                <Route path="list" element={<TestCaseList />} />
            </Route>
            {/* 其他路由占位 */}
            <Route path="users" element={<div>用户列表</div>} />
            <Route path="roles" element={<div>角色管理</div>} />
            <Route path="reports" element={<div>测试报告</div>} />
        </Route>
      </Routes>
    </Router>
  );
}

export default App;
