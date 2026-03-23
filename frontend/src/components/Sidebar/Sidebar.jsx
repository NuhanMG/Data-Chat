import { useState, useEffect } from 'react';
import { getDatabases, getTables, getModels, initializeAgent, getConversations, deleteConversation } from '../../services/api';
import './Sidebar.css';

export default function Sidebar({ theme, onToggleTheme, onNewChat, onLoadChat, activeConvId, onTablesLoaded }) {
  const [databases, setDatabases] = useState([]);
  const [selectedDb, setSelectedDb] = useState('');
  const [models, setModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState('qwen2.5:7b');
  const [vectorDb, setVectorDb] = useState('./chroma_db_768dim');
  const [initStatus, setInitStatus] = useState(null);
  const [isInitializing, setIsInitializing] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(true);
  const [conversations, setConversations] = useState([]);

  // Load databases & models on mount
  useEffect(() => {
    getDatabases().then(d => {
      setDatabases(d.databases || []);
      if (d.databases?.length === 1) setSelectedDb(d.databases[0].name);
    }).catch(() => {});

    getModels().then(d => setModels(d.models || [])).catch(() => {});
    refreshConversations();
  }, []);

  const refreshConversations = () => {
    getConversations().then(d => setConversations(d.conversations || [])).catch(() => {});
  };

  // When DB changes, fetch tables
  useEffect(() => {
    if (selectedDb) {
      getTables(selectedDb).then(d => {
        onTablesLoaded?.(d.tables || []);
      }).catch(() => onTablesLoaded?.([]));
    }
  }, [selectedDb]);

  const handleInitialize = async () => {
    setIsInitializing(true);
    setInitStatus(null);
    try {
      const res = await initializeAgent({
        db_path: selectedDb,
        vector_db_path: vectorDb,
        model: selectedModel,
      });
      setInitStatus({ type: 'success', message: res.message });
      refreshConversations();
    } catch (err) {
      setInitStatus({ type: 'error', message: err.response?.data?.detail || err.message });
    } finally {
      setIsInitializing(false);
    }
  };

  const handleDelete = async (e, convId) => {
    e.stopPropagation();
    await deleteConversation(convId);
    refreshConversations();
    if (activeConvId === convId) onNewChat();
  };

  const handleNewChat = () => {
    onNewChat();
    refreshConversations();
  };

  const handleLoadChat = (conv) => {
    onLoadChat(conv.id);
  };

  return (
    <aside className="sidebar">
      {/* Header */}
      <div className="sidebar-header">
        <div className="sidebar-brand">
          <div className="sidebar-brand-icon">⚡</div>
          <h1>DataChat</h1>
        </div>
        <div className="sidebar-actions">
          <button className="btn-new-chat" onClick={handleNewChat}>
            <span>＋</span> New Chat
          </button>
          <button className="btn-theme-toggle" onClick={onToggleTheme} title="Toggle theme">
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
        </div>
      </div>

      {/* Settings */}
      <div className="sidebar-settings">
        <button className="settings-toggle" onClick={() => setSettingsOpen(!settingsOpen)}>
          ⚙️ Settings
          <span className={`chevron ${settingsOpen ? 'open' : ''}`}>▼</span>
        </button>
        <div className={`settings-content ${settingsOpen ? 'open' : ''}`}>
          <div className="form-group">
            <label>Database</label>
            <select value={selectedDb} onChange={e => setSelectedDb(e.target.value)}>
              <option value="">Select a database...</option>
              {databases.map(db => (
                <option key={db.name} value={db.name}>
                  {db.name} ({db.size_mb} MB)
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label>Vector DB Path</label>
            <input value={vectorDb} onChange={e => setVectorDb(e.target.value)} placeholder="./chroma_db_768dim" />
          </div>
          <div className="form-group">
            <label>Model</label>
            <select value={selectedModel} onChange={e => setSelectedModel(e.target.value)}>
              {models.map(m => (
                <option key={m.name} value={m.name}>{m.name}</option>
              ))}
            </select>
          </div>
          <button className="btn-initialize" onClick={handleInitialize} disabled={!selectedDb || isInitializing}>
            {isInitializing ? '⏳ Initializing...' : '🚀 Initialize Agent'}
          </button>
          {initStatus && (
            <div className={`init-status ${initStatus.type}`}>
              {initStatus.message}
            </div>
          )}
        </div>
      </div>

      {/* Conversation History */}
      <div className="sidebar-history-header">💬 Conversations</div>
      <div className="sidebar-history">
        {conversations.length === 0 ? (
          <div className="sidebar-empty">No conversations yet</div>
        ) : (
          conversations.map(conv => (
            <div
              key={conv.id}
              className={`conv-item ${activeConvId === conv.id ? 'active' : ''}`}
              onClick={() => handleLoadChat(conv)}
            >
              <span className="conv-item-icon">💬</span>
              <div className="conv-item-text">
                <div className="conv-item-title">{conv.title}</div>
                <div className="conv-item-date">
                  {new Date(conv.timestamp).toLocaleDateString()} · {conv.message_count} msgs
                </div>
              </div>
              <button className="conv-item-delete" onClick={e => handleDelete(e, conv.id)} title="Delete">
                🗑️
              </button>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
