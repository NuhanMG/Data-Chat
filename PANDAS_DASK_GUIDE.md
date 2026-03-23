# Pandas & Dask Data Processing Guide

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [DataFrameFactory Class](#3-dataframefactory-class)
4. [Intelligent Routing System](#4-intelligent-routing-system)
5. [Row Count Estimation](#5-row-count-estimation)
6. [Data Loading Strategies](#6-data-loading-strategies)
7. [Dask Partitioning](#7-dask-partitioning)
8. [Conversion & Materialization](#8-conversion--materialization)
9. [Integration with QueryAgent](#9-integration-with-queryagent)
10. [Visualization Compatibility](#10-visualization-compatibility)
11. [Helper Functions](#11-helper-functions)
12. [Performance Considerations](#12-performance-considerations)
13. [Developer Guide](#13-developer-guide)

---

## 1. Overview

### What is This Module?

The `dataframe_factory.py` module provides **intelligent data processing** that automatically chooses between:

- **Pandas**: For small to medium datasets (fast, in-memory)
- **Dask**: For large datasets (parallel, lazy evaluation)

This enables the system to handle anything from 100 rows to 10+ million rows seamlessly.

### Why Dual Backend?

| Scenario | Pandas | Dask |
|----------|--------|------|
| < 100K rows | ✅ Best choice | ❌ Overhead not worth it |
| 100K - 10M rows | ⚠️ May be slow | ✅ Good performance |
| > 10M rows | ❌ Memory issues | ✅ Scales well |
| Complex operations | ✅ Full API | ⚠️ Limited API |
| Visualization | ✅ Direct use | ⚠️ Needs conversion |

### Key Concept: Unified DataFrame

```python
# Type alias - can be either Pandas or Dask
UnifiedDataFrame = Union[pd.DataFrame, dd.DataFrame]
```

All functions accept and return `UnifiedDataFrame`, making the backend transparent to the rest of the application.

---













## 2. Architecture

### 2.1 Module Structure

```mermaid
flowchart TB
    subgraph "dataframe_factory.py"
        DFF[DataFrameFactory Class]
        CF[Convenience Functions]
        CACHE[Row Count Cache]
    end
    
    subgraph "External Dependencies"
        PD[pandas]
        DD[dask.dataframe]
        SQL[sqlite3]
    end
    
    subgraph "Consumers"
        QA[QueryAgentEnhanced]
        UI[app_gradio_enhanced.py]
    end
    
    DFF --> PD
    DFF --> DD
    DFF --> SQL
    CF --> DFF
    QA --> CF
    UI --> CF
```

### 2.2 Class Hierarchy

```mermaid
classDiagram
    class DataFrameFactory {
        +int SMALL_DATA_THRESHOLD
        +int MEDIUM_DATA_THRESHOLD
        +int DASK_PARTITIONS
        +bool ENABLE_DASK
        +estimate_row_count(sql, conn) int
        +from_sql(sql, conn, **kwargs) UnifiedDataFrame
        +to_pandas(df) pd.DataFrame
        +is_dask(df) bool
        +is_pandas(df) bool
        +get_length(df) int
        +get_columns(df) List[str]
        +head(df, n) pd.DataFrame
        +copy(df) UnifiedDataFrame
        +empty_check(df) bool
        +get_dtypes(df) pd.Series
        +select_dtypes(df, include, exclude) UnifiedDataFrame
        -_load_with_dask(sql, conn, estimated_rows) dd.DataFrame
        -_load_with_dask_optimized(sql, conn, estimated_rows) dd.DataFrame
    }
    
    class ConvenienceFunctions {
        +from_sql(sql, conn) UnifiedDataFrame
        +to_pandas(df) pd.DataFrame
        +ensure_pandas(df, max_rows) pd.DataFrame
        +get_backend_name(df) str
        +get_info(df) dict
    }
    
    DataFrameFactory <.. ConvenienceFunctions : uses
```











---

## 3. DataFrameFactory Class

### 3.1 Configuration Constants

```python
class DataFrameFactory:
    # Threshold configuration
    SMALL_DATA_THRESHOLD = 100_000      # < 100K rows → Pandas
    MEDIUM_DATA_THRESHOLD = 10_000_000  # 100K-10M rows → Dask optimized
    DASK_PARTITIONS = 8                 # Default partitions for large data
    
    # Feature flag
    ENABLE_DASK = True                  # Can disable Dask globally
```

### 3.2 Threshold Explanation

```mermaid
flowchart LR
    subgraph "Data Size Categories"
        A[0 - 100K rows]
        B[100K - 10M rows]
        C[10M+ rows]
    end
    
    subgraph "Backend Assignment"
        D[Pandas]
        E[Dask Optimized<br/>2-4 partitions]
        F[Dask Full<br/>8+ partitions]
    end
    
    A -->|Small| D
    B -->|Medium| E
    C -->|Large| F
    
    style D fill:#90EE90
    style E fill:#FFD700
    style F fill:#FF6347
```

### 3.3 Why These Thresholds?

| Threshold | Value | Rationale |
|-----------|-------|-----------|
| SMALL | 100,000 | Pandas handles this instantly; Dask overhead unnecessary |
| MEDIUM | 10,000,000 | Dask helps but fewer partitions = less overhead |
| PARTITIONS | 8 | Good balance for parallelism on most machines |

---





















## 4. Intelligent Routing System

### 4.1 Routing Decision Flow

```mermaid
flowchart TD
    A[SQL Query] --> B{Dask Enabled?}
    B -->|No| C[Use Pandas]
    B -->|Yes| D{force_pandas?}
    D -->|Yes| C
    D -->|No| E{Has params?}
    E -->|Yes| C
    E -->|No| F[Estimate Row Count]
    F --> G{rows > 10M?}
    G -->|Yes| H[Dask Full Mode]
    G -->|No| I{rows > 100K?}
    I -->|Yes| J[Dask Optimized Mode]
    I -->|No| C
    
    C --> K[Return pd.DataFrame]
    H --> L[Return dd.DataFrame]
    J --> L
```

### 4.2 The `from_sql` Method

```python
@classmethod
def from_sql(
    cls, 
    sql: str, 
    conn: sqlite3.Connection,
    force_pandas: bool = False,    # Force Pandas regardless of size
    force_dask: bool = False,      # Force Dask regardless of size
    params: tuple = None           # SQL parameters
) -> UnifiedDataFrame:
```

#### Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `sql` | str | required | SQL query to execute |
| `conn` | Connection | required | SQLite database connection |
| `force_pandas` | bool | False | Override routing to always use Pandas |
| `force_dask` | bool | False | Override routing to always use Dask |
| `params` | tuple | None | SQL query parameters (triggers Pandas) |

#### Return Value

Returns `UnifiedDataFrame` - either `pd.DataFrame` or `dd.DataFrame` based on routing decision.

### 4.3 Routing Logic Implementation

```python
def from_sql(cls, sql, conn, force_pandas=False, force_dask=False, params=None):
    start_time = time.time()
    
    # RULE 1: Global Dask disable
    if not cls.ENABLE_DASK:
        logger.info("Dask disabled globally, using Pandas")
        return pd.read_sql_query(sql, conn)
    
    # RULE 2: Manual Pandas override
    if force_pandas:
        logger.info("🐼 Forcing Pandas backend (manual override)")
        return pd.read_sql_query(sql, conn, params=params)
    
    # RULE 3: Parameterized queries always use Pandas
    if params:
        logger.info("🐼 Using Pandas for parameterized query")
        return pd.read_sql_query(sql, conn, params=params)
    
    # RULE 4: Estimate data size
    estimated_rows = cls.estimate_row_count(sql, conn)
    logger.info(f"📊 Estimated row count: {estimated_rows:,}")
    
    # RULE 5: Route based on size
    if force_dask or estimated_rows > cls.MEDIUM_DATA_THRESHOLD:
        result = cls._load_with_dask(sql, conn, estimated_rows)
        backend = "Dask (large)"
    elif estimated_rows > cls.SMALL_DATA_THRESHOLD:
        result = cls._load_with_dask_optimized(sql, conn, estimated_rows)
        backend = "Dask (medium)"
    else:
        result = pd.read_sql_query(sql, conn)
        backend = "Pandas"
    
    duration = time.time() - start_time
    logger.info(f"✅ Data loaded in {duration:.2f}s using {backend}")
    
    return result
```

---

## 5. Row Count Estimation

### 5.1 Why Estimate Instead of Count?

Executing `SELECT COUNT(*)` on large datasets can be slow. The system uses **fast estimation** strategies:

```mermaid
flowchart TD
    A[SQL Query] --> B{Cached?}
    B -->|Yes| C[Return Cached Count]
    B -->|No| D{Has LIMIT?}
    D -->|Yes| E[Use LIMIT value]
    D -->|No| F{Has GROUP BY?}
    F -->|Yes| G[Estimate ~500 rows]
    F -->|No| H{sqlite_stat1 available?}
    H -->|Yes| I[Use Statistics]
    H -->|No| J{Simple table query?}
    J -->|Yes| K[Fast COUNT on table]
    J -->|No| L[Full Subquery COUNT]
    
    E --> M[Cache & Return]
    G --> M
    I --> M
    K --> M
    L --> M
```

### 5.2 Estimation Strategies

#### Strategy 1: Use LIMIT Clause

```python
# If query has LIMIT, that's our answer
limit_match = re.search(r'LIMIT\s+(\d+)', clean_sql, re.IGNORECASE)
if limit_match:
    estimate = int(limit_match.group(1))  # e.g., "LIMIT 100" → 100
```

#### Strategy 2: Aggregation Heuristic

```python
# GROUP BY queries typically return < 1000 rows
if 'GROUP BY' in clean_sql:
    estimate = 500  # Conservative estimate
```

#### Strategy 3: SQLite Statistics

```python
# Use sqlite_stat1 table (populated by ANALYZE command)
cursor.execute(f"SELECT stat FROM sqlite_stat1 WHERE tbl='{table_name}' LIMIT 1")
stat_row = cursor.fetchone()
if stat_row:
    estimate = int(stat_row[0].split()[0])  # First number is row count
```

#### Strategy 4: Fast Table Count

```python
# For simple queries without JOINs, count the table directly
cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
estimate = cursor.fetchone()[0]

# Apply WHERE clause heuristic (assume 25% selectivity)
if 'WHERE' in clean_sql:
    estimate = estimate // 4
```

#### Strategy 5: Subquery Count (Fallback)

```python
# Last resort: Wrap query and count
count_sql = f"SELECT COUNT(*) FROM ({sql}) AS subquery"
result = cursor.execute(count_sql).fetchone()
estimate = result[0]
```

### 5.3 Caching System

```python
# Global cache to avoid repeated estimations
_row_count_cache = {}

def estimate_row_count(sql, conn):
    # Create cache key from SQL hash
    sql_hash = hashlib.md5(sql.encode()).hexdigest()
    
    if sql_hash in _row_count_cache:
        logger.info(f"📊 Using cached row estimate: {cached:,}")
        return _row_count_cache[sql_hash]
    
    # ... estimation logic ...
    
    # Cache the result
    _row_count_cache[sql_hash] = estimate
    return estimate
```

---

## 6. Data Loading Strategies

### 6.1 Pandas Loading (Small Data)

```python
# Simple, direct loading
result = pd.read_sql_query(sql, conn)
```

**When Used:**
- Data < 100K rows
- Parameterized queries
- `force_pandas=True`
- Dask disabled globally

**Advantages:**
- No overhead
- Full Pandas API
- Immediate execution












### 6.2 Dask Optimized Loading (Medium Data)

```python
@classmethod
def _load_with_dask_optimized(cls, sql, conn, estimated_rows):
    """For 100K - 10M rows"""
    logger.info(f"⚡ Using optimized Dask backend (medium dataset)")
    
    # Load to Pandas first
    pandas_df = pd.read_sql_query(sql, conn)
    
    # Use fewer partitions (2-4)
    partition_count = max(2, min(4, len(pandas_df) // 50_000))
    
    # Convert to Dask
    dask_df = dd.from_pandas(pandas_df, npartitions=partition_count)
    logger.info(f"🔧 Created Dask DataFrame with {partition_count} partitions")
    
    return dask_df
```

**When Used:**
- Data between 100K and 10M rows

**Partition Calculation:**
- Target: ~50,000 rows per partition
- Minimum: 2 partitions
- Maximum: 4 partitions

### 6.3 Dask Full Loading (Large Data)

```python
@classmethod
def _load_with_dask(cls, sql, conn, estimated_rows):
    """For > 10M rows"""
    logger.info(f"🚀 Using Dask backend (large dataset: {estimated_rows:,} rows)")
    
    # Load to Pandas first (SQLite limitation)
    pandas_df = pd.read_sql_query(sql, conn)
    
    # More partitions for large data
    partition_count = min(
        cls.DASK_PARTITIONS * 2,  # Up to 16 partitions
        max(1, len(pandas_df) // 100_000)  # ~100K rows per partition
    )
    
    dask_df = dd.from_pandas(pandas_df, npartitions=partition_count)
    logger.info(f"🔧 Created Dask DataFrame with {partition_count} partitions")
    
    return dask_df
```

**When Used:**
- Data > 10M rows
- `force_dask=True`

**Partition Calculation:**
- Target: ~100,000 rows per partition
- Maximum: 16 partitions (DASK_PARTITIONS × 2)

---



















## 7. Dask Partitioning

### 7.1 What Are Partitions?

A Dask DataFrame is split into multiple **partitions**, each holding a subset of the data:

```mermaid
flowchart LR
    subgraph "Dask DataFrame (1M rows)"
        P1[Partition 1<br/>250K rows]
        P2[Partition 2<br/>250K rows]
        P3[Partition 3<br/>250K rows]
        P4[Partition 4<br/>250K rows]
    end
    
    subgraph "Parallel Processing"
        W1[Worker 1] --> P1
        W2[Worker 2] --> P2
        W3[Worker 3] --> P3
        W4[Worker 4] --> P4
    end
```

### 7.2 Partition Count Strategy

| Data Size | Rows per Partition | Total Partitions |
|-----------|-------------------|------------------|
| 100K - 200K | 50K | 2-4 |
| 200K - 500K | 50K-100K | 2-5 |
| 500K - 1M | 100K | 5-10 |
| 1M - 5M | 100K | 10-16 |
| 5M+ | 100K | 16 (max) |

### 7.3 Why Limit Partitions?

Too many partitions create overhead:

```
More partitions = More scheduling overhead + More memory fragmentation
Fewer partitions = Larger chunks + Simpler coordination
```

The system caps at 16 partitions for practical optimization.

---


















## 8. Conversion & Materialization

### 8.1 The Problem

- Dask DataFrames are **lazy** - operations don't execute until `.compute()` is called
- Plotly and many Pandas operations need **materialized** (actual) data
- Multiple `.compute()` calls waste time





### 8.2 Single Materialization Strategy

In `QueryAgentEnhanced._process_new_query()`:

```python
# Execute query with automatic Pandas/Dask routing
df = from_sql(final_sql, self.conn)
logger.info(f"📊 DataFrame backend: {get_backend_name(df)}")

# OPTIMIZATION: Materialize Dask DataFrames ONCE
if DataFrameFactory.is_dask(df):
    logger.info("📦 Materializing Dask DataFrame once for reuse")
    df = df.compute()  # Convert to Pandas ONCE
    logger.info(f"✅ Materialized to Pandas: {len(df):,} rows")
```

### 8.3 Materialization Flow

```mermaid
sequenceDiagram
    participant QA as QueryAgent
    participant DFF as DataFrameFactory
    participant DASK as Dask
    participant PD as Pandas
    
    QA->>DFF: from_sql(query)
    DFF->>DASK: Create dd.DataFrame
    DASK-->>DFF: Lazy DataFrame
    DFF-->>QA: dd.DataFrame (lazy)
    
    QA->>QA: Check is_dask(df)
    QA->>DASK: df.compute()
    DASK->>DASK: Execute all partitions
    DASK-->>PD: Combine results
    PD-->>QA: pd.DataFrame (materialized)
    
    Note over QA: All further operations<br/>use Pandas DataFrame
```

### 8.4 Conversion Functions

#### `to_pandas(df)`

```python
@staticmethod
def to_pandas(df: UnifiedDataFrame) -> pd.DataFrame:
    """Convert any DataFrame type to Pandas."""
    if isinstance(df, dd.DataFrame):
        logger.debug("Converting Dask DataFrame to Pandas")
        return df.compute()
    return df
```

#### `ensure_pandas(df, max_rows)`

```python
def ensure_pandas(df: UnifiedDataFrame, max_rows: Optional[int] = None) -> pd.DataFrame:
    """
    Ensure Pandas DataFrame, optionally limiting rows.
    KEY function for visualization and display.
    """
    if isinstance(df, dd.DataFrame):
        total_rows = len(df)
        if max_rows and total_rows > max_rows:
            logger.info(f"📉 Sampling {max_rows} rows from {total_rows:,} total (Dask)")
            return df.head(max_rows, npartitions=-1)
        return df.compute()
    
    # Already Pandas
    if max_rows and len(df) > max_rows:
        logger.info(f"📉 Limiting to {max_rows} rows from {len(df):,} total (Pandas)")
        return df.head(max_rows)
    return df
```

---












## 9. Integration with QueryAgent

### 9.1 Import Structure

```python
# In QueryAgent_Ollama_Enhanced.py
from dataframe_factory import (
    from_sql,           # Main loading function
    ensure_pandas,      # Conversion for viz/display
    DataFrameFactory,   # Class for type checks
    UnifiedDataFrame,   # Type hint
    get_backend_name    # Logging helper
)
```

### 9.2 Query Execution Flow

```mermaid
flowchart TD
    A[SQL Query Ready] --> B[from_sql]
    B --> C{Which backend?}
    C -->|Pandas| D[pd.DataFrame]
    C -->|Dask| E[dd.DataFrame]
    
    D --> F[Check is_dask]
    E --> F
    
    F -->|Is Dask| G[df.compute]
    F -->|Is Pandas| H[Use directly]
    
    G --> I[Materialized pd.DataFrame]
    
    I --> J[Parallel Tasks]
    H --> J
    
    subgraph "Parallel Execution"
        J --> K[_generate_answer]
        J --> L[_should_visualize]
    end
    
    K --> M[Combine Results]
    L --> M
```

### 9.3 Usage in Answer Generation

```python
def _generate_answer(self, question, df: UnifiedDataFrame, sql_query):
    # Convert to Pandas for LLM context (limit rows for prompt)
    sample_df = ensure_pandas(df, max_rows=30)
    
    # Build context with sample data
    data_sample = sample_df.to_string()
    # ... use in LLM prompt
```

### 9.4 Usage in Visualization Check

```python
def _should_visualize(self, question, df: UnifiedDataFrame):
    # Get small sample for LLM analysis
    sample_df = ensure_pandas(df, max_rows=5)
    
    # Analyze data types for chart recommendation
    # ...
```

### 9.5 Usage in Transformation

```python
def _handle_transformation(self, question, df: UnifiedDataFrame):
    # Transformations need Pandas for full API
    if DataFrameFactory.is_dask(df):
        logger.info("⚠️ Converting Dask to Pandas for transformation")
        df = DataFrameFactory.to_pandas(df)
    
    # Now use full Pandas API for filtering, sorting, etc.
    # ...
```

















---

## 10. Visualization Compatibility

### 10.1 The Challenge

Plotly requires Pandas DataFrames. Large Dask DataFrames need:
1. Conversion to Pandas
2. Possible sampling for performance

### 10.2 Visualization Conversion Logic

```python
def _create_visualization(self, df: UnifiedDataFrame, viz_response):
    # DASK COMPATIBILITY: Convert to Pandas for Plotly
    if DataFrameFactory.is_dask(df):
        total_rows = DataFrameFactory.get_length(df)
        
        if total_rows > 10_000:
            # Sample for large datasets
            logger.info(f"📉 Sampling 10,000 rows from {total_rows:,} for visualization")
            df = df.head(10_000, npartitions=-1)
        else:
            # Full conversion for smaller Dask DataFrames
            logger.info(f"🔄 Converting {total_rows:,} Dask rows to Pandas")
            df = df.compute()
    
    # Now df is guaranteed to be Pandas
    # Proceed with Plotly chart creation...
```

### 10.3 Visualization Sampling Flow

```mermaid
flowchart TD
    A[df for Visualization] --> B{Is Dask?}
    B -->|No| C[Use directly]
    B -->|Yes| D{rows > 10K?}
    D -->|Yes| E[Sample 10K rows]
    D -->|No| F[compute all]
    
    E --> G[Pandas DataFrame]
    F --> G
    C --> G
    
    G --> H[Create Plotly Chart]
```

---

## 11. Helper Functions

### 11.1 Function Reference Table

| Function | Purpose | Input | Output |
|----------|---------|-------|--------|
| `from_sql(sql, conn)` | Load data with auto-routing | SQL, Connection | UnifiedDataFrame |
| `to_pandas(df)` | Convert to Pandas | UnifiedDataFrame | pd.DataFrame |
| `ensure_pandas(df, max_rows)` | Convert + limit rows | UnifiedDataFrame, int | pd.DataFrame |
| `get_backend_name(df)` | Get "Pandas" or "Dask" | UnifiedDataFrame | str |
| `get_info(df)` | Get metadata dict | UnifiedDataFrame | dict |

### 11.2 Type Checking Functions

```python
@staticmethod
def is_dask(df: UnifiedDataFrame) -> bool:
    """Check if DataFrame is Dask type"""
    return isinstance(df, dd.DataFrame)

@staticmethod
def is_pandas(df: UnifiedDataFrame) -> bool:
    """Check if DataFrame is Pandas type"""
    return isinstance(df, pd.DataFrame) and not isinstance(df, dd.DataFrame)
```

### 11.3 Utility Functions

```python
@staticmethod
def get_length(df: UnifiedDataFrame) -> int:
    """Get row count (triggers computation for Dask)"""
    if isinstance(df, dd.DataFrame):
        return len(df)  # Dask computes length lazily
    return len(df)

@staticmethod
def get_columns(df: UnifiedDataFrame) -> List[str]:
    """Get column names (works for both types)"""
    return list(df.columns)

@staticmethod
def head(df: UnifiedDataFrame, n: int = 5) -> pd.DataFrame:
    """Get first N rows as Pandas"""
    if isinstance(df, dd.DataFrame):
        return df.head(n, npartitions=-1)  # Get from all partitions
    return df.head(n)

@staticmethod
def empty_check(df: UnifiedDataFrame) -> bool:
    """Check if DataFrame is empty"""
    if isinstance(df, dd.DataFrame):
        return len(df) == 0  # Triggers computation
    return df.empty
```

### 11.4 Comprehensive Info Function

```python
def get_info(df: UnifiedDataFrame) -> dict:
    """Get comprehensive DataFrame metadata"""
    return {
        "backend": get_backend_name(df),
        "rows": DataFrameFactory.get_length(df),
        "columns": DataFrameFactory.get_columns(df),
        "column_count": len(df.columns),
        "is_dask": DataFrameFactory.is_dask(df),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()}
    }
```

---

## 12. Performance Considerations

### 12.1 When Pandas Wins

| Scenario | Why Pandas is Better |
|----------|---------------------|
| Data < 100K rows | No Dask overhead |
| Single operations | No scheduling overhead |
| Complex transformations | Full Pandas API available |
| Interactive exploration | Immediate results |
| Memory fits easily | No need for out-of-core |

### 12.2 When Dask Wins

| Scenario | Why Dask is Better |
|----------|-------------------|
| Data > 1M rows | Parallel processing |
| Aggregations on large data | Distributed computation |
| Memory-constrained | Lazy evaluation |
| Batch processing | Efficient chunking |

### 12.3 Current Implementation Trade-offs

The current system:

1. **Loads to Pandas first, then converts to Dask**
   - SQLite doesn't support efficient OFFSET/LIMIT for chunked loading
   - Trade-off: Initial load uses full memory, then Dask helps with operations

2. **Materializes Dask early in QueryAgent**
   - Ensures single computation
   - Trade-off: Loses lazy evaluation benefit after materialization

3. **Caps partitions at 16**
   - Prevents scheduling overhead
   - Trade-off: Very large datasets may not parallelize optimally

### 12.4 Performance Timeline

```mermaid
gantt
    title Query Processing Timeline (Large Data Example)
    dateFormat X
    axisFormat %s
    
    section Pandas Path
    SQL Execution :0, 3
    Full DataFrame Load :3, 5
    Answer Generation :5, 7
    Visualization :7, 9
    
    section Dask Path
    SQL Execution :0, 3
    Create Partitions :3, 4
    Materialize :4, 6
    Answer (parallel) :6, 7
    Viz Check (parallel) :6, 7
    Create Chart :7, 9
```

### 12.5 Memory Usage Comparison

```
Small Query (10K rows):
├── Pandas: ~1 MB
└── Dask:   ~1.5 MB (overhead)

Medium Query (500K rows):
├── Pandas: ~50 MB
└── Dask:   ~55 MB + parallel benefits

Large Query (5M rows):
├── Pandas: ~500 MB (single chunk)
└── Dask:   ~500 MB (16 chunks of ~30 MB)
```

---

## 13. Developer Guide

### 13.1 Adding a New Backend

To add a new DataFrame backend (e.g., Polars):

1. **Update type alias**:
```python
import polars as pl
UnifiedDataFrame = Union[pd.DataFrame, dd.DataFrame, pl.DataFrame]
```

2. **Add detection function**:
```python
@staticmethod
def is_polars(df: UnifiedDataFrame) -> bool:
    return isinstance(df, pl.DataFrame)
```

3. **Update conversion functions**:
```python
@staticmethod
def to_pandas(df: UnifiedDataFrame) -> pd.DataFrame:
    if isinstance(df, pl.DataFrame):
        return df.to_pandas()
    if isinstance(df, dd.DataFrame):
        return df.compute()
    return df
```

4. **Update routing in `from_sql`**:
```python
if use_polars:
    return pl.read_database(sql, conn)
```

### 13.2 Adjusting Thresholds

```python
# In dataframe_factory.py
class DataFrameFactory:
    # Increase for more Pandas usage
    SMALL_DATA_THRESHOLD = 200_000  # Default: 100_000
    
    # Decrease for more aggressive Dask usage
    MEDIUM_DATA_THRESHOLD = 5_000_000  # Default: 10_000_000
    
    # Increase for more parallelism
    DASK_PARTITIONS = 16  # Default: 8
```

### 13.3 Disabling Dask Globally

```python
# In dataframe_factory.py
DataFrameFactory.ENABLE_DASK = False

# Or at runtime
from dataframe_factory import DataFrameFactory
DataFrameFactory.ENABLE_DASK = False
```

### 13.4 Force Specific Backend

```python
# Force Pandas
df = from_sql(query, conn, force_pandas=True)

# Force Dask
df = from_sql(query, conn, force_dask=True)
```

### 13.5 Debugging Data Loading

```python
# Get comprehensive info
from dataframe_factory import get_info

df = from_sql(query, conn)
info = get_info(df)
print(f"Backend: {info['backend']}")
print(f"Rows: {info['rows']:,}")
print(f"Columns: {info['columns']}")
print(f"Types: {info['dtypes']}")
```

### 13.6 Testing Both Backends

```python
# Test with forced Pandas
df_pandas = from_sql(query, conn, force_pandas=True)
assert DataFrameFactory.is_pandas(df_pandas)

# Test with forced Dask
df_dask = from_sql(query, conn, force_dask=True)
assert DataFrameFactory.is_dask(df_dask)

# Both should produce same results
assert len(to_pandas(df_pandas)) == len(to_pandas(df_dask))
```

### 13.7 Common Pitfalls

| Pitfall | Solution |
|---------|----------|
| Multiple `.compute()` calls | Materialize once, reuse |
| Dask with complex Pandas ops | Convert to Pandas first |
| Forgetting to check type | Always use `is_dask()` before Dask-specific ops |
| Large data in visualization | Use `ensure_pandas(df, max_rows=10000)` |
| Parameterized queries with Dask | They auto-fallback to Pandas |

---

## Summary

The Pandas/Dask dual-backend system provides:

1. **Automatic Routing**: Data size determines backend automatically
2. **Fast Estimation**: Row count estimation avoids full scans
3. **Optimal Partitioning**: Partition count tuned per data size tier
4. **Transparent API**: `UnifiedDataFrame` hides backend complexity
5. **Safe Conversion**: `ensure_pandas()` handles all edge cases
6. **Performance Caching**: Row estimates cached to avoid redundant calculations

The system enables seamless scaling from small datasets to multi-million row tables without code changes.
