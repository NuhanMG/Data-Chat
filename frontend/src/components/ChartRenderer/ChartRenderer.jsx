import { useRef, useEffect, useMemo, Component } from 'react';
import Plotly from 'plotly.js/dist/plotly.min.js';
import './ChartRenderer.css';

/* ── Error Boundary ─────────────────────────────────────── */
class ChartErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, info) {
    console.error('ChartRenderer crash caught:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="chart-error">
          <span className="chart-error-icon">⚠️</span>
          <p>Chart could not be rendered.</p>
          <button
            className="chart-error-retry"
            onClick={() => this.setState({ hasError: false, error: null })}
          >
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

/* ── Chart Renderer (uses Plotly.js directly) ───────────── */
function ChartPlot({ figureJson }) {
  const containerRef = useRef(null);

  const parsed = useMemo(() => {
    try {
      let fig = figureJson;
      // Handle string (possibly double-encoded)
      if (typeof fig === 'string') fig = JSON.parse(fig);
      if (typeof fig === 'string') fig = JSON.parse(fig);

      if (!fig || !fig.data || !Array.isArray(fig.data)) {
        console.warn('ChartRenderer: invalid figure data', fig);
        return null;
      }
      return fig;
    } catch (e) {
      console.error('Failed to parse chart JSON:', e);
      return null;
    }
  }, [figureJson]);

  useEffect(() => {
    if (!parsed || !containerRef.current) return;

    // Build theme-aware layout
    const layout = {
      ...(parsed.layout || {}),
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: {
        ...(parsed.layout?.font || {}),
        color: '#94a3b8', // a safe neutral gray that works on dark/light
      },
      autosize: true,
      // Removed hardcoded margins so Plotly can auto-scale for labels
    };

    const config = {
      responsive: true,
      displayModeBar: true,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
      displaylogo: false,
    };

    Plotly.react(containerRef.current, parsed.data, layout, config).catch((err) => {
      console.error('Plotly.react failed:', err);
    });

    // Cleanup on unmount
    return () => {
      if (containerRef.current) {
        Plotly.purge(containerRef.current);
      }
    };
  }, [parsed]);

  if (!parsed) return null;

  return (
    <div className="chart-container">
      <div ref={containerRef} style={{ width: '100%', height: '400px' }} />
    </div>
  );
}

/* ── Exported wrapper ───────────────────────────────────── */
export default function ChartRenderer({ figureJson }) {
  if (!figureJson) return null;

  return (
    <ChartErrorBoundary>
      <ChartPlot figureJson={figureJson} />
    </ChartErrorBoundary>
  );
}
