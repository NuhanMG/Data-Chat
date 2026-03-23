import { useState, useRef, useEffect } from 'react';
import TableSelector from '../TableSelector/TableSelector';
import './MessageInput.css';

export default function MessageInput({ onSend, isLoading, tables, selectedTables, onTableSelectionChange }) {
  const [text, setText] = useState('');
  const textareaRef = useRef(null);

  // Auto-resize textarea
  useEffect(() => {
    const ta = textareaRef.current;
    if (ta) {
      ta.style.height = 'auto';
      ta.style.height = Math.min(ta.scrollHeight, 120) + 'px';
    }
  }, [text]);

  const handleSubmit = () => {
    if (!text.trim() || isLoading) return;
    onSend(text.trim(), selectedTables.length > 0 ? selectedTables : null);
    setText('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="message-input-wrapper">
      {/* Table selector above input */}
      <TableSelector
        tables={tables}
        selectedTables={selectedTables}
        onSelectionChange={onTableSelectionChange}
      />

      {/* Input area */}
      <div className="message-input-area" style={tables.length > 0 ? { borderRadius: '0 0 var(--radius-lg) var(--radius-lg)', borderTop: 'none' } : {}}>
        <div className="message-input-row">
          <textarea
            ref={textareaRef}
            className="message-textarea"
            value={text}
            onChange={e => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about your data..."
            rows={1}
            disabled={isLoading}
          />
          <button
            className="btn-send"
            onClick={handleSubmit}
            disabled={!text.trim() || isLoading}
            title="Send message"
          >
            {isLoading ? '⏳' : '➤'}
          </button>
        </div>
        <div className="input-hint">
          Press Enter to send · Shift+Enter for new line
        </div>
      </div>
    </div>
  );
}
