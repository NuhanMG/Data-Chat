# Chat-with-DB: Detailed Technical Reference

## Table of Contents
1. [Detailed Function Documentation](#1-detailed-function-documentation)
2. [Advanced Flowcharts](#2-advanced-flowcharts)
3. [Error Scenarios & Handling](#3-error-scenarios--handling)
4. [Data Structures](#4-data-structures)
5. [Timeline & Sequence Diagrams](#5-timeline--sequence-diagrams)

---

## 1. Detailed Function Documentation

### 1.1 QueryAgentEnhanced Class

---

#### `__init__(self, ...)`

**Purpose:** Initializes the entire RAG system, connecting all components.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `source_db_path` | `str` | Required | Absolute path to the SQLite database file (e.g., `"C:/data/analysis.db"`) |
| `vector_db_path` | `str` | `"./chroma_db_768dim"` | Directory path where ChromaDB stores vector data |
| `llm_model` | `str` | `"qwen2.5:7b"` | Ollama model name for text generation |
| `conversation_state` | `Optional[ConversationState]` | `None` | Existing conversation to continue (if resuming) |
| `max_context_messages` | `int` | `10` | Number of previous messages included in LLM context |
| `max_data_contexts` | `int` | `20` | Maximum data query results to keep in memory |
| `temperature` | `float` | `0.0` | LLM creativity (0.0 = deterministic, 1.0 = creative) |
| `ollama_base_url` | `str` | `"http://localhost:11434"` | Ollama API endpoint |
| `embedding_model` | `str` | `"nomic-embed-text"` | Model for generating embeddings (768 dimensions) |

**Internal Initialization Steps:**

```python
# Step 1: Store configuration
self.source_db_path = source_db_path
self.ollama_base_url = ollama_base_url

# Step 2: Initialize caches (empty dicts)
self._metadata_cache = {}
self._embedding_cache = {}
self._sql_validation_cache = {}
self._ollama_connection_verified = False

# Step 3: Create thread pool for parallel processing
self._executor = ThreadPoolExecutor(max_workers=3)

# Step 4: Database connections
self.conn = sqlite3.connect(source_db_path, check_same_thread=False)
engine = create_engine(f"sqlite:///{source_db_path}")
self.db = SQLDatabase(engine=engine, sample_rows_in_table_info=0)

# Step 5: Vector database setup
self._setup_vector_database()
self.table_metadata = self._load_table_metadata()
self.column_metadata = self._load_column_metadata()

# Step 6: LLM initialization
self.llm = ChatOllama(
    model=llm_model,
    base_url=ollama_base_url,
    temperature=temperature,
    num_ctx=4096,        # Context window size
    num_predict=1024,    # Max tokens to generate
    repeat_penalty=1.1,  # Avoid repetition
    timeout=120          # 2-minute timeout
)

# Step 7: SQL chain and parsers
self.query_chain = create_sql_query_chain(self.llm, self.db)
self.viz_parser = PydanticOutputParser(pydantic_object=VisualizationResponse)
```

**Possible Exceptions:**
- `ConnectionError` - If Ollama is not running
- `FileNotFoundError` - If database file doesn't exist
- `sqlite3.Error` - If database is corrupted

---

#### `answer_question_with_context(self, question, reuse_data=False)`

**Purpose:** Main entry point for processing user questions.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `question` | `str` | Required | User's natural language question |
| `reuse_data` | `bool` | `False` | If True, tries to use previous DataFrame instead of new query |

**Returns:** `Dict[str, Any]`

```python
{
    "success": bool,           # Whether operation succeeded
    "question": str,           # Original question
    "sql_query": Optional[str], # Generated SQL (if applicable)
    "answer": str,             # Natural language answer
    "data": UnifiedDataFrame,  # Query results
    "visualization": Optional[Dict],  # Chart info
    "intent": str,             # Detected intent type
    "reused_data": bool,       # Whether data was reused
    "conversation_id": str,    # Current conversation ID
    "error": Optional[str]     # Error message (if failed)
}
```

**Internal Flow:**

```mermaid
flowchart TD
    A[Start] --> B[Analyze Intent]
    B --> C[Check Previous Reference]
    C --> D{Should Reuse Data?}
    D -->|Yes + RE_VISUALIZE| E[_handle_revisualization]
    D -->|Yes + TRANSFORM| F[_handle_transformation]
    D -->|Yes + Other| G[_process_with_existing_data]
    D -->|No| H[_process_new_query]
    E --> I[Update Conversation State]
    F --> I
    G --> I
    H --> I
    I --> J[Add Metadata]
    J --> K[Return Result]
```

---

#### `_analyze_question_intent(self, question)`

**Purpose:** Determines what the user wants to do (new query, transform existing data, etc.)

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | User's question to analyze |

**Returns:** `IntentAnalysis` object

**Keyword Detection Logic:**

```python
# Re-visualization keywords
["show again", "visualize", "again with", "chart", "graph", "plot", "draw"]
→ Intent: RE_VISUALIZE

# Transformation keywords
["calculate", "add", "filter", "sort", "group by", "arrange", "order by"]
→ Intent: TRANSFORM

# Comparison keywords
["compare", "difference", "vs", "versus", "diff"]
→ Intent: COMPARE

# Clarification keywords
["explain", "mean", "why", "clarify"]
→ Intent: CLARIFY

# Combination keywords
["combine", "join", "merge", "union"]
→ Intent: COMBINE

# Default
→ Intent: NEW_QUERY
```

**Reference Detection:**
```python
reference_keywords = ["that", "this", "these", "those", "previous", 
                      "last", "earlier", "above", "it", "them"]
references_previous = any(word in question.lower() for word in reference_keywords)
```

---

#### `_process_new_query(self, question, intent)`

**Purpose:** Handles brand new database queries (most common path).

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | User's question |
| `intent` | `IntentAnalysis` | Analyzed intent |

**Returns:** `Dict[str, Any]` (same structure as `answer_question_with_context`)

**Complete Internal Flow:**

```mermaid
flowchart TD
    A[Start] --> B{Ollama Connected?}
    B -->|No| C[Return Error]
    B -->|Yes| D[Check Specialized Handler]
    D -->|Matched| E[Return Specialized Result]
    D -->|No Match| F[Build Context Prompt]
    F --> G[Retrieve Vector Metadata]
    G --> H[Generate SQL with Retry]
    H --> I[Clean SQL]
    I --> J[Remove Unwanted LIMIT]
    J --> K[Validate & Fix Tables]
    K --> L[Add Safety Limits]
    L --> M[Validate Result Size]
    M -->|Too Large| N[Regenerate with Aggregation]
    M -->|Safe| O[Execute SQL]
    N --> O
    O -->|Fail| P[Retry with Error Feedback]
    P --> H
    O -->|Success| Q[Parallel: Generate Answer + Check Viz]
    Q --> R[Create Visualization if Needed]
    R --> S[Return Complete Result]
```

---

#### `_generate_sql_with_retry(self, question, context_prompt, metadata_str, max_retries=3)`

**Purpose:** Generates SQL with automatic retries on failure.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | Original question |
| `context_prompt` | `str` | Context including history |
| `metadata_str` | `str` | Vector-retrieved metadata |
| `max_retries` | `int` | Maximum retry attempts |

**Returns:** `str` (SQL query)

**Retry Strategy:**

| Attempt | Prompt Strategy |
|---------|-----------------|
| 1 | Full context + metadata |
| 2 | Simplified prompt (just question + tables) |
| 3 | Minimal prompt (just question) |

---

#### `_clean_sql(self, query)`

**Purpose:** Comprehensive SQL cleaning from LLM output.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `query` | `str` | Raw LLM output |

**Returns:** `str` (cleaned SQL)

**Cleaning Steps:**

1. **Detect malformed response** - Check if LLM echoed prompt
2. **Remove markdown fences** - Strip \`\`\`sql and \`\`\`
3. **Extract SQL from text** - Handle "Here's the query:", "SQLQuery:", etc.
4. **Find SELECT/WITH start** - Locate actual SQL beginning
5. **Keep first statement** - If multiple, use first SELECT/WITH
6. **Fix syntax issues** - Call `_fix_sql_syntax()`
7. **Balance quotes** - Call `_balance_sql_quotes()`

---

#### `_validate_and_fix_tables(self, sql_query)`

**Purpose:** Validates table/column names and fixes invalid references.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sql_query` | `str` | SQL to validate |

**Returns:** `str` (fixed SQL)

**Validation Steps:**

```mermaid
flowchart TD
    A[Input SQL] --> B[Check Cache]
    B -->|Hit| C[Return Cached]
    B -->|Miss| D[Get Valid Tables from DB]
    D --> E[Extract CTE Names]
    E --> F[Build Column Map]
    F --> G[Analyze Query Aliases]
    G --> H[Find Invalid JOIN Tables]
    H -->|Found| I[Remove Invalid JOINs]
    I --> J[Fix Column References]
    H -->|None| K[Validate References]
    J --> K
    K --> L[Fix Window Functions]
    L --> M[Cleanup Broken Clauses]
    M --> N[Cache Result]
    N --> O[Return Fixed SQL]
```

---

#### `_should_visualize(self, question, df)`

**Purpose:** Determines if and how to visualize the data.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | User's question |
| `df` | `UnifiedDataFrame` | Query results |

**Returns:** `VisualizationResponse`

**Decision Logic:**

```mermaid
flowchart TD
    A[Start] --> B{Data Empty?}
    B -->|Yes| C[No Visualization]
    B -->|No| D{< 2 Rows?}
    D -->|Yes| C
    D -->|No| E{Viz Keywords Present?}
    E -->|No| C
    E -->|Yes| F[Try LLM Recommendation]
    F -->|Success| G[Return LLM Response]
    F -->|Fail| H[Use Rule-Based Fallback]
    H --> G
```

**Visualization Keywords:**
```python
['visualize', 'plot', 'chart', 'graph', 'show', 'display', 'indicate',
 'represent', 'draw', 'diagram', 'illustration', 'picture', 'pie', 
 'bar', 'line', 'scatter', 'histogram', 'box']
```

---

#### `_create_visualization(self, df, viz_response)`

**Purpose:** Creates the actual Plotly chart.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `df` | `UnifiedDataFrame` | Data to visualize |
| `viz_response` | `VisualizationResponse` | Chart configuration |

**Returns:** `Optional[go.Figure]`

**Chart Creation Flow:**

```mermaid
flowchart TD
    A[Input] --> B{Is Dask?}
    B -->|Yes| C{> 10K rows?}
    C -->|Yes| D[Sample 10K]
    C -->|No| E[Compute All]
    B -->|No| F[Use Pandas]
    D --> G[Normalize Axes]
    E --> G
    F --> G
    G --> H{All Categorical?}
    H -->|Yes| I[Compute Counts]
    H -->|No| J[Use Data]
    I --> K{Chart Type}
    J --> K
    K -->|bar| L[px.bar]
    K -->|multiple_bar| M[Melt + px.bar grouped]
    K -->|line| N[px.line]
    K -->|pie| O[px.pie top 10]
    K -->|scatter| P[px.scatter]
    K -->|histogram| Q[px.histogram or px.bar]
    K -->|box| R[px.box]
    L --> S[Apply Styling]
    M --> S
    N --> S
    O --> S
    P --> S
    Q --> S
    R --> S
    S --> T[Return Figure]
```

---

#### `_retrieve_metadata(self, question, top_k=3)`

**Purpose:** Gets relevant table/column metadata using vector search.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | User's question |
| `top_k` | `int` | Number of results to return |

**Returns:** `str` (formatted metadata for LLM prompt)

**Process:**

1. Normalize question (lowercase, sort words)
2. Check cache using question hash
3. Generate embedding using `_get_cached_embedding()`
4. Query ChromaDB table collection
5. Format results for LLM context
6. Cache and return

---

#### `_get_embedding(self, text)`

**Purpose:** Generates embedding vector from text using Ollama.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `text` | `str` | Text to embed |

**Returns:** `List[float]` (768-dimensional vector)

**API Call:**

```python
response = requests.post(
    f"{self.ollama_base_url}/api/embeddings",
    json={
        "model": "nomic-embed-text",
        "prompt": text
    }
)
return response.json()["embedding"]
```

---

#### `_update_conversation_state(self, question, result, intent)`

**Purpose:** Updates conversation history after each interaction.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `question` | `str` | User's question |
| `result` | `Dict` | Processing result |
| `intent` | `IntentAnalysis` | Detected intent |

**Actions:**

1. Add user message with intent metadata
2. Create dataframe snapshot (columns, row count, sample)
3. Serialize visualization figure to JSON
4. Add assistant message
5. Add data context (if new query)
6. Add visualization record

---

### 1.2 DataFrameFactory Class

---

#### `estimate_row_count(sql, conn)`

**Purpose:** Fast estimation of query result size.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sql` | `str` | SQL query |
| `conn` | `sqlite3.Connection` | Database connection |

**Returns:** `int` (estimated row count)

**Estimation Strategy (in order):**

| Priority | Method | Speed |
|----------|--------|-------|
| 1 | Cache lookup | Instant |
| 2 | LIMIT clause detection | Fast |
| 3 | GROUP BY heuristic (~500) | Fast |
| 4 | sqlite_stat1 table | Fast |
| 5 | Fast COUNT on table | Medium |
| 6 | Subquery COUNT | Slow |

---

#### `from_sql(sql, conn, force_pandas=False, force_dask=False, params=None)`

**Purpose:** Loads data from SQL with automatic backend selection.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `sql` | `str` | Required | SQL query |
| `conn` | `sqlite3.Connection` | Required | Database connection |
| `force_pandas` | `bool` | `False` | Always use Pandas |
| `force_dask` | `bool` | `False` | Always use Dask |
| `params` | `tuple` | `None` | Query parameters |

**Returns:** `UnifiedDataFrame` (Pandas or Dask)

**Routing Logic:**

```python
if not ENABLE_DASK or force_pandas or params:
    return pd.read_sql_query(sql, conn, params=params)

estimated_rows = estimate_row_count(sql, conn)

if force_dask or estimated_rows > 10_000_000:
    return _load_with_dask(sql, conn, estimated_rows)
elif estimated_rows > 100_000:
    return _load_with_dask_optimized(sql, conn, estimated_rows)
else:
    return pd.read_sql_query(sql, conn)
```

---

#### `ensure_pandas(df, max_rows=None)`

**Purpose:** Guarantees a Pandas DataFrame output.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `df` | `UnifiedDataFrame` | Required | Input DataFrame |
| `max_rows` | `Optional[int]` | `None` | Maximum rows to return |

**Returns:** `pd.DataFrame`

**Logic:**

```python
if isinstance(df, dd.DataFrame):
    if max_rows and len(df) > max_rows:
        return df.head(max_rows, npartitions=-1)
    return df.compute()
else:
    if max_rows and len(df) > max_rows:
        return df.head(max_rows)
    return df
```

---

### 1.3 ConversationState Class

---

#### `add_message(self, message)`

**Purpose:** Appends a message to conversation history.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `message` | `Message` | Message to add |

---

#### `add_data_context(self, context)`

**Purpose:** Adds query result context with automatic cleanup.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `context` | `DataContext` | Data context to add |

**Memory Management:**
```python
self.data_contexts.append(context)
if len(self.data_contexts) > 10:
    self.data_contexts = self.data_contexts[-10:]  # Keep last 10
```

---

#### `export_conversation(self)`

**Purpose:** Serializes conversation to JSON-compatible dict.

**Returns:** `Dict` containing all conversation data

---

#### `import_conversation(self, data)`

**Purpose:** Loads conversation from JSON dict.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `data` | `Dict` | Exported conversation data |

---

## 2. Advanced Flowcharts

### 2.1 Complete System Timeline

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Gradio
    participant QA as QueryAgent
    participant CACHE as Caches
    participant VDB as ChromaDB
    participant LLM as Ollama
    participant DB as SQLite
    participant VIZ as Plotly
    participant FS as FileSystem

    Note over U,FS: === User Opens Application ===
    U->>UI: Open browser (localhost:6969)
    UI->>UI: Load Gradio interface
    UI-->>U: Display empty chat

    Note over U,FS: === Initialize Agent ===
    U->>UI: Click "Initialize LLM Agent"
    UI->>QA: initialize_agent(db_path, vec_db, model)
    QA->>DB: Connect to SQLite
    QA->>VDB: Connect to ChromaDB
    QA->>VDB: Load table_metadata collection
    QA->>VDB: Load column_metadata collection
    QA->>LLM: Initialize ChatOllama
    LLM-->>QA: Connection verified
    QA-->>UI: "Agent Ready"
    UI-->>U: Update status

    Note over U,FS: === First Question ===
    U->>UI: Type "Show sales by region"
    U->>UI: Press Enter
    UI->>QA: answer_question_with_context("Show sales by region")
    
    QA->>QA: _analyze_question_intent()
    Note right of QA: Intent: NEW_QUERY
    
    QA->>VDB: search_tables("sales region")
    VDB->>LLM: Get embedding
    LLM-->>VDB: [768 floats]
    VDB-->>QA: Relevant metadata
    
    QA->>LLM: Generate SQL
    LLM-->>QA: SELECT region, SUM(amount)...
    
    QA->>QA: _clean_sql()
    QA->>QA: _validate_and_fix_tables()
    QA->>CACHE: Cache SQL validation
    
    QA->>QA: _add_safety_limits()
    QA->>DB: Execute SQL
    DB-->>QA: DataFrame (500 rows)
    
    par Parallel Execution
        QA->>LLM: _generate_answer()
        LLM-->>QA: "Regional sales show..."
    and
        QA->>LLM: _should_visualize()
        LLM-->>QA: {chart_type: "bar"}
    end
    
    QA->>VIZ: _create_visualization()
    VIZ-->>QA: Plotly Figure
    
    QA->>QA: _update_conversation_state()
    QA-->>UI: Complete result dict
    
    UI->>FS: save_current_conversation()
    UI-->>U: Display answer + chart + table
```

### 2.2 SQL Cleaning Pipeline Detail

```mermaid
flowchart TD
    subgraph "Input Processing"
        A[Raw LLM Response] --> B{Contains Prompt Echo?}
        B -->|Yes| C[Return Empty - Retry]
        B -->|No| D[Remove Markdown Fences]
    end
    
    subgraph "SQL Extraction"
        D --> E[Find SQL Markers]
        E --> F{Found 'SQLQuery:' etc?}
        F -->|Yes| G[Extract After Marker]
        F -->|No| H[Search for SELECT/WITH]
        G --> I[Trim Leading Text]
        H --> I
    end
    
    subgraph "Statement Selection"
        I --> J[Split by Semicolon]
        J --> K[Find First Valid SELECT/WITH]
        K --> L[Collapse Whitespace]
    end
    
    subgraph "Syntax Fixing"
        L --> M[Fix Broken Aliases]
        M --> N[Fix ORDER BY Issues]
        N --> O[Fix GROUP BY Issues]
        O --> P[Balance Quotes]
    end
    
    subgraph "Validation"
        P --> Q{Starts with SELECT/WITH?}
        Q -->|No| R[Log Warning]
        Q -->|Yes| S[Return Clean SQL]
        R --> S
    end
```

### 2.3 Visualization Decision Tree

```mermaid
flowchart TD
    A[Question + Data] --> B{DataFrame Empty?}
    B -->|Yes| Z[No Visualization]
    B -->|No| C{Less than 2 Rows?}
    C -->|Yes| Z
    C -->|No| D[Check Question Keywords]
    
    D --> E{Contains: chart, plot, graph, visualize, show?}
    E -->|No| Z
    E -->|Yes| F[Try LLM Recommendation]
    
    F --> G{LLM Success?}
    G -->|No| H[Rule-Based Fallback]
    
    G -->|Yes| I[Parse VizResponse]
    H --> I
    
    I --> J{Chart Type?}
    J -->|bar| K[Bar Chart]
    J -->|line| L[Line Chart]
    J -->|pie| M[Pie Chart]
    J -->|scatter| N[Scatter Plot]
    J -->|histogram| O[Histogram]
    J -->|box| P[Box Plot]
    J -->|multiple_bar| Q[Grouped Bar]
    
    K --> R[Apply Styling]
    L --> R
    M --> R
    N --> R
    O --> R
    P --> R
    Q --> R
    
    R --> S[Return Plotly Figure]
```

### 2.4 Error Recovery Flowchart

```mermaid
flowchart TD
    A[Operation Starts] --> B{Error Occurred?}
    B -->|No| C[Continue Normally]
    B -->|Yes| D{Error Type}
    
    D -->|Ollama Connection| E[Check if Ollama Running]
    E --> F{Running?}
    F -->|No| G[Return: Start Ollama Message]
    F -->|Yes| H[Check Model Available]
    H --> I{Available?}
    I -->|No| J[Return: Pull Model Message]
    I -->|Yes| K[Retry Connection]
    
    D -->|SQL Generation| L[Simplify Prompt]
    L --> M{Attempt < 3?}
    M -->|Yes| N[Retry with Simple Prompt]
    M -->|No| O[Return Generation Error]
    
    D -->|SQL Execution| P[Analyze Error Message]
    P --> Q[Create Error Feedback Prompt]
    Q --> R[Regenerate SQL]
    R --> S{Attempt < 2?}
    S -->|Yes| T[Execute New SQL]
    S -->|No| U[Return Execution Error]
    
    D -->|Visualization| V[Try Fallback Chart]
    V --> W{Fallback Works?}
    W -->|Yes| X[Return Simple Chart]
    W -->|No| Y[Return No Visualization]
    
    D -->|Parsing| AA[Use Raw Response]
    AA --> AB[Log Warning]
    AB --> AC[Continue with Fallback Data]
```

---

## 3. Error Scenarios & Handling

### 3.1 Common Error Scenarios

| Scenario | Error Message | Handling | User Impact |
|----------|---------------|----------|-------------|
| Ollama not running | "Cannot connect to Ollama" | Show helpful error | Cannot process questions |
| Model not available | "Model not found" | List available models | Must pull model |
| Vector DB missing | "Vector database not found" | Use basic schema | Reduced accuracy |
| Invalid SQL generated | "SQLite syntax error" | Retry with feedback | Slight delay |
| Query too large | "Too many rows" | Add aggregation | Modified results |
| Visualization fails | "Error creating chart" | Use fallback chart | Simpler visualization |
| Memory exceeded | "Out of memory" | Add LIMIT | Partial results |

### 3.2 Error Recovery Code Patterns

**SQL Execution Error Recovery:**
```python
for attempt in range(2):
    try:
        df = from_sql(final_sql, self.conn)
        break
    except Exception as e:
        if attempt == 1:
            return {"success": False, "error": str(e)}
        # Augment prompt with error and retry
        repair_prompt = self._augment_prompt_with_error(
            context_prompt, final_sql, str(e)
        )
        regenerated_sql = self._generate_sql_with_retry(question, repair_prompt, metadata_str)
        final_sql = self._clean_sql(regenerated_sql)
```

**Visualization Fallback:**
```python
try:
    response = self.llm.invoke(viz_prompt)
    return parser.parse(response.content)
except Exception as e:
    logger.error(f"Error in visualization decision: {e}")
    return self._simple_viz_recommendation(question, df)  # Fallback
```

---

## 4. Data Structures

### 4.1 Core Data Classes

#### IntentAnalysis
```python
class IntentAnalysis(BaseModel):
    intent: str           # "new_query", "re_visualize", etc.
    references_previous: bool  # Uses words like "that", "this"
    referenced_concepts: List[str]  # Concepts from history
    needs_context: bool   # Needs conversation context
    confidence: float     # 0.0 to 1.0
```

#### VisualizationResponse
```python
class VisualizationResponse(BaseModel):
    should_visualize: bool      # Create visualization?
    chart_types: List[str]      # All possible types
    primary_chart: str          # Main recommendation
    x_axis: Optional[str]       # X column
    y_axis: Optional[str]       # Y column
    color_by: Optional[str]     # Grouping column
    title: str                  # Chart title
    visualization_rationale: str  # Why this chart
```

#### Message
```python
@dataclass
class Message:
    role: str                   # "user" or "assistant"
    content: str                # Message text
    timestamp: datetime         # When created
    sql_query: Optional[str]    # SQL if applicable
    dataframe_snapshot: Optional[Dict]  # Data summary
    visualization: Optional[str]  # Chart type
    figure_json: Optional[str]  # Plotly JSON
    metadata: Dict              # Extra info
```

### 4.2 Result Dictionary Structure

**Successful Result:**
```python
{
    "success": True,
    "question": "Show sales by region",
    "sql_query": "SELECT region, SUM(amount) FROM sales GROUP BY region",
    "answer": "The sales data shows North region leads with $1.2M...",
    "data": pd.DataFrame(...),  # or dd.DataFrame
    "visualization": {
        "chart": go.Figure(...),
        "type": "bar",
        "rationale": "Bar chart for categorical comparison"
    },
    "intent": "new_query",
    "reused_data": False,
    "conversation_id": "uuid-string"
}
```

**Failed Result:**
```python
{
    "success": False,
    "error": "Failed to generate SQL query: timeout",
    "question": "Show sales by region",
    "intent": "unknown",
    "reused_data": False
}
```

---

## 5. Timeline & Sequence Diagrams

### 5.1 Complete Request Timeline

```mermaid
gantt
    title Request Processing Timeline
    dateFormat ss
    axisFormat %S

    section User Input
    Type Question          :a1, 00, 2s
    
    section Intent Analysis
    Analyze Intent         :a2, after a1, 0.1s
    
    section Metadata Retrieval
    Check Cache            :a3, after a2, 0.05s
    Generate Embedding     :a4, after a3, 0.5s
    Vector Search          :a5, after a4, 0.2s
    
    section SQL Generation
    Build Prompt           :a6, after a5, 0.1s
    LLM Generate SQL       :a7, after a6, 2s
    Clean SQL              :a8, after a7, 0.1s
    Validate SQL           :a9, after a8, 0.2s
    
    section Execution
    Execute Query          :a10, after a9, 1s
    
    section Response
    Generate Answer        :a11, after a10, 2s
    Check Visualization    :a12, after a10, 1s
    Create Chart           :a13, after a12, 0.5s
    
    section Output
    Update State           :a14, after a13, 0.1s
    Display to User        :a15, after a14, 0.1s
```

### 5.2 Parallel Execution Detail

```mermaid
sequenceDiagram
    participant QA as QueryAgent
    participant TP as ThreadPool
    participant T1 as Thread 1
    participant T2 as Thread 2
    participant LLM as Ollama

    QA->>TP: Submit tasks
    TP->>T1: task_answer()
    TP->>T2: task_viz_check()
    
    par Answer Generation
        T1->>LLM: Generate answer prompt
        LLM-->>T1: Answer text
    and Visualization Check
        T2->>LLM: Visualization prompt
        LLM-->>T2: VizResponse
    end
    
    T1-->>TP: Answer ready
    T2-->>TP: Viz decision ready
    TP-->>QA: [answer, viz_response]
    
    Note over QA: Parallel execution saves ~2s
```

### 5.3 Caching Impact Timeline

```mermaid
gantt
    title Request with Cache Hits
    dateFormat ss
    axisFormat %S

    section First Request (Cold Cache)
    Generate Embedding     :a1, 00, 0.5s
    Vector Search          :a2, after a1, 0.2s
    LLM Generate SQL       :a3, after a2, 2s
    Validate SQL           :a4, after a3, 0.2s
    
    section Second Request (Warm Cache)
    Cache Hit: Embedding   :b1, 03, 0.01s
    Cache Hit: Metadata    :b2, after b1, 0.01s
    LLM Generate SQL       :b3, after b2, 2s
    Cache Hit: Validation  :b4, after b3, 0.01s
    
    section Time Savings
    Note: ~0.9s saved :c1, 05, 0.1s
```

---

## Appendix: Quick Reference Tables

### Supported Chart Types

| Type | Plotly Function | Best For |
|------|-----------------|----------|
| bar | px.bar | Categorical comparisons |
| multiple_bar | px.bar (grouped) | Multi-series comparisons |
| line | px.line | Time series, trends |
| pie | px.pie | Part-to-whole (≤10 slices) |
| scatter | px.scatter | Correlations |
| histogram | px.histogram | Distributions |
| box | px.box | Statistical spreads |

### Intent Keywords

| Intent | Keywords |
|--------|----------|
| re_visualize | show again, visualize, chart, graph, plot, draw |
| transform | calculate, add, filter, sort, group by, order by |
| compare | compare, difference, vs, versus, diff |
| clarify | explain, mean, why, clarify |
| combine | combine, join, merge, union |

### Cache Sizes

| Cache | Max Size | Cleanup Strategy |
|-------|----------|------------------|
| Embedding | Unlimited | LRU on memory pressure |
| Metadata | Unlimited | LRU on memory pressure |
| SQL Validation | 100 entries | Remove oldest 50 when full |
| Row Count | Unlimited | Permanent (key: SQL hash) |

---

*Technical Reference Version: 1.0*
