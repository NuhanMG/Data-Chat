# COMPLETE SYSTEM ARCHITECTURE DOCUMENTATION
# Conversational Data Analytics RAG System with Multi-Turn Context & Visualization

**Version:** 3.0  
**Last Updated:** January 13, 2026  
**Target Audience:** Developers, System Administrators, Technical Architects

---

## TABLE OF CONTENTS

1. [System Overview](#1-system-overview)
2. [High-Level Architecture](#2-high-level-architecture)
    - [2.1 End-to-End RAG Flow (Mermaid)](#21-end-to-end-rag-flow-mermaid)
3. [Core Components Deep Dive](#3-core-components-deep-dive)
   - [3.1 QueryAgentEnhanced](#31-queryagentenhanced)
   - [3.2 ConversationManager](#32-conversationmanager)
   - [3.3 DataFrameFactory](#33-dataframefactory)
   - [3.4 Gradio Enhanced UI](#34-gradio-enhanced-ui)
4. [Data Flow & Workflows](#4-data-flow--workflows)
5. [Conversation Management System](#5-conversation-management-system)
6. [Visualization Pipeline](#6-visualization-pipeline)
7. [Database & Vector Storage](#7-database--vector-storage)
8. [Parallel Processing Architecture](#8-parallel-processing-architecture)
9. [Safety & Performance Guardrails](#9-safety--performance-guardrails)
10. [Class & Function Reference](#10-class--function-reference)
11. [Configuration & Parameters](#11-configuration--parameters)
12. [Error Handling & Recovery](#12-error-handling--recovery)
13. [Future Development Roadmap](#13-future-development-roadmap)

---

## 1. SYSTEM OVERVIEW

### Purpose
This system is a **conversational data analytics RAG (Retrieval-Augmented Generation) platform** that enables natural language querying of SQLite databases with:

- **Multi-turn conversation support** with full context retention
- **Intelligent SQL generation** using LLM (Large Language Models)
- **Automatic visualization recommendation** and generation
- **Vector database-powered metadata retrieval** for semantic search
- **Persistent conversation history** with ability to restore sessions
- **Automatic Pandas/Dask routing** for large dataset handling
- **Interactive web interface** using Gradio
- **Parallel processing** for improved response times

### Key Capabilities

| Capability | Description |
|------------|-------------|
| **Natural Language to SQL** | Convert user questions into executable SQL queries |
| **Contextual Awareness** | Remember previous queries and reference them in follow-up questions |
| **Smart Visualization** | Automatically detect when to visualize and choose appropriate chart types |
| **Data Transformation** | Filter, sort, and manipulate previous results without re-querying |
| **Conversation Persistence** | Save and restore complete conversation sessions |
| **Metadata-Driven Intelligence** | Use LLM-analyzed metadata for better SQL generation |
| **Scalable Data Processing** | Automatic Pandas/Dask routing based on data size |
| **Parallel Execution** | Concurrent answer generation and visualization decision |

### Technology Stack

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         TECHNOLOGY STACK                                │
├─────────────────────────────────────────────────────────────────────────┤
│  Language:         Python 3.10+                                         │
│  LLM Framework:    LangChain + Ollama (qwen2.5:7b default)             │
│  Vector Database:  ChromaDB (nomic-embed-text embeddings, 768-dim)     │
│  SQL Database:     SQLite                                               │
│  Visualization:    Plotly (interactive charts)                          │
│  Web Interface:    Gradio                                               │
│  Data Processing:  Pandas (small) + Dask (large datasets)              │
│  Parallel:         ThreadPoolExecutor (3 workers)                       │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2.1 END-TO-END RAG FLOW (MERMAID)

This section provides a **single, end-to-end** view of the system including:
- Offline indexing (building ChromaDB metadata from SQLite)
- Runtime chat pipeline (intent → retrieval → SQL → execution → answer/viz)
- Pandas/Dask routing + “materialize once” optimization
- Guardrails (SQL cleanup, table/column fixes, safety LIMITs, size validation/regeneration)
- Parallel execution (answer + viz decision)
- Memory saving (snapshots, figure JSON) + conversation persistence + restore

### 2.1.1 Master Flowchart (Offline + Runtime)

```mermaid
flowchart TB
    %% ------------------------------------------------------------------
    %% OFFLINE / INDEXING PHASE
    %% ------------------------------------------------------------------
    subgraph Offline[Offline Indexing / Knowledge Build (run when DB changes)]
        direction TB
        O0[User runs PRE/analyze_existing_db.py] --> O1[Connect to SQLite source DB]
        O1 --> O2[Discover tables via sqlite_master]
        O2 --> O3[For each table: PRAGMA table_info + row_count stats]
        O3 --> O4[Sample rows (LIMIT / RANDOM sample)]

        O4 --> O5[LLM: table-level metadata generation\n(LangChain PromptTemplate + Pydantic parser)]
        O4 --> O6[For each column: SQL stats + sample\nLLM datatype/business meaning + constraints]

        O5 --> O7[Embed table doc\nOllama embeddings: nomic-embed-text (768-dim)]
        O6 --> O8[Embed column doc\nOllama embeddings: nomic-embed-text (768-dim)]

        O7 --> O9[(ChromaDB PersistentClient)]
        O8 --> O9
        O9 --> O10[Store: table_metadata collection\n(id=table_<name>, doc + metadata)]
        O9 --> O11[Store: column_metadata collection\n(id=column_<table>_<col>, doc + metadata)]
    end

    %% ------------------------------------------------------------------
    %% RUNTIME / CHAT PHASE
    %% ------------------------------------------------------------------
    subgraph Runtime[Runtime Chat + RAG Analytics]
        direction TB

        U0[User question in Gradio UI] --> UI0[app_gradio_enhanced.process_question()]
        UI0 --> A0[QueryAgentEnhanced.answer_question_with_context()]

        %% Intent & routing (multi-turn)
        A0 --> I0[_analyze_question_intent\n(LLM -> IntentAnalysis parser)]
        A0 --> R0[_check_previous_reference\n(detect reuse intent + previous DF)]
        R0 --> D0{Reuse previous data?\n(reuse_data OR references_prev)}
        D0 -- Yes --> RV0{Intent type}
        RV0 -- re_visualize --> RV1[_handle_revisualization\n(preserve WHERE filters, then viz)]
        RV0 -- transform --> TF1[_handle_transformation\n(LLM generates Pandas code; exec sandbox)]
        RV0 -- other --> EX1[_process_with_existing_data\n(new answer/viz from existing DF)]

        %% New query path
        D0 -- No --> N0[_process_new_query]
        N0 --> N1[test_ollama_connection]
        N0 --> CP0[_build_context_prompt\n(recent messages + metadata hints)]

        %% Retrieval (RAG)
        N0 --> M0[_retrieve_metadata\n(cache_key=first 5 words)]
        M0 -->|cache hit| MCache[Use _metadata_cache]
        M0 -->|cache miss| E0[_get_embedding(question)\n(cache by text hash)]
        E0 -->|cache hit| ECache[Use _embedding_cache]
        E0 -->|cache miss| EmbCall[Ollama embeddings API\n(nomic-embed-text)]
        EmbCall --> V0[(ChromaDB: table_metadata)]
        V0 --> V1[Vector query\n(top_k tables by similarity)]
        EmbCall --> V2[(ChromaDB: column_metadata)]
        V2 --> V3[Vector query\n(top_k columns by similarity)]
        V1 --> M1[Format retrieved docs into metadata_str]
        V3 --> M1

        %% SQL generation & guardrails
        M1 --> S0[LangChain SQL chain\n(create_sql_query_chain)]
        S0 --> S1[_generate_sql_with_retry\n(max 3, pre-validate SELECT/WITH)]
        S1 --> C0[_clean_sql\n(strip markdown, fix syntax, balance quotes)]
        C0 --> L0[_remove_unwanted_limit\n(only keep if user asked)]
        L0 --> F0[_validate_and_fix_tables\n(alias analysis, column mapping, JOIN repair)]
        F0 --> G0[_add_safety_limits\nLIMIT 1000/10000 if no aggregation]
        G0 --> Z0[_validate_result_size\nDataFrameFactory.estimate_row_count]
        Z0 -->|too large| Z1[Regenerate with aggregation prompt\nelse fallback LIMIT 100000]
        Z0 -->|safe| Q0[Execute SQL]
        Z1 --> Q0

        %% Data loading (Pandas/Dask) + materialization
        Q0 --> DF0[DataFrameFactory.from_sql]
        DF0 --> RC0[estimate_row_count()\n(SQLite heuristics + sqlite_stat1 + cache)]
        RC0 --> Route{Backend routing\nPandas vs Dask}
        Route -- <100k rows OR forced --> P0[Pandas: pd.read_sql_query]
        Route -- 100k..10M rows --> D1[Dask optimized: pd.read_sql_query -> dd.from_pandas\n(2-4 partitions)]
        Route -- >10M rows OR forced --> D2[Dask: pd.read_sql_query -> dd.from_pandas\n(many partitions)]

        D1 --> Mat{Materialize once?}
        D2 --> Mat
        Mat -->|Yes| P1[df.compute() -> Pandas\n(reuse for answer + viz)]
        Mat -->|No| P1
        P0 --> P1

        %% Parallelization + output
        P1 --> PX0[ThreadPoolExecutor\n_execute_parallel(2 tasks)]
        PX0 --> AN0[_generate_answer\nensure_pandas(max_rows=30) -> LLM answer]
        PX0 --> VD0[_should_visualize\nkeyword gate -> LLM viz parser -> fallback rules]
        VD0 -->|should_visualize| VZ0[_create_visualization\n(Plotly figure)]

        %% Memory saving + persistence
        AN0 --> U1[_update_conversation_state]
        VZ0 --> U1
        U1 --> Snap[DataFrame snapshot\ncolumns + row_count + head(3) sample]
        U1 --> Fig[Plotly serialization\nfig.to_json() -> Message.figure_json]
        U1 --> Ctx[DataContext\nquery + columns + row_count + head(5) sample]
        U1 --> VizRec[VisualizationRecord\n(question, chart_type, summary)]

        U1 --> Save[app.save_current_conversation\nConversationState.export_conversation -> json.dump]
        Save --> Disk[(conversations/<uuid>.json)]

        %% UI rendering + restore
        UI0 --> Render[Render: text + optional gr.Plot + HTML table]
        Disk --> Load[app.load_conversation\njson.load -> import_conversation]
        Load --> RestorePlot[Restore Plotly\ngo.Figure(json.loads(figure_json))]
        Load --> RestoreTable[Restore table from snapshot\npd.DataFrame.from_dict(sample)]
    end

    %% Diagram linkage (indexing enables runtime retrieval)
    O10 -. provides semantic table docs .-> M0
    O11 -. provides semantic column docs .-> M0
```

### 2.1.2 Runtime Sequence Diagram (Call Order)

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant UI as Gradio UI (app_gradio_enhanced.py)
    participant Agent as QueryAgentEnhanced
    participant LLM as Ollama LLM (ChatOllama)
    participant Emb as Ollama Embeddings (nomic-embed-text)
    participant Chroma as ChromaDB
    participant SQLite as SQLite DB
    participant DFF as DataFrameFactory
    participant State as ConversationState
    participant Disk as conversations/*.json

    User->>UI: Submit question
    UI->>Agent: answer_question_with_context(question)
    Agent->>LLM: Intent analysis prompt
    LLM-->>Agent: IntentAnalysis

    alt Reuse previous data
        Agent->>State: get_recent_messages / previous context
        Agent->>LLM: (optional) transformation code OR viz recommendation
    else New query
        Agent->>Agent: _retrieve_metadata (cache check)
        opt embedding cache miss
            Agent->>Emb: embed(question)
            Emb-->>Agent: 768-dim vector
        end
        Agent->>Chroma: query(table_metadata, column_metadata)
        Chroma-->>Agent: docs + metadatas
        Agent->>LLM: SQL generation (LangChain SQL chain)
        LLM-->>Agent: SQL text
        Agent->>Agent: clean/fix SQL + guardrails
        Agent->>DFF: from_sql(sql)
        DFF->>SQLite: execute SQL
        SQLite-->>DFF: result rows
        DFF-->>Agent: Pandas or Dask DF
    end

    par Answer + Viz decision (parallel)
        Agent->>LLM: answer prompt with sample rows
        LLM-->>Agent: final answer
    and
        Agent->>LLM: viz recommendation prompt (optional)
        LLM-->>Agent: VisualizationResponse
    end

    opt Visualization requested
        Agent->>Agent: build Plotly figure
    end

    Agent->>State: add_message (user + assistant)
    Agent->>State: store snapshot + figure_json
    UI->>Disk: save_current_conversation (json.dump)
    UI-->>User: Render answer + chart + table

    opt Later: user loads conversation
        User->>UI: select conversation
        UI->>Disk: json.load
        UI->>State: import_conversation
        UI-->>User: restored chat + plots + tables
    end
```




















## 2. HIGH-LEVEL ARCHITECTURE

### System Layers Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          PRESENTATION LAYER                             │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Gradio Web Interface (app_gradio_enhanced.py)                   │   │
│  │  ┌────────────────┐  ┌─────────────────────────────────────────┐ │   │
│  │  │  Settings      │  │  Chat Interface                         │ │   │
│  │  │  - DB Path     │  │  - Message Display                      │ │   │
│  │  │  - Vector DB   │  │  - Interactive Plotly Charts            │ │   │
│  │  │  - LLM Model   │  │  - Data Tables (HTML)                   │ │   │
│  │  ├────────────────┤  │  - Processing Backend Indicator         │ │   │
│  │  │  History List  │  └─────────────────────────────────────────┘ │   │
│  │  │  - New Chat    │                                              │   │
│  │  │  - Load/Delete │                                              │   │
│  │  └────────────────┘                                              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓↑
┌─────────────────────────────────────────────────────────────────────────┐
│                          APPLICATION LAYER                              │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  QueryAgentEnhanced (QueryAgent_Ollama_Enhanced.py)              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌───────────────────────────┐ │   │
│  │  │ Intent      │  │ SQL Gen     │  │ Visualization Decision    │ │   │
│  │  │ Analysis    │  │ & Execution │  │ & Chart Creation          │ │   │
│  │  └─────────────┘  └─────────────┘  └───────────────────────────┘ │   │
│  │  ┌─────────────────────────────────────────────────────────────┐ │   │
│  │  │ Parallel Executor (ThreadPoolExecutor - 3 workers)          │ │   │
│  │  └─────────────────────────────────────────────────────────────┘ │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  DataFrameFactory (dataframe_factory.py)                         │   │
│  │  - Automatic Pandas/Dask routing                                 │   │
│  │  - Size estimation & performance optimization                    │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  ConversationState (conversation_manager.py)                     │   │
│  │  - Message History Tracking                                      │   │
│  │  - Data Context Storage                                          │   │
│  │  - Visualization Records & Import/Export                         │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓↑
┌─────────────────────────────────────────────────────────────────────────┐
│                          INTELLIGENCE LAYER                             │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Ollama LLM (qwen2.5:7b / configurable)                          │   │
│  │  - Intent Classification            - SQL Query Generation       │   │
│  │  - Natural Language Answers         - Visualization Recommendations │
│  │  - Data Transformation Code         - Metadata Analysis           │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  LangChain Framework                                             │   │
│  │  - Prompt Templates      - SQL Query Chain                       │   │
│  │  - Pydantic Parsers      - Output Validation                     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓↑
┌─────────────────────────────────────────────────────────────────────────┐
│                          DATA LAYER                                     │
│  ┌─────────────────┐  ┌─────────────────┐  ┌────────────────────────┐  │
│  │  ChromaDB       │  │  SQLite         │  │  Conversation Files    │  │
│  │  (Vector DB)    │  │  (Source DB)    │  │  (JSON)                │  │
│  │                 │  │                 │  │                        │  │
│  │  • Table        │  │  • User Tables  │  │  • Message History     │  │
│  │    Metadata     │  │  • Business     │  │  • Data Snapshots      │  │
│  │  • Column       │  │    Data         │  │  • Figure JSON         │  │
│  │    Metadata     │  │                 │  │  • Timestamps          │  │
│  │  • 768-dim      │  │                 │  │                        │  │
│  │    Embeddings   │  │                 │  │                        │  │
│  └─────────────────┘  └─────────────────┘  └────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

---



















## 3. CORE COMPONENTS DEEP DIVE

### 3.1 QueryAgentEnhanced

**File:** `QueryAgent_Ollama_Enhanced.py`  
**Lines:** ~2,450  
**Primary Responsibility:** Orchestrate question answering with context awareness

#### Constructor Parameters

```python
QueryAgentEnhanced(
    source_db_path: str,              # Path to SQLite database
    vector_db_path: str = "./chroma_db_768dim",  # ChromaDB path
    llm_model: str = "qwen2.5:7b",    # Ollama model name
    conversation_state: Optional[ConversationState] = None,
    max_context_messages: int = 10,   # Context window size
    max_data_contexts: int = 20,      # Max data snapshots
    temperature: float = 0.0,         # LLM temperature (deterministic)
    ollama_base_url: str = "http://localhost:11434",
    embedding_model: str = "nomic-embed-text"  # 768-dim embeddings
)
```

#### Initialization Sequence

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    INITIALIZATION SEQUENCE                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  1. DATABASE CONNECTION                                                 │
│     ├─ SQLite direct connection (check_same_thread=False)              │
│     └─ SQLAlchemy engine for LangChain (sample_rows_in_table_info=0)   │
│                                                                         │
│  2. PERFORMANCE CACHES                                                  │
│     ├─ _metadata_cache: {}      # Metadata retrieval cache             │
│     ├─ _embedding_cache: {}     # Semantic embedding cache             │
│     └─ _sql_validation_cache: {} # SQL validation cache                │
│                                                                         │
│  3. PARALLEL PROCESSING                                                 │
│     └─ ThreadPoolExecutor(max_workers=3)                               │
│                                                                         │
│  4. VECTOR DATABASE                                                     │
│     ├─ ChromaDB client initialization                                  │
│     ├─ Table collection loading                                        │
│     └─ Column collection loading          e                                 │
│                                                                         │
│  5. LLM INITIALIZATION                                                  │
│     └─ ChatOllama(model, temperature=0.0, base_url)                    │
│                                                                         │
│  6. CHAIN CREATION                                                      │
│     ├─ create_sql_query_chain(llm, db)                                 │
│     └─ PydanticOutputParser(VisualizationResponse)                     │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

#### Core Methods Reference

| Method | Purpose | Returns |
|--------|---------|---------|
| `answer_question_with_context()` | Main entry point for question processing | `Dict[str, Any]` |
| `_analyze_question_intent()` | Classify question intent using heuristics | `IntentAnalysis` |
| `_build_context_prompt()` | Create context-aware prompt | `str` |
| `_process_new_query()` | Handle new database queries | `Dict[str, Any]` |
| `_generate_sql_with_retry()` | SQL generation with retry logic | `str` |
| `_clean_sql()` | Advanced SQL sanitization | `str` |
| `_validate_and_fix_tables()` | Fix invalid table/column references | `str` |
| `_should_visualize()` | Determine visualization needs | `VisualizationResponse` |
| `_create_visualization()` | Generate Plotly chart | `go.Figure` |
| `_generate_answer()` | Create natural language response | `str` |
| `_handle_revisualization()` | Re-visualize existing data | `Dict[str, Any]` |
| `_handle_transformation()` | Transform data (filter/sort/calculate) | `Dict[str, Any]` |

#### Intent Classification

```python
class QuestionIntent(str, Enum):
    NEW_QUERY = "new_query"       # Fresh database query
    RE_VISUALIZE = "re_visualize" # New chart for existing data
    TRANSFORM = "transform"       # Filter/sort/calculate
    COMBINE = "combine"           # Merge multiple datasets
    COMPARE = "compare"           # Compare datasets
    CLARIFY = "clarify"           # Explain previous results
```

**Heuristic Detection Keywords:**

| Intent | Keywords |
|--------|----------|
| `NEW_QUERY` | "show me", "what are", "list all", "find", "get" |
| `RE_VISUALIZE` | "show as", "visualize as", "chart", "graph", "plot" |
| `TRANSFORM` | "calculate", "add", "filter", "sort", "group by" |
| `COMPARE` | "compare", "difference", "vs", "versus" |
| `CLARIFY` | "explain", "mean", "why", "clarify" |
| `COMBINE` | "combine", "join", "merge", "union" |

---

### 3.2 ConversationManager

**File:** `conversation_manager.py`  
**Lines:** ~212  
**Primary Responsibility:** Manage conversation state, history, and persistence

#### Data Classes

```python
@dataclass
class Message:
    """Single message in conversation"""
    role: str                              # "user" or "assistant"
    content: str                           # Message text
    timestamp: datetime                    # When message was created
    sql_query: Optional[str]               # SQL query if applicable
    dataframe_snapshot: Optional[Dict]     # DataFrame metadata
    visualization: Optional[str]           # Chart type
    figure_json: Optional[str]             # Plotly figure as JSON
    metadata: Dict                         # Additional metadata

@dataclass
class DataContext:
    """Dataset context in conversation"""
    query: str                             # SQL query executed
    columns: List[str]                     # Column names
    row_count: int                         # Number of rows
    sample_data: Dict                      # Sample data dictionary
    timestamp: datetime                    # When context was created

@dataclass
class VisualizationRecord:
    """Visualization record"""
    question: str                          # User's question
    chart_type: str                        # Chart type used
    data_summary: str                      # Data summary
    timestamp: datetime                    # When created
```

#### ConversationState Class

```python
class ConversationState:
    """Manages conversation state across multiple turns"""
    
    def __init__(self, conversation_id: Optional[str] = None):
        self.conversation_id = conversation_id or str(uuid.uuid4())
        self.messages: List[Message] = []
        self.data_contexts: List[DataContext] = []
        self.visualizations: List[VisualizationRecord] = []
        self.start_time = datetime.now()
```

**Core Methods:**

| Method | Description |
|--------|-------------|
| `add_message(message)` | Add message to history |
| `add_data_context(context)` | Add data context (auto-limits to 10) |
| `add_visualization(viz)` | Record visualization |
| `get_recent_messages(n=5)` | Get last N messages |
| `get_latest_dataframe()` | Try to get latest DataFrame |
| `clear_old_contexts(max_keep=3)` | Memory management |
| `export_conversation()` | Export to JSON-serializable dict |
| `import_conversation(data)` | Restore from dict |

#### DateTime Parsing Utility

```python
def parse_datetime(dt_str: str) -> datetime:
    """

    Robust datetime parsing supporting multiple formats:
    - ISO format with 'T' separator
    - Space-separated datetime
    - Various date-only formats
    
    """
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d",
    ]
```

---

### 3.3 DataFrameFactory

**File:** `dataframe_factory.py`  
**Lines:** ~436  
**Primary Responsibility:** Automatic Pandas/Dask routing for optimal performance

#### Type Definitions

```python
# Type alias for unified DataFrame handling
UnifiedDataFrame = Union[pd.DataFrame, dd.DataFrame]
```

#### Class Configuration

```python
class DataFrameFactory:
    """Factory for creating appropriate DataFrame type based on data size"""
    
    # Thresholds for routing decisions
    SMALL_DATA_THRESHOLD = 100_000      # < 100K rows -> Pure Pandas
    MEDIUM_DATA_THRESHOLD = 10_000_000  # 100K-10M rows -> Dask
    DASK_PARTITIONS = 8                 # Default partition count
    ENABLE_DASK = True                  # Feature flag
```

#### Routing Decision Matrix

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    DATA SIZE ROUTING MATRIX                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Data Size          │ Backend    │ Partitions │ Performance             │
│  ─────────────────────────────────────────────────────────────────────  │
│  < 100K rows        │ Pandas     │ N/A        │ Fastest for small data  │
│  100K - 10M rows    │ Dask       │ 2-4        │ Balanced performance    │
│  > 10M rows         │ Dask       │ 8-16       │ Memory efficient        │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

#### Row Count Estimation Strategies

```python
def estimate_row_count(sql: str, conn: sqlite3.Connection) -> int:
    """
    FAST estimation using multiple strategies:
    
    1. LIMIT clause detection → Use limit value
    2. GROUP BY detection → ~500 rows (heuristic)
    3. sqlite_stat1 statistics → Exact from ANALYZE
    4. Fast COUNT on simple queries
    5. Subquery COUNT fallback
    """
```

#### Key Methods

| Method | Description | Returns |
|--------|-------------|---------|
| `from_sql(sql, conn)` | Load data with automatic backend | `UnifiedDataFrame` |
| `to_pandas(df)` | Convert any DataFrame to Pandas | `pd.DataFrame` |
| `is_dask(df)` | Check if Dask type | `bool` |
| `is_pandas(df)` | Check if Pandas type | `bool` |
| `get_length(df)` | Get row count | `int` |
| `get_columns(df)` | Get column names | `List[str]` |
| `head(df, n)` | Get first N rows as Pandas | `pd.DataFrame` |
| `empty_check(df)` | Check if empty | `bool` |
| `select_dtypes(df, include, exclude)` | Select columns by type | `UnifiedDataFrame` |

#### Convenience Functions

```python
# Module-level convenience functions
from_sql(sql, conn, **kwargs) -> UnifiedDataFrame
to_pandas(df) -> pd.DataFrame
ensure_pandas(df, max_rows=None) -> pd.DataFrame  # KEY for visualization
get_backend_name(df) -> str  # "Pandas" or "Dask"
get_info(df) -> dict  # Comprehensive DataFrame metadata
```

---

### 3.4 Gradio Enhanced UI

**File:** `app_gradio_enhanced.py`  
**Lines:** ~517  
**Primary Responsibility:** Interactive web interface with conversation management

#### Global State

```python
# Global instances
agent: Optional[QueryAgentEnhanced] = None
conversation_state: Optional[ConversationState] = None
CONVERSATIONS_DIR = "conversations"
```

#### UI Layout Structure

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         GRADIO UI LAYOUT                                │
├──────────────────────────────┬──────────────────────────────────────────┤
│                              │                                          │
│  SIDEBAR (scale=1)           │  MAIN CHAT AREA (scale=4)                │
│  ┌────────────────────────┐  │  ┌──────────────────────────────────┐   │
│  │  ⚙️ Settings            │  │  │                                  │   │
│  │  ┌──────────────────┐  │  │  │         CHATBOT                  │   │
│  │  │ Database Path    │  │  │  │                                  │   │
│  │  │ Vector DB Path   │  │  │  │  - Messages                      │   │
│  │  │ Model Dropdown   │  │  │  │  - Interactive Charts            │   │
│  │  │ Initialize Btn   │  │  │  │  - Data Tables                   │   │
│  │  └──────────────────┘  │  │  │  - Backend Indicators            │   │
│  └────────────────────────┘  │  │                                  │   │
│  ┌────────────────────────┐  │  │         (Height: 750px)          │   │
│  │  🗄️ Chat History       │  │  │                                  │   │
│  │  ┌──────────────────┐  │  │  └──────────────────────────────────┘   │
│  │  │ + New Chat       │  │  │  ┌──────────────────────────────────┐   │
│  │  │ 🗑️ Delete         │  │  │  │  [Input Field        ] [➤]      │   │
│  │  └──────────────────┘  │  │  └──────────────────────────────────┘   │
│  │  ┌──────────────────┐  │  │                                          │
│  │  │ Recent Convos    │  │  │                                          │
│  │  │  - Conv 1        │  │  │                                          │
│  │  │  - Conv 2        │  │  │                                          │
│  │  │  - ...           │  │  │                                          │
│  │  └──────────────────┘  │  │                                          │
│  └────────────────────────┘  │                                          │
│                              │                                          │
└──────────────────────────────┴──────────────────────────────────────────┘
```

#### Available LLM Models

```python
model_choices = [
    "qwen2.5:7b",           # Default - balanced performance
    "qwen2.5-coder:7b",     # Code-optimized
    "llama3.2:3b",          # Lightweight
    "gemma3:4b",            # Google's model
    "gemma3:1b",            # Ultra-lightweight
    "qwen2.5:3b",           # Small Qwen
    "qwen3:8b",             # Latest Qwen
    "qwen3:4b",             # Medium Qwen3
    "deepseek-r1:8b"        # DeepSeek reasoning
]
```

#### Core Functions

| Function | Description |
|----------|-------------|
| `ensure_conversations_dir()` | Create conversations directory if missing |
| `get_conversation_list()` | Get saved conversations for sidebar |
| `save_current_conversation()` | Export current state to JSON |
| `load_conversation(filename)` | Load conversation and reconstruct history |
| `start_new_chat()` | Reset state for new chat |
| `delete_conversation()` | Delete current conversation file |
| `initialize_agent(db_path, vector_db, model)` | Initialize QueryAgent |
| `process_question(question, history)` | Main question processing |

#### Event Wiring

```python
# Initialize agent
init_btn.click(fn=initialize_agent, inputs=[db_input, vec_input, model_input], 
               outputs=[init_status, history_list])

# New chat
new_chat_btn.click(fn=start_new_chat, outputs=[chatbot, init_status])

# Delete chat
delete_btn.click(fn=delete_conversation, outputs=[chatbot, history_list, init_status])

# Load history
history_list.select(fn=load_conversation, inputs=[history_list], 
                    outputs=[chatbot, init_status])

# Submit question (Enter key or button)
msg_input.submit(fn=process_question, inputs=[msg_input, chatbot], 
                 outputs=[chatbot, history_list]).then(lambda: "", outputs=msg_input)
submit_btn.click(fn=process_question, inputs=[msg_input, chatbot], 
                 outputs=[chatbot, history_list]).then(lambda: "", outputs=msg_input)
```

---















## 4. DATA FLOW & WORKFLOWS

### Complete Question Processing Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    QUESTION PROCESSING PIPELINE                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  USER INPUT                                                             │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 1: Intent Analysis                                        │   │
│  │  _analyze_question_intent(question)                             │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │ • Heuristic keyword matching (fast, no LLM call)        │    │   │
│  │  │ • Detect: NEW_QUERY, RE_VISUALIZE, TRANSFORM, etc.      │    │   │
│  │  │ • Check for previous data references                    │    │   │
│  │  │ • Return IntentAnalysis with confidence                 │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 2: Previous Reference Check                               │   │
│  │  _check_previous_reference(question)                            │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │ • Scan for reference keywords ("that", "this", "last")  │    │   │
│  │  │ • Retrieve previous DataFrame if available              │    │   │
│  │  │ • Return (bool, Optional[DataFrame])                    │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 3: Route Based on Intent                                  │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │  NEW_QUERY ────────► _process_new_query()               │    │   │
│  │  │  RE_VISUALIZE ─────► _handle_revisualization()          │    │   │
│  │  │  TRANSFORM ────────► _handle_transformation()           │    │   │
│  │  │  (with prev data) ─► _process_with_existing_data()      │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 4: Parallel Execution (for NEW_QUERY)                     │   │
│  │  ┌────────────────────┬────────────────────────────────────┐    │   │
│  │  │ THREAD 1           │ THREAD 2                           │    │   │
│  │  │ _generate_answer() │ _should_visualize()                │    │   │
│  │  │ (Natural language) │ (Chart recommendation)             │    │   │
│  │  └────────────────────┴────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 5: Visualization Creation                                 │   │
│  │  _create_visualization(df, viz_response)                        │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │ • Convert Dask to Pandas (sample if >10K rows)          │    │   │
│  │  │ • Create Plotly figure based on chart type              │    │   │
│  │  │ • Apply styling and layout                              │    │   │
│  │  │ • Return go.Figure                                      │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 6: State Update                                           │   │
│  │  _update_conversation_state(question, result, intent)           │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │ • Add user message                                      │    │   │
│  │  │ • Add assistant message with metadata                   │    │   │
│  │  │ • Store DataFrame snapshot (columns, row_count, sample) │    │   │
│  │  │ • Store figure as JSON for restoration                  │    │   │
│  │  │ • Add data context                                      │    │   │
│  │  │ • Add visualization record                              │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  STEP 7: Persistence                                            │   │
│  │  save_current_conversation()                                    │   │
│  │  ┌─────────────────────────────────────────────────────────┐    │   │
│  │  │ • Export to JSON                                        │    │   │
│  │  │ • Save to conversations/<uuid>.json                     │    │   │
│  │  │ • Update history list in UI                             │    │   │
│  │  └─────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      │                                                                  │
│      ▼                                                                  │
│  OUTPUT TO GRADIO UI                                                    │
│  ├─ Text Answer (with SQL if applicable)                               │
│  ├─ Interactive Plotly Chart                                           │
│  └─ HTML Data Table (with row count)                                   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### SQL Generation Pipeline

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     SQL GENERATION PIPELINE                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  1. METADATA RETRIEVAL                                                  │
│     _retrieve_metadata(question)                                        │
│     ├─ Generate/cache embedding for question                           │
│     ├─ Query ChromaDB for relevant table/column metadata               │
│     └─ Format metadata for LLM prompt                                  │
│                                                                         │
│  2. CONTEXT PROMPT BUILDING                                             │
│     _build_context_prompt(question, intent)                            │
│     ├─ Add recent successful queries                                   │
│     ├─ Add data context information                                    │
│     └─ Add dashboard-friendly query hints                              │
│                                                                         │
│  3. SQL GENERATION WITH RETRY (max_retries=3)                          │
│     _generate_sql_with_retry()                                         │
│     ├─ Combine metadata and context                                    │
│     ├─ Invoke LangChain SQL query chain                                │
│     ├─ Pre-validate response                                           │
│     └─ Retry with simplified prompt on failure                         │
│                                                                         │
│  4. SQL CLEANING                                                        │
│     _clean_sql(query)                                                  │
│     ├─ Remove markdown fences                                          │
│     ├─ Extract SQL from LLM explanations                               │
│     ├─ Fix syntax issues (quotes, aliases)                             │
│     └─ Balance unmatched quotes                                        │
│                                                                         │
│  5. TABLE/COLUMN VALIDATION                                             │
│     _validate_and_fix_tables(sql)                                      │
│     ├─ Query valid tables from SQLite master                           │
│     ├─ Build column map                                                │
│     ├─ Analyze query aliases                                           │
│     ├─ Fix invalid JOIN references                                     │
│     └─ Replace unknown aliases                                         │
│                                                                         │
│  6. SAFETY LIMITS                                                       │
│     _add_safety_limits(sql, question)                                  │
│     ├─ Check for aggregation (GROUP BY, SUM, etc.)                     │
│     ├─ Add LIMIT 10000 for viz without aggregation                     │
│     └─ Add LIMIT 1000 for raw data queries                             │
│                                                                         │
│  7. SIZE VALIDATION                                                     │
│     _validate_result_size(sql)                                         │
│     ├─ Estimate row count                                              │
│     ├─ If >100K rows, regenerate with aggregation                      │
│     └─ Apply LIMIT 100000 as fallback                                  │
│                                                                         │
│  8. EXECUTION WITH RETRY (2 attempts)                                   │
│     from_sql(final_sql, conn)                                          │
│     ├─ Execute via DataFrameFactory                                    │
│     ├─ On error, regenerate SQL with error feedback                    │
│     └─ Materialize Dask to Pandas for reuse                            │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---



















## 5. CONVERSATION MANAGEMENT SYSTEM

### Message Storage Structure

```json
{
  "conversation_id": "uuid-string",
  "start_time": "2026-01-13T10:30:00",
  "message_count": 4,
  "messages": [
    {
      "role": "user",
      "content": "Show me total sales by region",
      "timestamp": "2026-01-13T10:30:00",
      "sql_query": null,
      "has_dataframe": false,
      "visualization": null,
      "figure_json": null,
      "metadata": {"intent": "new_query"}
    },
    {
      "role": "assistant",
      "content": "Here are the total sales by region...",
      "timestamp": "2026-01-13T10:30:05",
      "sql_query": "SELECT region, SUM(sales) FROM orders GROUP BY region",
      "has_dataframe": true,
      "visualization": "bar",
      "figure_json": "{\"data\":[{...}],\"layout\":{...}}",
      "metadata": {"intent": "new_query", "success": true}
    }
  ],
  "data_contexts": [
    {
      "query": "SELECT region, SUM(sales) FROM orders GROUP BY region",
      "columns": ["region", "total_sales"],
      "row_count": 5,
      "timestamp": "2026-01-13T10:30:05"
    }
  ],
  "visualizations": [
    {
      "question": "Show me total sales by region",
      "chart_type": "bar",
      "data_summary": "5 rows",
      "timestamp": "2026-01-13T10:30:05"
    }
  ]
}
```

### Context Memory Management

```python
# Automatic context limits (memory management)
MAX_CONTEXT_MESSAGES = 10      # Last 10 messages for context
MAX_DATA_CONTEXTS = 10         # Last 10 data snapshots
SAMPLE_DATA_SIZE = 5           # Store 5 sample rows

# Context cleanup happens automatically in:
# - add_data_context(): Limits to 10 contexts
# - clear_old_contexts(max_keep=3): Manual cleanup option
```

---














## 6. VISUALIZATION PIPELINE

### Supported Chart Types

| Chart Type | Use Case | Required Data |
|------------|----------|---------------|
| `bar` | Category comparisons | 1 categorical + 1 numeric |
| `multiple_bar` | Grouped comparisons | 1 categorical + multiple numeric |
| `line` | Time series, trends | 1 temporal/ordered + 1 numeric |
| `pie` | Part-to-whole | 1 categorical + 1 numeric |
| `scatter` | Correlation | 2 numeric columns |
| `histogram` | Distribution | 1 numeric column |
| `box` | Distribution by category | 1 categorical + 1 numeric |

### Visualization Decision Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                   VISUALIZATION DECISION FLOW                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  1. EARLY REJECTION                                                     │
│     ├─ Empty DataFrame? → No visualization                             │
│     └─ Less than 2 rows? → No visualization                            │
│                                                                         │
│  2. KEYWORD DETECTION                                                   │
│     viz_keywords = ['visualize', 'plot', 'chart', 'graph', 'show',     │
│                     'display', 'pie', 'bar', 'line', 'scatter', ...]   │
│     └─ No keywords? → No visualization                                 │
│                                                                         │
│  3. LLM ANALYSIS                                                        │
│     ├─ Analyze question + data info + sample                           │
│     ├─ Return VisualizationResponse model                              │
│     └─ On failure → Fallback to rule-based                             │
│                                                                         │
│  4. RULE-BASED FALLBACK                                                 │
│     _simple_viz_recommendation()                                       │
│     ├─ 'box'/'distribution' → Box plot                                 │
│     └─ Default → Bar chart                                             │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### VisualizationResponse Model

```python
class VisualizationResponse(BaseModel):
    should_visualize: bool                # Create visualization?
    chart_types: List[str]                # Recommended types
    primary_chart: str                    # Primary recommendation
    x_axis: Optional[str]                 # X-axis column
    y_axis: Optional[str]                 # Y-axis column(s)
    color_by: Optional[str]               # Color grouping column
    title: str                            # Chart title
    visualization_rationale: str          # Why this visualization
```

### Chart Creation Features

```python
# Dask Compatibility
- Automatically converts Dask to Pandas
- Samples to 10,000 rows if larger
- Uses ensure_pandas() for consistency

# Smart Column Selection
- normalize_axis(): Case/quote insensitive matching
- _select_default_columns(): Auto-select categorical/numeric
- Handles missing y_axis by computing counts

# Category Ordering
- infer_range_category_order(): Smart ordering for ranges
- Handles: '<20', '20-30', '60+' style categories

# Styling
- Plotly template with consistent styling
- Interactive legends, hover, gridlines
- Height: 500px standard
```

---





## 7. DATABASE & VECTOR STORAGE

### SQLite Database

```python
# Connection setup
conn = sqlite3.connect(source_db_path, check_same_thread=False)

# SQLAlchemy engine for LangChain
engine = create_engine(f"sqlite:///{source_db_path}")
db = SQLDatabase(engine, sample_rows_in_table_info=0)  # Prevent datetime parsing errors
```

### ChromaDB Vector Database

```python
# Client initialization
chroma_client = chromadb.PersistentClient(
    path=vector_db_path,
    settings=Settings(anonymized_telemetry=False)
)

# Collections
table_collection = chroma_client.get_collection("table_metadata")
column_collection = chroma_client.get_collection("column_metadata")

# Embedding model
embedding_model = "nomic-embed-text"  # 768-dimensional embeddings
```

### Metadata Structure

```python
# Table metadata from vector DB
table_metadata = {
    "table_name": {
        "description": "Business description",
        "category": "category",
        "row_count": 10000,
        "column_count": 15
    }
}

# Column metadata from vector DB
column_metadata = {
    "table_name": {
        "column_name": {
            "data_type": "VARCHAR",
            "description": "Business description",
            "sample_values": ["val1", "val2"]
        }
    }
}
```











---

## 8. PARALLEL PROCESSING ARCHITECTURE

### ThreadPoolExecutor Setup

```python
# Initialization (in QueryAgentEnhanced.__init__)
self._executor = ThreadPoolExecutor(max_workers=3)
```

### Parallel Execution Pattern

```python
def _execute_parallel(self, tasks: List[callable]) -> List[Any]:
    """Execute multiple tasks in parallel"""
    try:
        futures = [self._executor.submit(task) for task in tasks]
        return [future.result() for future in futures]
    except Exception as e:
        logger.error(f"Parallel execution failed: {e}")
        # Fallback to sequential
        return [task() for task in tasks]
```

### Parallel Use Cases

```python
# Example: Answer generation + Visualization check
def task_answer():
    return self._generate_answer(question, df, final_sql)

def task_viz_check():
    return self._should_visualize(question, df)

# Execute both simultaneously
answer, viz_response = self._execute_parallel([task_answer, task_viz_check])
```

### Cleanup

```python
def close(self):
    """Close database connection and cleanup resources"""
    if self.conn:
        self.conn.close()
    if hasattr(self, '_executor'):
        self._executor.shutdown(wait=True)
```







---

## 9. SAFETY & PERFORMANCE GUARDRAILS

### Memory Safety

```python
# Size thresholds
MAX_DASHBOARD_ROWS = 100_000

# Safety limits for non-aggregated queries
if is_viz_request:
    sql = sql.rstrip(';') + ' LIMIT 10000'
else:
    sql = sql.rstrip(';') + ' LIMIT 1000'

# Large result regeneration
if estimated_rows > MAX_DASHBOARD_ROWS:
    # Regenerate with aggregation hints
    aggregation_prompt = "...please regenerate with GROUP BY..."
    # Fallback: LIMIT 100000
```

### Performance Caches

```python
# Three-tier caching system
_metadata_cache = {}       # Metadata retrieval results
_embedding_cache = {}      # Semantic embeddings (hash-based)
_sql_validation_cache = {} # SQL validation results
_row_count_cache = {}      # Row count estimations (global)
```

### Connection Verification

```python
def test_ollama_connection(self) -> bool:
    """Cached connection test"""
    if self._ollama_connection_verified:
        return True
    # Test connection and cache result
```

### Error Recovery

```python
# SQL generation retry (3 attempts)
for attempt in range(max_retries):
    try:
        sql_query = self.query_chain.invoke(...)
        if valid:
            return sql_query
    except:
        last_error = str(e)

# SQL execution retry with error feedback
for exec_attempt in range(2):
    try:
        df = from_sql(final_sql, conn)
        break
    except:
        # Regenerate SQL using error message
        repair_prompt = self._augment_prompt_with_error(...)
```
















---

## 10. CLASS & FUNCTION REFERENCE

### QueryAgentEnhanced Methods

| Method | Parameters | Returns | Description |
|--------|------------|---------|-------------|
| `__init__` | source_db_path, vector_db_path, llm_model, ... | None | Initialize agent |
| `answer_question_with_context` | question, reuse_data=False | Dict | Main entry point |
| `_analyze_question_intent` | question | IntentAnalysis | Classify intent |
| `_build_context_prompt` | question, intent | str | Build LLM prompt |
| `_check_previous_reference` | question | Tuple[bool, DataFrame] | Check for references |
| `_process_new_query` | question, intent | Dict | Process new query |
| `_generate_sql_with_retry` | question, context, metadata, retries | str | Generate SQL |
| `_clean_sql` | query | str | Clean SQL output |
| `_validate_and_fix_tables` | sql_query | str | Validate/fix SQL |
| `_add_safety_limits` | sql, question | str | Add LIMIT clauses |
| `_validate_result_size` | sql | Dict | Check result size |
| `_generate_answer` | question, df, sql | str | Generate NL answer |
| `_should_visualize` | question, df | VisualizationResponse | Check for viz |
| `_create_visualization` | df, viz_response | go.Figure | Create chart |
| `_handle_revisualization` | question, df | Dict | Re-visualize data |
| `_handle_transformation` | question, df | Dict | Transform data |
| `_update_conversation_state` | question, result, intent | None | Update state |
| `_retrieve_metadata` | question, top_k | str | Get vector metadata |
| `get_summary` | None | Dict | Get DB summary |
| `export_conversation` | None | Dict | Export conversation |
| `close` | None | None | Cleanup resources |

### ConversationState Methods

| Method | Parameters | Returns | Description |
|--------|------------|---------|-------------|
| `add_message` | message | None | Add to history |
| `add_data_context` | context | None | Add data context |
| `add_visualization` | viz | None | Add viz record |
| `get_recent_messages` | n=5 | List[Message] | Get last N messages |
| `get_latest_dataframe` | None | Optional[DataFrame] | Get latest DF |
| `clear_old_contexts` | max_keep=3 | None | Cleanup contexts |
| `export_conversation` | None | Dict | Export to dict |
| `import_conversation` | data | None | Import from dict |

### DataFrameFactory Methods

| Method | Parameters | Returns | Description |
|--------|------------|---------|-------------|
| `estimate_row_count` | sql, conn | int | Fast row estimation |
| `from_sql` | sql, conn, force_pandas, force_dask | UnifiedDataFrame | Load data |
| `to_pandas` | df | pd.DataFrame | Convert to Pandas |
| `is_dask` | df | bool | Check if Dask |
| `is_pandas` | df | bool | Check if Pandas |
| `get_length` | df | int | Get row count |
| `get_columns` | df | List[str] | Get column names |
| `head` | df, n | pd.DataFrame | Get first N rows |
| `copy` | df | UnifiedDataFrame | Copy DataFrame |
| `empty_check` | df | bool | Check if empty |
| `select_dtypes` | df, include, exclude | UnifiedDataFrame | Filter by dtype |

---

## 11. CONFIGURATION & PARAMETERS

### Environment Variables

```bash
# Optional .env file configuration
OLLAMA_BASE_URL=http://localhost:11434
```

### Default Configuration

```python
# QueryAgentEnhanced defaults
LLM_MODEL = "qwen2.5:7b"
VECTOR_DB_PATH = "./chroma_db_768dim"
EMBEDDING_MODEL = "nomic-embed-text"
TEMPERATURE = 0.0
MAX_CONTEXT_MESSAGES = 10
MAX_DATA_CONTEXTS = 20

# DataFrameFactory defaults
SMALL_DATA_THRESHOLD = 100_000
MEDIUM_DATA_THRESHOLD = 10_000_000
DASK_PARTITIONS = 8
ENABLE_DASK = True

# Safety limits
MAX_DASHBOARD_ROWS = 100_000
VIZ_LIMIT = 10_000
RAW_DATA_LIMIT = 1_000

# Gradio defaults
SERVER_NAME = "0.0.0.0"
SERVER_PORT = 6969
DEFAULT_DB = "analysis.db"
```

---

## 12. ERROR HANDLING & RECOVERY

### Error Categories

| Category | Handling Strategy |
|----------|-------------------|
| **Ollama Connection** | Return error message, skip LLM calls |
| **SQL Generation** | Retry up to 3 times with simplified prompt |
| **SQL Execution** | Retry with error feedback in prompt |
| **Result Size** | Regenerate with aggregation, fallback LIMIT |
| **Visualization** | Fall back to simple rule-based recommendation |
| **JSON Parsing** | Use fallback data extraction |
| **Conversation Load** | Return empty history with error message |

### Logging Strategy

```python
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Log levels used:
# INFO - Normal operations, timing, backend info
# WARNING - Non-fatal issues, fallbacks
# ERROR - Failures with details (exc_info=True)
# DEBUG - Detailed SQL cleaning, cache hits
```

---

## 13. FUTURE DEVELOPMENT ROADMAP

### Potential Enhancements

1. **Multi-Database Support**
   - PostgreSQL, MySQL, SQL Server adapters
   - Connection pooling for concurrent users

2. **Advanced Caching**
   - Redis-based distributed cache
   - Query result caching with TTL

3. **Security Improvements**
   - SQL injection protection (parameterized queries)
   - User authentication integration

4. **Performance Optimization**
   - Async LLM calls
   - WebSocket for streaming responses

5. **Enhanced Visualization**
   - More chart types (heatmaps, treemaps)
   - Dashboard builder
   - Export to PDF/PNG

6. **Multi-User Support**
   - Session management
   - User-specific conversation history

7. **Model Fine-Tuning**
   - Domain-specific SQL generation
   - Custom prompt templates

---

## APPENDIX: File Structure

```
Chat-with-DB/
├── app_gradio_enhanced.py      # Gradio web interface
├── QueryAgent_Ollama_Enhanced.py # Core agent logic
├── conversation_manager.py      # Conversation state management
├── dataframe_factory.py         # Pandas/Dask routing
├── requirements.txt             # Python dependencies
├── chroma_db_768dim/           # Vector database storage
│   ├── chroma.sqlite3
│   └── [collection_uuids]/
├── conversations/              # Saved conversation JSON files
│   └── [uuid].json
└── PRE/                        # Preprocessing utilities
    ├── csv_to_db.py
    ├── excel_to_db.py
    └── analyze_existing_db.py
```

---

**Document Version:** 3.0  
**Generated:** January 13, 2026  
**Components Documented:**
- QueryAgent_Ollama_Enhanced.py (~2,450 lines)
- conversation_manager.py (~212 lines)
- dataframe_factory.py (~436 lines)
- app_gradio_enhanced.py (~517 lines)
