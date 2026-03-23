# Chat-with-DB: Comprehensive RAG System Documentation

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Architecture Overview](#2-architecture-overview)
3. [Component Deep Dive](#3-component-deep-dive)
4. [Data Flow & Processing](#4-data-flow--processing)
5. [Vector Search Mechanism](#5-vector-search-mechanism)
6. [SQL Generation Pipeline](#6-sql-generation-pipeline)
7. [Answer Generation](#7-answer-generation)
8. [Visualization Pipeline](#8-visualization-pipeline)
9. [Conversation & Memory Management](#9-conversation--memory-management)
10. [UI System](#10-ui-system)
11. [Error Handling](#11-error-handling)
12. [Performance Optimizations](#12-performance-optimizations)
13. [Function Reference](#13-function-reference)
14. [Developer Guide](#14-developer-guide)
---

## 1. System Overview

### What is This System?

This is a **Retrieval-Augmented Generation (RAG)** system that enables natural language conversations with SQL databases. Users can ask questions in plain English, and the system:

1. **Understands** the question using LLM (Large Language Model)
2. **Retrieves** relevant database schema information using vector search
3. **Generates** appropriate SQL queries    
4. **Executes** queries and processes results
5. **Visualizes** data with intelligent chart recommendations
6. **Responds** with natural language answers

### Key Technologies

| Component | Technology | Purpose |
|-----------|------------|---------|
| LLM Backend | Ollama (local) | Text generation, SQL creation |
| Vector Database | ChromaDB | Semantic metadata search |
| SQL Database | SQLite | Data storage |
| Embeddings      | nomic-embed-text | 768-dimensional vectors |
| UI Framework    | Gradio | Web interface |
| Visualization   | Plotly | Interactive charts |
| Data Processing | Pandas/Dask | DataFrame operations |
| LLM Framework   | LangChain | LLM orchestration |

### System Flow (High-Level)

```mermaid
flowchart LR
    A[User Question] --> B[Intent Analysis]
    B --> C[Vector Search]
    C --> D[SQL Generation]
    D --> E[Query Execution]
    E --> F[Answer Generation]
    F --> G[Visualization]
    G --> H[Response to User]
```

---

## 2. Architecture Overview

### 2.1 Three-Layer Architecture

```mermaid
flowchart TB
    subgraph "Presentation Layer"
        UI[Gradio UI<br/>app_gradio_enhanced.py]
    end
    
    subgraph "Application Layer"
        QA[QueryAgentEnhanced<br/>Core Processing Engine]
        CM[ConversationManager<br/>State Management]
        DF[DataFrameFactory<br/>Data Processing]
    end
    
    subgraph "Data Layer"
        SQLite[(SQLite DB<br/>Source Data)]
        ChromaDB[(ChromaDB<br/>Vector Store)]
        JSON[JSON Files<br/>Conversation History]
    end
    
    UI --> QA
    QA --> CM
    QA --> DF
    QA --> SQLite
    QA --> ChromaDB
    CM --> JSON
```

### 2.2 File Structure

```
Chat-with-DB/
├── app_gradio_enhanced.py      # UI Layer - Gradio web interface
├── QueryAgent_Ollama_Enhanced.py # Core Engine - Main processing
├── conversation_manager.py     # State Management - Memory & history
├── dataframe_factory.py        # Data Layer - Pandas/Dask routing
├── requirements.txt            # Dependencies
├── chroma_db_768dim/           # Vector database storage
├── conversations/              # Saved conversation JSON files
└── PRE/
    ├── analyze_existing_db.py  # Database analyzer (one-time setup)
    ├── csv_to_db.py            # CSV import utility
    └── excel_to_db.py          # Excel import utility
```

### 2.3 Component Interaction Flow

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Gradio UI
    participant QA as QueryAgent
    participant VDB as ChromaDB
    participant LLM as Ollama LLM
    participant DB as SQLite
    participant VIZ as Plotly

    U->>UI: Ask question
    UI->>QA: answer_question_with_context()
    QA->>QA: _analyze_question_intent()
    QA->>VDB: search_tables/columns()
    VDB-->>QA: Relevant metadata
    QA->>LLM: Generate SQL
    LLM-->>QA: SQL query
    QA->>DB: Execute SQL
    DB-->>QA: Results (DataFrame)
    QA->>LLM: Generate answer
    LLM-->>QA: Natural language answer
    QA->>VIZ: Create visualization
    VIZ-->>QA: Plotly figure
    QA-->>UI: Complete response
    UI-->>U: Display answer + chart
```

---

## 3. Component Deep Dive

### 3.1 QueryAgentEnhanced (Core Engine)

**File:** `QueryAgent_Ollama_Enhanced.py`

This is the brain of the system. It orchestrates all operations from receiving a question to generating a response.

#### Constructor Parameters

```python
def __init__(
    self,
    source_db_path: str,           # Path to SQLite database
    vector_db_path: str,           # Path to ChromaDB directory (default: "./chroma_db_768dim")
    llm_model: str,                # Ollama model name (default: "qwen2.5:7b")
    conversation_state: Optional,   # Existing conversation state
    max_context_messages: int,     # Max history messages (default: 10)
    max_data_contexts: int,        # Max data contexts to keep (default: 20)
    temperature: float,            # LLM temperature (default: 0.0)
    ollama_base_url: str,          # Ollama API URL (default: "http://localhost:11434")
    embedding_model: str           # Embedding model (default: "nomic-embed-text")
)
```

#### Initialization Flow

```mermaid
flowchart TD
    A[Constructor Called] --> B[Store Configuration]
    B --> C[Initialize Caches]
    C --> D[Create ThreadPoolExecutor]
    D --> E[Connect to SQLite]
    E --> F[Create SQLAlchemy Engine]
    F --> G[Setup Vector Database]
    G --> H[Load Table Metadata]
    H --> I[Load Column Metadata]
    I --> J[Initialize LLM ChatOllama]
    J --> K[Create SQL Query Chain]
    K --> L[Initialize Parsers]
    L --> M[Agent Ready]
```

#### Key Attributes

| Attribute | Type | Purpose |
|-----------|------|---------|
| `self.conn` | sqlite3.Connection | Direct database connection |
| `self.db` | SQLDatabase | LangChain SQL wrapper |
| `self.llm` | ChatOllama | LLM interface |
| `self.chroma_client` | PersistentClient | Vector database client |
| `self.table_collection` | Collection | Table metadata vectors |
| `self.column_collection` | Collection | Column metadata vectors |
| `self.conversation_state` | ConversationState | Current conversation |
| `self._executor` | ThreadPoolExecutor | Parallel processing |
| `self._metadata_cache` | Dict | Cached metadata lookups |
| `self._embedding_cache` | Dict | Cached embeddings |
| `self._sql_validation_cache` | Dict | Cached SQL validations |

### 3.2 ConversationState (Memory Manager)

**File:** `conversation_manager.py`

Manages conversation history, data contexts, and visualization records.

#### Data Classes

```python
@dataclass
class Message:
    """Single conversation message"""
    role: str                          # "user" or "assistant"
    content: str                       # Message text
    timestamp: datetime                # When sent
    sql_query: Optional[str]           # SQL if applicable
    dataframe_snapshot: Optional[Dict] # Data sample
    visualization: Optional[str]       # Chart type
    figure_json: Optional[str]         # Plotly JSON
    metadata: Dict                     # Additional info

@dataclass
class DataContext:
    """Dataset context from query"""
    query: str                         # SQL query
    columns: List[str]                 # Column names
    row_count: int                     # Number of rows
    sample_data: Dict                  # Data sample
    timestamp: datetime                # When created

@dataclass
class VisualizationRecord:
    """Visualization history"""
    question: str                      # User question
    chart_type: str                    # Type of chart
    data_summary: str                  # Data description
    timestamp: datetime                # When created
```

#### ConversationState Methods

| Method | Purpose |
|--------|---------|
| `add_message(msg)` | Add message to history |
| `add_data_context(ctx)` | Add data context |
| `add_visualization(viz)` | Add visualization record |
| `get_recent_messages(n)` | Get last N messages |
| `get_latest_dataframe()` | Get most recent data |
| `export_conversation()` | Serialize to JSON |
| `import_conversation(data)` | Load from JSON |

### 3.3 DataFrameFactory (Data Processing)

**File:** `dataframe_factory.py`

Provides intelligent routing between Pandas and Dask based on data size.

#### Thresholds

```python
SMALL_DATA_THRESHOLD = 100_000      # < 100K rows -> Pandas
MEDIUM_DATA_THRESHOLD = 10_000_000  # 100K-10M rows -> Dask (optimized)
# > 10M rows -> Dask (full)
```

#### Data Routing Flow

```mermaid
flowchart TD
    A[SQL Query] --> B{Estimate Row Count}
    B --> C{< 100K rows?}
    C -->|Yes| D[Use Pandas]
    C -->|No| E{< 10M rows?}
    E -->|Yes| F[Use Dask Optimized<br/>2-4 partitions]
    E -->|No| G[Use Dask Full<br/>8+ partitions]
    D --> H[Return DataFrame]
    F --> H
    G --> H
```

#### Key Functions

| Function | Purpose |
|----------|---------|
| `from_sql(sql, conn)` | Load data with auto-routing |
| `to_pandas(df)` | Convert any DataFrame to Pandas |
| `ensure_pandas(df, max_rows)` | Guarantee Pandas, optionally limit rows |
| `get_backend_name(df)` | Get "Pandas" or "Dask" string |
| `estimate_row_count(sql, conn)` | Fast row count estimation |

---

## 4. Data Flow & Processing

### 4.1 Complete Question Processing Flow

```mermaid
flowchart TD
    A[User Question] --> B[answer_question_with_context]
    B --> C[_analyze_question_intent]
    C --> D{Intent Type?}
    
    D -->|new_query| E[_process_new_query]
    D -->|re_visualize| F[_handle_revisualization]
    D -->|transform| G[_handle_transformation]
    D -->|clarify/combine| H[_process_with_existing_data]
    
    E --> I[_build_context_prompt]
    I --> J[_retrieve_metadata]
    J --> K[_generate_sql_with_retry]
    K --> L[_clean_sql]
    L --> M[_validate_and_fix_tables]
    M --> N[_add_safety_limits]
    N --> O[Execute SQL]
    O --> P{Success?}
    P -->|No| Q[Retry with Error Feedback]
    Q --> K
    P -->|Yes| R[Parallel Execution]
    
    R --> S[_generate_answer]
    R --> T[_should_visualize]
    
    S --> U[Combine Results]
    T --> V{Visualize?}
    V -->|Yes| W[_create_visualization]
    V -->|No| U
    W --> U
    
    U --> X[_update_conversation_state]
    X --> Y[Return Response]
```

### 4.2 Intent Analysis

The system uses **heuristic-based intent detection** for performance (saves LLM calls).

```python
# Intent Types
class QuestionIntent(str, Enum):
    NEW_QUERY = "new_query"       # Fresh database query
    RE_VISUALIZE = "re_visualize" # Create chart from existing data
    TRANSFORM = "transform"       # Filter/sort/calculate existing data
    COMBINE = "combine"           # Join multiple data sources
    COMPARE = "compare"           # Compare datasets
    CLARIFY = "clarify"           # Explain previous results
```

#### Intent Detection Rules

```mermaid
flowchart TD
    A[Question] --> B{Contains visualization keywords?<br/>chart, graph, plot, draw}
    B -->|Yes| C[RE_VISUALIZE]
    B -->|No| D{Contains transform keywords?<br/>calculate, filter, sort, group}
    D -->|Yes| E[TRANSFORM]
    D -->|No| F{Contains compare keywords?<br/>compare, vs, difference}
    F -->|Yes| G[COMPARE]
    F -->|No| H{Contains clarify keywords?<br/>explain, why, mean}
    H -->|Yes| I[CLARIFY]
    H -->|No| J{Contains combine keywords?<br/>join, merge, union}
    J -->|Yes| K[COMBINE]
    J -->|No| L[NEW_QUERY]
```

### 4.3 Data Processing Pipeline

```mermaid
flowchart LR
    subgraph "Input"
        SQL[SQL Query]
    end
    
    subgraph "Row Estimation"
        EST[estimate_row_count]
        EST --> CACHE{Cached?}
        CACHE -->|Yes| HIT[Return cached]
        CACHE -->|No| STATS[Check sqlite_stat1]
        STATS --> COUNT[Fast COUNT]
        COUNT --> SAVE[Cache result]
    end
    
    subgraph "Routing"
        ROUTE{Size check}
        ROUTE -->|Small| PD[Pandas read_sql]
        ROUTE -->|Medium| DASK_OPT[Dask optimized]
        ROUTE -->|Large| DASK_FULL[Dask full]
    end
    
    subgraph "Output"
        DF[UnifiedDataFrame]
    end
    
    SQL --> EST
    HIT --> ROUTE
    SAVE --> ROUTE
    PD --> DF
    DASK_OPT --> DF
    DASK_FULL --> DF
```

---

## 5. Vector Search Mechanism

### 5.1 How Vector Search Works

The system uses **semantic search** to find relevant database metadata based on the user's question.

```mermaid
flowchart TD
    subgraph "Pre-processing (One-time)"
        A[analyze_existing_db.py] --> B[Extract Table Metadata]
        B --> C[Generate LLM Descriptions]
        C --> D[Create Embeddings]
        D --> E[Store in ChromaDB]
    end
    
    subgraph "Runtime Query"
        Q[User Question] --> EMB[Generate Query Embedding]
        EMB --> SEARCH[Vector Similarity Search]
        SEARCH --> RESULTS[Top-K Relevant Metadata]
    end
    
    E --> SEARCH
```

### 5.2 ChromaDB Collections

The system maintains two collections:

#### Table Collection (`table_metadata`)
```python
{
    "id": "table_name",
    "document": "Description + business context...",
    "embedding": [768 floats],
    "metadata": {
        "table_name": "sales",
        "description": "Sales transactions...",
        "category": "financial",
        "business_context": "...",
        "row_count": 50000,
        "column_count": 12
    }
}
```

#### Column Collection (`column_metadata`)
```python
{
    "id": "table_name.column_name",
    "document": "Column description + business meaning...",
    "embedding": [768 floats],
    "metadata": {
        "table_name": "sales",
        "column_name": "amount",
        "sql_type": "REAL",
        "python_type": "float",
        "business_meaning": "Transaction amount in USD"
    }
}
```

### 5.3 Embedding Generation

```python
def _get_embedding(self, text: str) -> List[float]:
    """
    1. Send POST request to Ollama API
    2. Endpoint: /api/embeddings
    3. Model: nomic-embed-text (768 dimensions)
    4. Returns list of 768 floats
    """
    response = requests.post(
        f"{self.ollama_base_url}/api/embeddings",
        json={"model": "nomic-embed-text", "prompt": text}
    )
    return response.json()["embedding"]
```

### 5.4 Semantic Search Process

```mermaid
sequenceDiagram
    participant Q as Question
    participant EMB as Embedding Service
    participant VDB as ChromaDB
    participant RES as Results

    Q->>EMB: Generate embedding
    EMB-->>Q: 768-dim vector
    Q->>VDB: query(embedding, n_results=5)
    VDB->>VDB: Cosine similarity search
    VDB-->>RES: Top-K documents + metadata
    RES->>RES: Format for LLM prompt
```

---

## 6. SQL Generation Pipeline

### 6.1 SQL Generation Flow

```mermaid
flowchart TD
    A[User Question] --> B[Build Context Prompt]
    B --> C[Retrieve Vector Metadata]
    C --> D[Combine Prompts]
    D --> E[Invoke LangChain SQL Chain]
    E --> F[Clean SQL Response]
    F --> G[Validate Tables/Columns]
    G --> H[Add Safety Limits]
    H --> I{Validate Result Size}
    I -->|Too Large| J[Regenerate with Aggregation]
    I -->|Safe| K[Execute Query]
    J --> K
    K --> L{Success?}
    L -->|No| M[Retry with Error Feedback]
    M --> E
    L -->|Yes| N[Return DataFrame]
```

### 6.2 SQL Cleaning Steps

The `_clean_sql()` method performs extensive sanitization:

```python
# Step 1: Remove markdown fences
query = re.sub(r"```\w*", "", query)

# Step 2: Extract SQL from text
# Handles "SQLQuery:", "Here's the query:", etc.

# Step 3: Keep only SELECT/WITH statements
# Removes INSERT, UPDATE, DELETE

# Step 4: Fix syntax issues
query = self._fix_sql_syntax(query)

# Step 5: Balance quotes
query = self._balance_sql_quotes(query)
```

### 6.3 SQL Validation & Fixing

```mermaid
flowchart TD
    A[Raw SQL] --> B[Get Valid Tables from DB]
    B --> C[Extract CTE Names]
    C --> D[Analyze Query Aliases]
    D --> E{Invalid Tables in JOINs?}
    E -->|Yes| F[Remove Invalid JOINs]
    F --> G[Fix Column References]
    E -->|No| H[Validate Column References]
    G --> H
    H --> I[Fix Window Functions]
    I --> J[Cleanup Broken Clauses]
    J --> K[Return Fixed SQL]
```

### 6.4 Safety Limits

```python
def _add_safety_limits(self, sql: str, question: str) -> str:
    """
    Strategy:
    1. If query has aggregation (GROUP BY, SUM, etc.) -> No limit needed
    2. If visualization requested + no aggregation -> LIMIT 10000
    3. If raw data request -> LIMIT 1000
    """
```

### 6.5 Retry Logic

```mermaid
flowchart TD
    A[Generate SQL] --> B{Attempt 1}
    B -->|Success| C[Return SQL]
    B -->|Fail| D[Simplified Prompt]
    D --> E{Attempt 2}
    E -->|Success| C
    E -->|Fail| F[Even Simpler Prompt]
    F --> G{Attempt 3}
    G -->|Success| C
    G -->|Fail| H[Raise Exception]
```

---

## 7. Answer Generation

### 7.1 Answer Generation Process

```mermaid
flowchart TD
    A[Question + DataFrame] --> B[Check if Empty]
    B -->|Empty| C[Return "No results found"]
    B -->|Has Data| D[Create Data Summary]
    D --> E[Get Sample Data as String]
    E --> F[Build Answer Prompt]
    F --> G[Invoke LLM]
    G --> H[Parse Response]
    H --> I[Return Answer]
```

### 7.2 Answer Prompt Structure

```python
answer_prompt = f"""You are a careful data analyst. 
Answer using ONLY the data shown below.
Do NOT mention charts/plots/graphs/visualizations.

Question: {question}

Data summary: Found {row_count} rows with columns: {columns}

Columns (name(type)): {column_types}

Sample data (may be truncated):
{sample_data}

Answer format requirements:
1) Start with a direct 1–2 sentence answer.
2) Then provide 3–6 bullets with the most important findings.
3) If data is insufficient, say so explicitly.
4) Plain text only. No SQL. No Python.
"""
```

### 7.3 Parallel Execution

Answer generation and visualization checking happen simultaneously:

```python
def task_answer():
    return self._generate_answer(question, df, sql)

def task_viz_check():
    return self._should_visualize(question, df)

# Execute both in parallel
answer, viz_response = self._execute_parallel([task_answer, task_viz_check])
```

---

## 8. Visualization Pipeline

### 8.1 Visualization Decision Flow

```mermaid
flowchart TD
    A[DataFrame + Question] --> B{Empty or < 2 rows?}
    B -->|Yes| C[No Visualization]
    B -->|No| D{Visualization Keywords?}
    D -->|No| C
    D -->|Yes| E[Try LLM Recommendation]
    E --> F{LLM Success?}
    F -->|Yes| G[Use LLM Response]
    F -->|No| H[Use Rule-Based Fallback]
    G --> I[VisualizationResponse]
    H --> I
```

### 8.2 VisualizationResponse Model

```python
class VisualizationResponse(BaseModel):
    should_visualize: bool      # Whether to create chart
    chart_types: List[str]      # All recommended types
    primary_chart: str          # Main chart type
    x_axis: Optional[str]       # X-axis column
    y_axis: Optional[str]       # Y-axis column
    color_by: Optional[str]     # Grouping column
    title: str                  # Chart title
    visualization_rationale: str # Why this chart
```

### 8.3 Chart Types Supported

| Chart Type | Use Case |
|------------|----------|
| `bar` | Categorical comparisons |
| `multiple_bar` | Grouped comparisons |
| `line` | Time series, trends |
| `pie` | Part-to-whole relationships |
| `scatter` | Correlations |
| `histogram` | Distributions |
| `box` | Statistical distributions |

### 8.4 Visualization Creation Flow

```mermaid
flowchart TD
    A[DataFrame + VizResponse] --> B{Is Dask?}
    B -->|Yes| C{> 10K rows?}
    C -->|Yes| D[Sample 10K rows]
    C -->|No| E[Compute to Pandas]
    B -->|No| F[Use Pandas directly]
    D --> G[Normalize Axes]
    E --> G
    F --> G
    G --> H{All Categorical?}
    H -->|Yes| I[Compute Counts]
    H -->|No| J[Use Data Directly]
    I --> K[Create Plotly Figure]
    J --> K
    K --> L[Apply Styling]
    L --> M[Return Figure]
```

### 8.5 Intelligent Features

#### Automatic Count Aggregation
```python
# When all columns are categorical (no numeric), 
# the system automatically computes counts:
df_counts = df.groupby([x_col, color_col]).size().reset_index(name='count')
```

#### Range Category Ordering
```python
# Categories like "<20", "20-30", "60+" are automatically
# sorted in logical order, not alphabetically
def infer_range_category_order(values):
    # Parses range patterns and returns sorted order
```

---

## 9. Conversation & Memory Management

### 9.1 Memory Architecture

```mermaid
flowchart TD
    subgraph "Runtime Memory"
        CS[ConversationState]
        MSGS[Messages List]
        DC[Data Contexts]
        VIZ[Visualization Records]
    end
    
    subgraph "Persistent Storage"
        JSON[JSON Files<br/>conversations/]
    end
    
    CS --> MSGS
    CS --> DC
    CS --> VIZ
    CS <--> JSON
```

### 9.2 Conversation Lifecycle

```mermaid
sequenceDiagram
    participant U as User
    participant UI as UI
    participant CS as ConversationState
    participant FS as File System

    U->>UI: Start Chat
    UI->>CS: new ConversationState()
    U->>UI: Ask Question
    UI->>CS: add_message(user_msg)
    UI->>CS: add_message(assistant_msg)
    UI->>CS: add_data_context()
    UI->>CS: add_visualization()
    UI->>FS: save_current_conversation()
    U->>UI: Close/Switch Chat
    UI->>CS: export_conversation()
    UI->>FS: Write JSON
```

### 9.3 Context Building for Multi-Turn

```python
def _build_context_prompt(self, question: str, intent: IntentAnalysis) -> str:
    """
    Builds context-aware prompt including:
    1. Recent successful SQL queries
    2. Previous result columns
    3. Current data context
    4. Dashboard-friendly hints (for viz requests)
    """
```

### 9.4 Data Context Management

```python
# Keep only last 10 data contexts to manage memory
if len(self.data_contexts) > 10:
    self.data_contexts = self.data_contexts[-10:]
```

### 9.5 Conversation Persistence Format

```json
{
  "conversation_id": "uuid-string",
  "start_time": "2026-01-12T10:30:00",
  "message_count": 5,
  "messages": [
    {
      "role": "user",
      "content": "Show me total sales by region",
      "timestamp": "2026-01-12T10:30:01",
      "sql_query": null,
      "has_dataframe": false,
      "visualization": null,
      "figure_json": null
    },
    {
      "role": "assistant",
      "content": "Here are the total sales by region...",
      "timestamp": "2026-01-12T10:30:05",
      "sql_query": "SELECT region, SUM(amount)...",
      "has_dataframe": true,
      "visualization": "bar",
      "figure_json": "{...plotly json...}"
    }
  ],
  "data_contexts": [...],
  "visualizations": [...]
}
```

---

## 10. UI System

### 10.1 Gradio UI Architecture

```mermaid
flowchart TD
    subgraph "UI Components"
        SB[Sidebar]
        CHAT[Chat Area]
        INPUT[Input Box]
    end
    
    subgraph "Sidebar Contents"
        SETTINGS[Settings Accordion]
        NEW[New Chat Button]
        DEL[Delete Button]
        HIST[History List]
    end
    
    subgraph "Chat Contents"
        MSG[Message Display]
        PLOT[Plotly Charts]
        TABLE[Data Tables]
    end
    
    SB --> SETTINGS
    SB --> NEW
    SB --> DEL
    SB --> HIST
    CHAT --> MSG
    CHAT --> PLOT
    CHAT --> TABLE
```

### 10.2 UI Event Flow

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Gradio UI
    participant FN as Event Handlers
    participant QA as QueryAgent

    U->>UI: Click Initialize
    UI->>FN: initialize_agent()
    FN->>QA: new QueryAgentEnhanced()
    QA-->>FN: Agent ready
    FN-->>UI: Update status

    U->>UI: Type question + Submit
    UI->>FN: process_question()
    FN->>QA: answer_question_with_context()
    QA-->>FN: Result dict
    FN-->>UI: Update chatbot + history

    U->>UI: Click history item
    UI->>FN: load_conversation()
    FN-->>UI: Reconstructed chat
```

### 10.3 Key UI Functions

| Function | Purpose |
|----------|---------|
| `initialize_agent()` | Create QueryAgentEnhanced |
| `process_question()` | Handle user question |
| `start_new_chat()` | Reset conversation state |
| `load_conversation()` | Load saved conversation |
| `delete_conversation()` | Remove conversation file |
| `save_current_conversation()` | Persist to JSON |
| `get_conversation_list()` | List saved conversations |

### 10.4 History Reconstruction

When loading a saved conversation, the UI reconstructs:

```python
# For each assistant message:
1. Text answer with SQL code block
2. Interactive Plotly chart (from figure_json)
3. Data table preview (from dataframe_snapshot)
```

---

## 11. Error Handling

### 11.1 Error Handling Strategy

```mermaid
flowchart TD
    A[Error Occurs] --> B{Error Type?}
    B -->|Connection| C[Check Ollama Running]
    B -->|SQL Generation| D[Retry with Simplified Prompt]
    B -->|SQL Execution| E[Retry with Error Feedback]
    B -->|Visualization| F[Use Fallback Recommendation]
    B -->|Parsing| G[Use Fallback Data]
    
    C --> H[Return Error Message]
    D --> I{Max Retries?}
    I -->|No| D
    I -->|Yes| H
    E --> J{Max Retries?}
    J -->|No| E
    J -->|Yes| H
    F --> K[Return Simple Chart]
    G --> L[Return Raw Response]
```

### 11.2 Specific Error Handlers

#### Ollama Connection
```python
def test_ollama_connection(self) -> bool:
    """
    - Checks API accessibility
    - Verifies model availability
    - Caches result for performance
    - Returns False with helpful error message
    """
```

#### SQL Generation Errors
```python
def _generate_sql_with_retry(self, question, context, metadata, max_retries=3):
    """
    Attempt 1: Full context prompt
    Attempt 2: Simplified prompt
    Attempt 3: Minimal prompt
    """
```

#### SQL Execution Errors
```python
def _augment_prompt_with_error(self, base_prompt, sql_query, error_message):
    """
    Provides error feedback to LLM for regeneration:
    - Previous SQL attempt
    - SQLite error message
    - Alias hints
    """
```

### 11.3 Graceful Degradation

| Failure Point | Fallback |
|---------------|----------|
| Vector DB unavailable | Use basic schema |
| LLM parsing fails | Use raw response |
| Visualization fails | Simple bar chart |
| Large result set | Add LIMIT clause |
| Dask computation fails | Fall back to Pandas |

---

## 12. Performance Optimizations

### 12.1 Caching Strategy

```mermaid
flowchart LR
    subgraph "Cache Types"
        EMB[Embedding Cache]
        META[Metadata Cache]
        SQL[SQL Validation Cache]
        ROW[Row Count Cache]
        CONN[Connection Cache]
    end
    
    subgraph "Cache Benefits"
        LESS[Fewer API Calls]
        FAST[Faster Response]
        MEM[Memory Efficient]
    end
    
    EMB --> LESS
    META --> FAST
    SQL --> FAST
    ROW --> FAST
    CONN --> FAST
```

### 12.2 Caching Implementation

```python
# Embedding Cache
self._embedding_cache = {}  # text_hash -> embedding_vector

# Metadata Cache  
self._metadata_cache = {}   # question_hash -> metadata_string

# SQL Validation Cache
self._sql_validation_cache = {}  # sql_hash -> validated_sql

# Row Count Cache
_row_count_cache = {}  # sql_hash -> estimated_rows
```

### 12.3 Parallel Processing

```python
# ThreadPoolExecutor with 3 workers
self._executor = ThreadPoolExecutor(max_workers=3)

# Parallel tasks example:
results = self._execute_parallel([
    task_generate_answer,    # Task 1
    task_check_visualization # Task 2
])
```

### 12.4 Dask Integration for Large Data

```mermaid
flowchart TD
    A[Query Result] --> B{Row Count}
    B -->|< 100K| C[Pandas<br/>Fast, in-memory]
    B -->|100K - 10M| D[Dask Optimized<br/>2-4 partitions]
    B -->|> 10M| E[Dask Full<br/>8+ partitions]
    
    C --> F[Operations run immediately]
    D --> G[Lazy evaluation<br/>Parallel processing]
    E --> G
```

### 12.5 Smart Row Count Estimation

```python
def estimate_row_count(sql, conn):
    """
    Fast path priorities:
    1. Check cache
    2. LIMIT clause -> use limit value
    3. GROUP BY -> estimate ~500 rows
    4. sqlite_stat1 table stats
    5. Fast COUNT on base table
    6. Subquery COUNT (last resort)
    """
```

---

## 13. Function Reference

### 13.1 QueryAgentEnhanced Methods

#### Core Methods

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `answer_question_with_context` | `question: str, reuse_data: bool` | `Dict[str, Any]` | Main entry point for questions |
| `_process_new_query` | `question: str, intent: IntentAnalysis` | `Dict[str, Any]` | Handle new database queries |
| `_handle_revisualization` | `question: str, df: UnifiedDataFrame` | `Dict[str, Any]` | Re-visualize existing data |
| `_handle_transformation` | `question: str, df: UnifiedDataFrame` | `Dict[str, Any]` | Transform existing data |

#### Intent Analysis

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `_analyze_question_intent` | `question: str` | `IntentAnalysis` | Detect question intent |
| `_check_previous_reference` | `question: str` | `Tuple[bool, Optional[DataFrame]]` | Check for context references |

#### SQL Generation

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `_generate_sql_with_retry` | `question, context, metadata, max_retries` | `str` | Generate SQL with retries |
| `_clean_sql` | `query: str` | `str` | Clean LLM SQL output |
| `_validate_and_fix_tables` | `sql_query: str` | `str` | Fix invalid references |
| `_add_safety_limits` | `sql: str, question: str` | `str` | Add automatic limits |

#### Vector Search

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `search_tables` | `query: str, n_results: int` | `Dict` | Semantic table search |
| `search_columns` | `query: str, n_results: int` | `Dict` | Semantic column search |
| `_retrieve_metadata` | `question: str, top_k: int` | `str` | Get relevant metadata |
| `_get_embedding` | `text: str` | `List[float]` | Generate embedding vector |

#### Visualization

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `_should_visualize` | `question: str, df: UnifiedDataFrame` | `VisualizationResponse` | Decide visualization |
| `_create_visualization` | `df: UnifiedDataFrame, viz_response` | `Optional[go.Figure]` | Create Plotly chart |
| `_simple_viz_recommendation` | `question: str, df: DataFrame` | `VisualizationResponse` | Fallback recommendation |

### 13.2 DataFrameFactory Methods

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `from_sql` | `sql, conn, force_pandas, force_dask` | `UnifiedDataFrame` | Load data from SQL |
| `to_pandas` | `df: UnifiedDataFrame` | `pd.DataFrame` | Convert to Pandas |
| `is_dask` | `df: UnifiedDataFrame` | `bool` | Check if Dask |
| `get_length` | `df: UnifiedDataFrame` | `int` | Get row count |
| `empty_check` | `df: UnifiedDataFrame` | `bool` | Check if empty |
| `estimate_row_count` | `sql: str, conn` | `int` | Fast row estimation |

### 13.3 ConversationState Methods

| Method | Parameters | Returns | Purpose |
|--------|------------|---------|---------|
| `add_message` | `message: Message` | `None` | Add message |
| `add_data_context` | `context: DataContext` | `None` | Add data context |
| `get_recent_messages` | `n: int` | `List[Message]` | Get recent history |
| `export_conversation` | `None` | `Dict` | Serialize to JSON |
| `import_conversation` | `data: Dict` | `None` | Load from JSON |

---

## 14. Developer Guide

### 14.1 Prerequisites

```bash
# Required Software
- Python 3.10+
- Ollama (running locally)
- SQLite database with data

# Required Ollama Models
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

### 14.2 Installation

```bash
# Clone repository
git clone <repo-url>
cd Chat-with-DB

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

### 14.3 Database Setup

```bash
# Step 1: Create/prepare your SQLite database
# Step 2: Run the analyzer to create vector metadata

cd PRE
python analyze_existing_db.py --source ../analysis.db --output ../chroma_db_768dim
```

### 14.4 Running the Application

```bash
# Start Ollama server
ollama serve

# Run the UI
python app_gradio_enhanced.py

# Access at http://localhost:6969
```

### 14.5 Adding New Features

#### Adding a New Chart Type

```python
# In _create_visualization method:
elif chart_type == "your_new_chart":
    fig = px.your_chart_function(
        df,
        x=x_axis,
        y=y_axis,
        title=title
    )
```

#### Adding a New Intent Type

```python
# 1. Add to QuestionIntent enum
class QuestionIntent(str, Enum):
    YOUR_INTENT = "your_intent"

# 2. Add detection logic in _analyze_question_intent
if any(w in q_lower for w in ["your", "keywords"]):
    intent = "your_intent"

# 3. Handle in answer_question_with_context
if intent.intent == "your_intent":
    result = self._handle_your_intent(question, df)
```

#### Adding a New LLM Provider

```python
# Replace ChatOllama initialization in __init__:
from langchain_openai import ChatOpenAI

self.llm = ChatOpenAI(
    model="gpt-4",
    api_key="your-key"
)
```

### 14.6 Configuration Options

| Variable | Default | Purpose |
|----------|---------|---------|
| `SMALL_DATA_THRESHOLD` | 100,000 | Pandas threshold |
| `MEDIUM_DATA_THRESHOLD` | 10,000,000 | Dask optimized threshold |
| `DASK_PARTITIONS` | 8 | Default Dask partitions |
| `max_context_messages` | 10 | History messages in context |
| `max_data_contexts` | 20 | Data contexts to keep |

### 14.7 Common Customizations

#### Change Default Model
```python
# In initialize_agent or QueryAgentEnhanced
agent = QueryAgentEnhanced(
    source_db_path="your.db",
    llm_model="llama3.2:3b"  # Changed
)
```

#### Increase Visualization Data Limit
```python
# In _create_visualization, change:
if total_rows > 10_000:
    # Sample to 10K
# To:
if total_rows > 50_000:
    # Sample to 50K
```

#### Custom Safety Limits
```python
# In _add_safety_limits, modify:
MAX_VIZ_ROWS = 20000  # Instead of 10000
MAX_RAW_ROWS = 5000   # Instead of 1000
```

### 14.8 Debugging Tips

```python
# Enable debug logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Check SQL being generated
logger.info(f"Generated SQL: {final_sql}")

# Inspect DataFrame
print(df.info())
print(df.head())

# Check vector search results
results = agent.search_tables("your query")
print(results)
```

### 14.9 Testing

```bash
# Run test files
cd TEST
python test_dask_integration.py
python test_intelligent_guardrails.py
python test_parallel_processing.py
```

---

## Appendix A: Complete System Flowchart

```mermaid
flowchart TB
    subgraph "User Interface Layer"
        UI[Gradio Web UI]
        HIST[Chat History]
        CHARTS[Chart Display]
    end
    
    subgraph "Application Logic Layer"
        QA[QueryAgentEnhanced]
        
        subgraph "Intent Processing"
            IA[Intent Analysis]
            CR[Context Reference Check]
        end
        
        subgraph "SQL Pipeline"
            VR[Vector Retrieval]
            SG[SQL Generation]
            SC[SQL Cleaning]
            SV[SQL Validation]
            SE[SQL Execution]
        end
        
        subgraph "Response Pipeline"
            AG[Answer Generation]
            VD[Visualization Decision]
            VC[Visualization Creation]
        end
        
        subgraph "State Management"
            CS[ConversationState]
            DC[Data Contexts]
            MH[Message History]
        end
    end
    
    subgraph "Data Layer"
        SQLITE[(SQLite<br/>Source DB)]
        CHROMA[(ChromaDB<br/>Vector Store)]
        JSON[(JSON<br/>Conversations)]
    end
    
    subgraph "External Services"
        OLLAMA[Ollama LLM]
        EMB[Embedding Model]
    end
    
    UI --> QA
    QA --> IA
    IA --> CR
    CR --> VR
    VR --> CHROMA
    VR --> SG
    SG --> OLLAMA
    SG --> SC
    SC --> SV
    SV --> SE
    SE --> SQLITE
    SE --> AG
    AG --> OLLAMA
    SE --> VD
    VD --> VC
    VC --> CHARTS
    AG --> UI
    QA --> CS
    CS --> DC
    CS --> MH
    CS --> JSON
    HIST --> JSON
    EMB --> CHROMA
```

---

## Appendix B: Glossary

| Term | Definition |
|------|------------|
| **RAG** | Retrieval-Augmented Generation - combining retrieval with LLM generation |
| **Vector Database** | Database that stores embeddings for semantic search |
| **Embedding** | Numerical representation of text in high-dimensional space |
| **ChromaDB** | Open-source vector database used for metadata storage |
| **LLM** | Large Language Model (e.g., Qwen, Llama) |
| **Ollama** | Local LLM runner for macOS/Linux/Windows |
| **Dask** | Parallel computing library for large datasets |
| **Plotly** | Interactive visualization library |
| **Gradio** | Python library for creating web UIs |
| **LangChain** | Framework for building LLM applications |
| **CTE** | Common Table Expression (SQL WITH clause) |
| **UnifiedDataFrame** | Type alias for Pandas or Dask DataFrame |

---

## Appendix C: Troubleshooting

### Ollama Not Running
```
Error: Cannot connect to Ollama
Solution: Run `ollama serve` in terminal
```

### Model Not Found
```
Error: Model 'qwen2.5:7b' not found
Solution: Run `ollama pull qwen2.5:7b`
```

### Vector Database Missing
```
Error: Vector database not found
Solution: Run analyze_existing_db.py first
```

### Memory Issues
```
Error: Out of memory
Solution: 
1. Reduce MEDIUM_DATA_THRESHOLD
2. Use force_pandas=True for testing
3. Add LIMIT to queries
```

### SQL Syntax Errors
```
Error: SQLite syntax error
Solution: Check _clean_sql and _validate_and_fix_tables output
Debug: Enable logging.DEBUG
```

---

*Document Version: 1.0*  
*Last Updated: January 2026*  
*Compatible with: Python 3.10+, Ollama 0.1+*
