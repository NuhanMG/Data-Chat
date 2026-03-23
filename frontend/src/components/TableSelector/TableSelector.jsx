import { useState, useMemo } from 'react';
import './TableSelector.css';

export default function TableSelector({ tables = [], selectedTables = [], onSelectionChange }) {
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState(true);

  const filteredTables = useMemo(() => {
    if (!search.trim()) return tables;
    const q = search.toLowerCase();
    return tables.filter(t => t.name.toLowerCase().includes(q));
  }, [tables, search]);

  const toggleTable = (tableName) => {
    if (selectedTables.includes(tableName)) {
      onSelectionChange(selectedTables.filter(t => t !== tableName));
    } else {
      onSelectionChange([...selectedTables, tableName]);
    }
  };

  const removeTable = (tableName) => {
    onSelectionChange(selectedTables.filter(t => t !== tableName));
  };

  if (tables.length === 0) return null;

  return (
    <div className="table-selector">
      <div className="table-selector-header">
        <span className="table-selector-label">📋 Tables to be used:</span>
        <button className="table-selector-toggle" onClick={() => setExpanded(!expanded)}>
          {expanded ? '▲' : '▼'}
        </button>
      </div>

      {/* Selected chips */}
      {selectedTables.length > 0 && (
        <div className="table-chips">
          {selectedTables.map(name => (
            <span key={name} className="table-chip">
              {name}
              <button className="table-chip-remove" onClick={() => removeTable(name)}>×</button>
            </span>
          ))}
        </div>
      )}

      {expanded && (
        <>
          <div className="table-search-wrap">
            <span className="table-search-icon">🔍</span>
            <input
              className="table-search"
              type="text"
              placeholder="Search tables..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>

          <div className="table-dropdown">
            {filteredTables.length === 0 ? (
              <div className="table-empty">No tables found</div>
            ) : (
              filteredTables.map(table => (
                <div
                  key={table.name}
                  className={`table-option ${selectedTables.includes(table.name) ? 'selected' : ''}`}
                  onClick={() => toggleTable(table.name)}
                >
                  <span className="table-option-name">{table.name}</span>
                  <span className="table-option-meta">{table.row_count?.toLocaleString()} rows</span>
                </div>
              ))
            )}
          </div>
        </>
      )}

      {selectedTables.length === 0 && (
        <div className="table-empty" style={{ padding: '4px 0 0', fontSize: '11px' }}>
          💡 No tables selected — system will search all tables
        </div>
      )}
    </div>
  );
}
