import { useRef, useEffect } from 'react';
import MessageBubble, { TypingIndicator } from '../MessageBubble/MessageBubble';
import MessageInput from '../MessageInput/MessageInput';
import './ChatArea.css';

const SUGGESTIONS = [
  "Show total records per table",
  "What are the top 10 entries?",
  "Visualize data distribution",
  "Show me a summary of all tables",
];

export default function ChatArea({ messages, isLoading, onSend, tables, selectedTables, onTableSelectionChange }) {
  const messagesEndRef = useRef(null);

  // Auto-scroll on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSuggestionClick = (text) => {
    onSend(text, selectedTables.length > 0 ? selectedTables : null);
  };

  return (
    <main className="chat-area">
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty">
            <div className="chat-empty-icon">💬</div>
            <h2>Welcome to DataChat</h2>
            <p>
              Ask questions about your data in natural language. I'll generate SQL queries, 
              create visualizations, and show you the results.
            </p>
            <div className="chat-empty-suggestions">
              {SUGGESTIONS.map((s, i) => (
                <button key={i} className="suggestion-chip" onClick={() => handleSuggestionClick(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg, i) => (
              <MessageBubble key={i} message={msg} />
            ))}
            {isLoading && <TypingIndicator />}
          </>
        )}
        <div ref={messagesEndRef} />
      </div>

      <MessageInput
        onSend={onSend}
        isLoading={isLoading}
        tables={tables}
        selectedTables={selectedTables}
        onTableSelectionChange={onTableSelectionChange}
      />
    </main>
  );
}
