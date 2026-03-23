import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
});

// ---- Databases ----
export const getDatabases = () => api.get('/api/databases').then(r => r.data);
export const getTables = (dbName) => api.get(`/api/databases/${encodeURIComponent(dbName)}/tables`).then(r => r.data);

// ---- Models ----
export const getModels = () => api.get('/api/models').then(r => r.data);

// ---- Agent ----
export const initializeAgent = (payload) => api.post('/api/agent/initialize', payload).then(r => r.data);

// ---- Chat ----
export const sendMessage = (question, selectedTables = null) =>
  api.post('/api/chat', { question, selected_tables: selectedTables }).then(r => r.data);

// ---- Conversations ----
export const getConversations = () => api.get('/api/conversations').then(r => r.data);
export const loadConversation = (id) => api.get(`/api/conversations/${id}`).then(r => r.data);
export const deleteConversation = (id) => api.delete(`/api/conversations/${id}`).then(r => r.data);
export const newConversation = () => api.post('/api/conversations/new').then(r => r.data);

// ---- Export ----
export const exportData = async (format = 'csv') => {
  const response = await api.get(`/api/export/${format}`, { responseType: 'blob' });
  const ext = format === 'excel' ? 'xlsx' : format;
  const blob = new Blob([response.data]);
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `query_result.${ext}`;
  a.click();
  URL.revokeObjectURL(url);
};

export default api;
