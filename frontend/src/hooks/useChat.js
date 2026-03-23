import { useState, useCallback, useRef } from 'react';
import { sendMessage as apiSend, loadConversation, newConversation } from '../services/api';

export function useChat() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const abortRef = useRef(null);

  const sendMessage = useCallback(async (question, selectedTables) => {
    if (!question.trim() || isLoading) return;

    // Add user message
    const userMsg = { role: 'user', content: question, timestamp: new Date().toISOString() };
    setMessages(prev => [...prev, userMsg]);
    setIsLoading(true);

    try {
      const result = await apiSend(question, selectedTables);

      const assistantMsg = {
        role: 'assistant',
        content: result.answer || '',
        sql_query: result.sql_query,
        data: result.data,
        visualization: result.visualization,
        error: result.error,
        timestamp: new Date().toISOString(),
      };

      setMessages(prev => [...prev, assistantMsg]);
    } catch (err) {
      const errorMsg = {
        role: 'assistant',
        content: `❌ Error: ${err.response?.data?.detail || err.message}`,
        timestamp: new Date().toISOString(),
        error: true,
      };
      setMessages(prev => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
    }
  }, [isLoading]);

  const loadChat = useCallback(async (id) => {
    try {
      setIsLoading(true);
      const data = await loadConversation(id);
      setMessages(data.messages || []);
      setConversationId(data.id);
    } catch (err) {
      console.error('Failed to load conversation:', err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const startNew = useCallback(async () => {
    try {
      const data = await newConversation();
      setMessages([]);
      setConversationId(data.id);
    } catch (err) {
      console.error('Failed to start new conversation:', err);
    }
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
    setConversationId(null);
  }, []);

  return { messages, isLoading, conversationId, sendMessage, loadChat, startNew, clearMessages };
}
