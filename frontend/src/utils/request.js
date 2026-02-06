import axios from 'axios';
import { message } from 'antd';

const instance = axios.create({
  baseURL: 'http://localhost:8000/api', // 默认后端地址
  timeout: 10000,
});

// 请求拦截器
instance.interceptors.request.use(
  (config) => {
    // 可以在这里添加 Token
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
instance.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    if (error.response) {
      const { status, data } = error.response;
      message.error(data.detail || `请求失败 (${status})`);
      
      if (status === 401) {
        // 未授权，跳转登录
        // window.location.href = '/login';
      }
    } else {
      message.error('网络连接异常');
    }
    return Promise.reject(error);
  }
);

export default instance;
