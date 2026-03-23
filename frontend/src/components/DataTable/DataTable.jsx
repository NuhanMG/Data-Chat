import { useState, useMemo } from 'react';
import { exportData } from '../../services/api';
import './DataTable.css';

export default function DataTable({ data }) {
  const { columns, rows, total_rows, backend } = data;
  const [sortCol, setSortCol] = useState(null);
  const [sortDir, setSortDir] = useState('asc');
  const [expanded, setExpanded] = useState(true);

  const sortedRows = useMemo(() => {
    if (!sortCol) return rows;
    return [...rows].sort((a, b) => {
      const va = a[sortCol];
      const vb = b[sortCol];
      if (va == null) return 1;
      if (vb == null) return -1;
      if (typeof va === 'number' && typeof vb === 'number') {
        return sortDir === 'asc' ? va - vb : vb - va;
      }
      const sa = String(va).toLowerCase();
      const sb = String(vb).toLowerCase();
      return sortDir === 'asc' ? sa.localeCompare(sb) : sb.localeCompare(sa);
    });
  }, [rows, sortCol, sortDir]);

  const handleSort = (col) => {
    if (sortCol === col) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc');
    } else {
      setSortCol(col);
      setSortDir('asc');
    }
  };

  const handleExport = async (format) => {
    try {
      await exportData(format);
    } catch (err) {
      console.error('Export failed:', err);
    }
  };

  if (!columns || columns.length === 0) return null;

  return (
    <div className="data-table-container">
      <div className="data-table-header">
        <span className="data-table-info" onClick={() => setExpanded(!expanded)} style={{ cursor: 'pointer' }}>
          {expanded ? '▼' : '▶'} Data Preview ({total_rows?.toLocaleString() || rows.length} rows)
          {backend && <span style={{ marginLeft: 6, opacity: 0.6 }}>· {backend}</span>}
        </span>
        <div className="data-table-actions">
          <button onClick={() => handleExport('csv')}>📥 CSV</button>
          <button onClick={() => handleExport('excel')}>📥 Excel</button>
        </div>
      </div>

      {expanded && (
        <>
          <div className="data-table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  {columns.map(col => (
                    <th
                      key={col}
                      onClick={() => handleSort(col)}
                      className={sortCol === col ? 'sorted' : ''}
                    >
                      {col}
                      <span className="sort-icon">
                        {sortCol === col ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sortedRows.map((row, i) => (
                  <tr key={i}>
                    {columns.map(col => (
                      <td key={col} title={String(row[col] ?? '')}>
                        {row[col] != null ? String(row[col]) : '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {total_rows > rows.length && (
            <div className="data-table-footer">
              Showing {rows.length} of {total_rows?.toLocaleString()} rows
            </div>
          )}
        </>
      )}
    </div>
  );
}
