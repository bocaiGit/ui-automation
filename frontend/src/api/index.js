import request from '../utils/request';

export const login = (data) => {
  return request({
    url: '/auth/login', // 需要后端实现此接口
    method: 'post',
    data,
  });
};

export const getSmartTestResult = (data) => {
  return request({
    url: '/smart-test',
    method: 'post',
    data,
    // 如果是 SSE 或文件上传，可能需要特殊配置，这里作为普通请求示例
  });
};
