import { useState, Component } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import DataTable from '../DataTable/DataTable';
import ChartRenderer from '../ChartRenderer/ChartRenderer';
import './MessageBubble.css';

/* ── Generic Error Boundary for any child component ───── */
class SafeRender extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    console.error(`SafeRender caught error in ${this.props.label || 'component'}:`, error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '8px 12px', fontSize: 12, color: 'var(--text-tertiary)', fontStyle: 'italic' }}>
          ⚠️ Failed to render {this.props.label || 'component'}
        </div>
      );
    }
    return this.props.children;
  }
}

export default function MessageBubble({ message }) {
  const { role, content, sql_query, data, visualization, error } = message;

  const isUser = role === 'user';

  // Determine if we have valid visualization data
  const hasVisualization = visualization && visualization.figure_json &&
    (typeof visualization.figure_json === 'string'
      ? visualization.figure_json.length > 10
      : Object.keys(visualization.figure_json).length > 0);

  // Determine if we have valid table data
  const hasData = data && Array.isArray(data.rows) && data.rows.length > 0;

  return (
    <div className={`message-bubble ${role} ${error ? 'message-error' : ''}`}>
      <div className="message-avatar">
        {isUser ? '👤' : '🤖'}
      </div>
      <div className="message-body">
        {/* Main text content */}
        <div className="message-content">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{content || ''}</ReactMarkdown>
        </div>

        {/* SQL Query block */}
        {sql_query && <SqlBlock sql={sql_query} />}

        {/* Chart — wrapped in SafeRender for extra safety */}
        {hasVisualization && (
          <SafeRender label="chart">
            <ChartRenderer figureJson={visualization.figure_json} />
          </SafeRender>
        )}

        {/* Data table — wrapped in SafeRender */}
        {hasData && (
          <SafeRender label="data table">
            <DataTable data={data} />
          </SafeRender>
        )}

        {/* Timestamp */}
        {message.timestamp && (
          <div className="message-timestamp">
            {new Date(message.timestamp).toLocaleTimeString()}
          </div>
        )}
      </div>
    </div>
  );
}

function SqlBlock({ sql }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(sql);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="sql-block">
      <div className="sql-block-header">
        <span>SQL Query</span>
        <button className="sql-block-copy" onClick={handleCopy}>
          {copied ? '✓ Copied' : '📋 Copy'}
        </button>
      </div>
      <pre><code>{sql}</code></pre>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="message-bubble assistant">
      <div className="message-avatar">🤖</div>
      <div className="message-body">
        <div className="message-content">
          <div className="typing-indicator">
            <span className="typing-dot"></span>
            <span className="typing-dot"></span>
            <span className="typing-dot"></span>
          </div>
        </div>
      </div>
    </div>
  );
}
