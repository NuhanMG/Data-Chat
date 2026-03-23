import { useState, useCallback, useEffect } from 'react';
import { useTheme } from './hooks/useTheme';
import { useChat } from './hooks/useChat';
import { getConversations } from './services/api';
import Sidebar from './components/Sidebar/Sidebar';
import ChatArea from './components/ChatArea/ChatArea';
import './App.css';

export default function App() {
  const { theme, toggleTheme } = useTheme();
  const { messages, isLoading, conversationId, sendMessage, loadChat, startNew, clearMessages } = useChat();

  const [tables, setTables] = useState([]);
  const [selectedTables, setSelectedTables] = useState([]);

  // Auto-load latest conversation on mount
  useEffect(() => {
    let mounted = true;
    const initChat = async () => {
      try {
        const data = await getConversations();
        if (mounted) {
          if (data.conversations && data.conversations.length > 0) {
            // Conversations are sorted by backend, [0] is most recent
            await loadChat(data.conversations[0].id);
          } else {
            // No history, start fresh
            await startNew();
          }
        }
      } catch (err) {
        console.error("Failed to fetch conversations on load:", err);
      }
    };
    initChat();
    return () => { mounted = false; };
  }, [loadChat, startNew]);

  const handleNewChat = useCallback(async () => {
    await startNew();
    setSelectedTables([]);
  }, [startNew]);

  const handleLoadChat = useCallback(async (id) => {
    await loadChat(id);
  }, [loadChat]);

  const handleTablesLoaded = useCallback((loadedTables) => {
    setTables(loadedTables);
    setSelectedTables([]);
  }, []);

  return (
    <div className="app-layout">
      <Sidebar
        theme={theme}
        onToggleTheme={toggleTheme}
        onNewChat={handleNewChat}
        onLoadChat={handleLoadChat}
        activeConvId={conversationId}
        onTablesLoaded={handleTablesLoaded}
      />
      <ChatArea
        messages={messages}
        isLoading={isLoading}
        onSend={sendMessage}
        tables={tables}
        selectedTables={selectedTables}
        onTableSelectionChange={setSelectedTables}
      />
    </div>
  );
}
