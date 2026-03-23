# API REFERENCE & DATA STRUCTURES
# Complete Reference for RAG System Components

**Version:** 3.0  
**Last Updated:** January 13, 2026

---

## TABLE OF CONTENTS

1. [Pydantic Models](#1-pydantic-models)
2. [Data Classes](#2-data-classes)
3. [QueryAgentEnhanced API](#3-queryagentenhanced-api)
4. [ConversationState API](#4-conversationstate-api)
5. [DataFrameFactory API](#5-dataframefactory-api)
6. [Gradio Functions API](#6-gradio-functions-api)
7. [Return Value Structures](#7-return-value-structures)
8. [Configuration Constants](#8-configuration-constants)

---

## 1. PYDANTIC MODELS

### VisualizationResponse

```python
class VisualizationResponse(BaseModel):
    """Visualization recommendation model from LLM"""
    
    should_visualize: bool = Field(
        description="Whether to create visualization"
    )
    chart_types: List[str] = Field(
        default_factory=list,
        description="Recommended chart types"
    )
    primary_chart: str = Field(
        description="Primary recommended chart type"
    )
    x_axis: Optional[str] = Field(
        default=None,
        description="Recommended X-axis column"
    )
    y_axis: Optional[str] = Field(
        default=None,
        description="Recommended Y-axis column"
    )
    color_by: Optional[str] = Field(
        default=None,
        description="Column to color/group by"
    )
    title: str = Field(
        default="",
        description="Chart title"
    )
    visualization_rationale: str = Field(
        description="Why this visualization is recommended"
    )
```

**Example Instance:**

```python
viz_response = VisualizationResponse(
    should_visualize=True,
    chart_types=["bar", "pie"],
    primary_chart="bar",
    x_axis="region",
    y_axis="total_sales",
    color_by="product_category",
    title="Sales by Region",
    visualization_rationale="Bar chart best shows categorical comparisons"
)
```

### IntentAnalysis

```python
class IntentAnalysis(BaseModel):
    """Intent analysis model from question classification"""
    
    intent: str = Field(
        description="Detected intent: new_query, re_visualize, transform, combine, compare, clarify"
    )
    references_previous: bool = Field(
        description="Whether question references previous results"
    )
    referenced_concepts: List[str] = Field(
        default_factory=list,
        description="Concepts referenced from history"
    )
    needs_context: bool = Field(
        description="Whether context from history is needed"
    )
    confidence: float = Field(
        description="Confidence score 0-1"
    )
```

**Example Instance:**

```python
intent = IntentAnalysis(
    intent="re_visualize",
    references_previous=True,
    referenced_concepts=["sales", "region"],
    needs_context=True,
    confidence=0.85
)
```

---

## 2. DATA CLASSES

### Message

```python
@dataclass
class Message:
    """Represents a single message in the conversation"""
    
    role: str
    """Either "user" or "assistant" """
    
    content: str
    """The message text content"""
    
    timestamp: datetime = field(default_factory=datetime.now)
    """When the message was created"""
    
    sql_query: Optional[str] = None
    """SQL query if this is a query response"""
    
    dataframe_snapshot: Optional[Dict] = None
    """DataFrame metadata (not full data):
    {
        "columns": List[str],
        "row_count": int,
        "sample": Dict[str, List]  # First 3-5 rows as dict
    }
    """
    
    visualization: Optional[str] = None
    """Chart type if visualization was created: "bar", "line", "pie", etc."""
    
    figure_json: Optional[str] = None
    """Plotly figure serialized as JSON string for restoration"""
    
    metadata: Dict = field(default_factory=dict)
    """Additional metadata:
    {
        "intent": str,
        "success": bool,
        "error": Optional[str]
    }
    """
```

**Creation Examples:**

```python
# User message
user_msg = Message(
    role="user",
    content="Show me sales by region",
    metadata={"intent": "new_query"}
)

# Assistant message with full data
assistant_msg = Message(
    role="assistant",
    content="Here are the sales by region...",
    sql_query="SELECT region, SUM(sales) FROM orders GROUP BY region",
    dataframe_snapshot={
        "columns": ["region", "total_sales"],
        "row_count": 5,
        "sample": {
            "region": ["North", "South", "East"],
            "total_sales": [10000, 8500, 7200]
        }
    },
    visualization="bar",
    figure_json='{"data":[...],"layout":{...}}',
    metadata={"intent": "new_query", "success": True}
)
```

### DataContext

```python
@dataclass
class DataContext:
    """Represents a dataset context in the conversation"""
    
    query: str
    """The SQL query that was executed"""
    
    columns: List[str]
    """Column names in the result"""
    
    row_count: int
    """Number of rows returned"""
    
    sample_data: Dict
    """Sample data as dictionary (first 5 rows)"""
    
    timestamp: datetime = field(default_factory=datetime.now)
    """When this context was created"""
```

**Creation Example:**

```python
context = DataContext(
    query="SELECT product, SUM(sales) FROM orders GROUP BY product",
    columns=["product", "total_sales"],
    row_count=25,
    sample_data={
        "product": ["Widget A", "Widget B", "Widget C", "Widget D", "Widget E"],
        "total_sales": [15000, 12000, 9500, 8200, 7800]
    }
)
```

### VisualizationRecord

```python
@dataclass
class VisualizationRecord:
    """Records a visualization created during conversation"""
    
    question: str
    """The user's question that triggered the visualization"""
    
    chart_type: str
    """Type of chart created: "bar", "line", "pie", etc."""
    
    data_summary: str
    """Summary of data used: "25 rows" """
    
    timestamp: datetime = field(default_factory=datetime.now)
    """When the visualization was created"""
```

---

## 3. QUERYAGENTENHANCED API

### Constructor

```python
def __init__(
    self,
    source_db_path: str,
    vector_db_path: str = "./chroma_db_768dim",
    llm_model: str = "qwen2.5:7b",
    conversation_state: Optional[ConversationState] = None,
    max_context_messages: int = 10,
    max_data_contexts: int = 20,
    temperature: float = 0.0,
    ollama_base_url: str = "http://localhost:11434",
    embedding_model: str = "nomic-embed-text"
) -> None
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `source_db_path` | `str` | *required* | Path to SQLite database file |
| `vector_db_path` | `str` | `"./chroma_db_768dim"` | Path to ChromaDB directory |
| `llm_model` | `str` | `"qwen2.5:7b"` | Ollama model name |
| `conversation_state` | `Optional[ConversationState]` | `None` | Existing state to use |
| `max_context_messages` | `int` | `10` | Messages in context window |
| `max_data_contexts` | `int` | `20` | Max data snapshots to keep |
| `temperature` | `float` | `0.0` | LLM temperature (0=deterministic) |
| `ollama_base_url` | `str` | `"http://localhost:11434"` | Ollama API URL |
| `embedding_model` | `str` | `"nomic-embed-text"` | Embedding model name |

### Primary Methods

#### answer_question_with_context

```python
def answer_question_with_context(
    self,
    question: str,
    reuse_data: bool = False
) -> Dict[str, Any]
```

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `question` | `str` | *required* | User's natural language question |
| `reuse_data` | `bool` | `False` | Prefer reusing previous DataFrame |

**Returns:** `Dict[str, Any]`

```python
{
    "success": bool,              # Whether operation succeeded
    "question": str,              # Original question
    "sql_query": Optional[str],   # Generated SQL (None for transforms)
    "answer": str,                # Natural language answer
    "data": UnifiedDataFrame,     # Result data (Pandas or Dask)
    "visualization": Optional[{   # Visualization info
        "chart": go.Figure,       # Plotly figure object
        "type": str,              # Chart type
        "rationale": str          # Why this chart
    }],
    "intent": str,                # Detected intent
    "reused_data": bool,          # Whether data was reused
    "conversation_id": str        # Conversation UUID
}
```

**Error Response:**

```python
{
    "success": False,
    "error": str,                 # Error message
    "intent": "unknown",
    "reused_data": False
}
```

#### test_ollama_connection

```python
def test_ollama_connection(self) -> bool
```

Tests if Ollama is running and accessible. Result is cached after first successful check.

**Returns:** `bool` - `True` if Ollama is accessible

#### search_tables

```python
def search_tables(self, query: str, n_results: int = 5) -> Dict
```

Semantic search for tables in vector database.

**Parameters:**

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `query` | `str` | *required* | Search query |
| `n_results` | `int` | `5` | Max results to return |

**Returns:** `Dict` - ChromaDB query results

#### search_columns

```python
def search_columns(self, query: str, n_results: int = 10) -> Dict
```

Semantic search for columns in vector database.

#### get_summary

```python
def get_summary(self) -> Dict
```

Get database and metadata summary.

**Returns:**

```python
{
    "tables": int,                # Number of tables
    "conversation": Dict,         # Conversation summary
    "table_details": [
        {
            "table_name": str,
            "description": str,
            "category": str,
            "rows": int,
            "columns": int
        }
    ]
}
```

#### get_conversation_summary

```python
def get_conversation_summary(self) -> Dict[str, Any]
```

**Returns:**

```python
{
    "conversation_id": str,
    "message_count": int,
    "data_contexts": int,
    "visualizations": int,
    "latest_context": Optional[Dict]
}
```

#### export_conversation

```python
def export_conversation(self) -> Dict[str, Any]
```

Export conversation state to JSON-serializable dict.

#### close

```python
def close(self) -> None
```

Close database connection and cleanup resources (including ThreadPoolExecutor).

### Internal Methods Reference

| Method | Purpose | Returns |
|--------|---------|---------|
| `_analyze_question_intent(question)` | Classify question intent | `IntentAnalysis` |
| `_build_context_prompt(question, intent)` | Build context-aware prompt | `str` |
| `_check_previous_reference(question)` | Check for data references | `Tuple[bool, Optional[DataFrame]]` |
| `_process_new_query(question, intent)` | Handle new SQL queries | `Dict[str, Any]` |
| `_generate_sql_with_retry(...)` | SQL generation with retry | `str` |
| `_clean_sql(query)` | Advanced SQL sanitization | `str` |
| `_validate_and_fix_tables(sql)` | Fix invalid references | `str` |
| `_add_safety_limits(sql, question)` | Add LIMIT clauses | `str` |
| `_validate_result_size(sql)` | Check result size | `Dict[str, Any]` |
| `_generate_answer(question, df, sql)` | Generate NL answer | `str` |
| `_should_visualize(question, df)` | Determine visualization | `VisualizationResponse` |
| `_create_visualization(df, viz_response)` | Create Plotly chart | `Optional[go.Figure]` |
| `_handle_revisualization(question, df)` | Re-visualize data | `Dict[str, Any]` |
| `_handle_transformation(question, df)` | Transform data | `Dict[str, Any]` |
| `_process_with_existing_data(question, df)` | Process with existing | `Dict[str, Any]` |
| `_update_conversation_state(...)` | Update state | `None` |
| `_retrieve_metadata(question, top_k)` | Get vector metadata | `str` |
| `_get_cached_embedding(text)` | Cached embedding | `List[float]` |
| `_get_table_schema()` | Get SQLite schema | `Dict[str, List[Dict]]` |

---

## 4. CONVERSATIONSTATE API

### Constructor

```python
def __init__(self, conversation_id: Optional[str] = None) -> None
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `conversation_id` | `Optional[str]` | `None` | Existing ID or auto-generate UUID |

### Instance Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `conversation_id` | `str` | Unique conversation identifier |
| `messages` | `List[Message]` | All messages in conversation |
| `data_contexts` | `List[DataContext]` | Data snapshots (max 10) |
| `visualizations` | `List[VisualizationRecord]` | Visualization records |
| `start_time` | `datetime` | When conversation started |

### Methods

#### add_message

```python
def add_message(self, message: Message) -> None
```

Add a message to conversation history.

#### add_data_context

```python
def add_data_context(self, context: DataContext) -> None
```

Add a data context. Automatically limits to last 10 contexts.

#### add_visualization

```python
def add_visualization(self, viz: VisualizationRecord) -> None
```

Add a visualization record.

#### get_recent_messages

```python
def get_recent_messages(self, n: int = 5) -> List[Message]
```

Get last N messages from history.

#### get_latest_dataframe

```python
def get_latest_dataframe(self) -> Optional[pd.DataFrame]
```

Try to reconstruct latest DataFrame from context. Currently returns `None` as only metadata is stored.

#### clear_old_contexts

```python
def clear_old_contexts(self, max_keep: int = 3) -> None
```

Clear old data contexts to save memory.

#### export_conversation

```python
def export_conversation(self) -> Dict
```

Export conversation state to JSON-serializable dictionary.

**Returns:**

```python
{
    "conversation_id": str,
    "start_time": str,           # ISO format
    "message_count": int,
    "messages": [
        {
            "role": str,
            "content": str,
            "timestamp": str,     # ISO format
            "sql_query": Optional[str],
            "has_dataframe": bool,
            "visualization": Optional[str],
            "figure_json": Optional[str],
            "metadata": Dict
        }
    ],
    "data_contexts": [
        {
            "query": str,
            "columns": List[str],
            "row_count": int,
            "timestamp": str
        }
    ],
    "visualizations": [
        {
            "question": str,
            "chart_type": str,
            "data_summary": str,
            "timestamp": str
        }
    ]
}
```

#### import_conversation

```python
def import_conversation(self, data: Dict) -> None
```

Import conversation state from dictionary.

---

## 5. DATAFRAMEFACTORY API

### Type Alias

```python
UnifiedDataFrame = Union[pd.DataFrame, dd.DataFrame]
```

### Class Constants

| Constant | Type | Value | Description |
|----------|------|-------|-------------|
| `SMALL_DATA_THRESHOLD` | `int` | `100_000` | Rows below this use Pandas |
| `MEDIUM_DATA_THRESHOLD` | `int` | `10_000_000` | Rows above this use more Dask partitions |
| `DASK_PARTITIONS` | `int` | `8` | Default Dask partitions |
| `ENABLE_DASK` | `bool` | `True` | Global Dask enable flag |

### Static Methods

#### estimate_row_count

```python
@staticmethod
def estimate_row_count(sql: str, conn: sqlite3.Connection) -> int
```

Fast row count estimation using multiple strategies.

**Strategies (in order):**
1. LIMIT clause detection
2. GROUP BY heuristic (~500)
3. sqlite_stat1 statistics
4. Fast COUNT on simple queries
5. Subquery COUNT fallback

#### from_sql

```python
@classmethod
def from_sql(
    cls,
    sql: str,
    conn: sqlite3.Connection,
    force_pandas: bool = False,
    force_dask: bool = False,
    params: tuple = None
) -> UnifiedDataFrame
```

Load data with automatic backend selection.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `sql` | `str` | *required* | SQL query |
| `conn` | `sqlite3.Connection` | *required* | Database connection |
| `force_pandas` | `bool` | `False` | Force Pandas backend |
| `force_dask` | `bool` | `False` | Force Dask backend |
| `params` | `tuple` | `None` | Query parameters |

#### to_pandas

```python
@staticmethod
def to_pandas(df: UnifiedDataFrame) -> pd.DataFrame
```

Convert any DataFrame type to Pandas.

#### is_dask

```python
@staticmethod
def is_dask(df: UnifiedDataFrame) -> bool
```

Check if DataFrame is Dask type.

#### is_pandas

```python
@staticmethod
def is_pandas(df: UnifiedDataFrame) -> bool
```

Check if DataFrame is Pandas type.

#### get_length

```python
@staticmethod
def get_length(df: UnifiedDataFrame) -> int
```

Get row count (triggers Dask computation).

#### get_columns

```python
@staticmethod
def get_columns(df: UnifiedDataFrame) -> List[str]
```

Get column names.

#### head

```python
@staticmethod
def head(df: UnifiedDataFrame, n: int = 5) -> pd.DataFrame
```

Get first N rows as Pandas DataFrame.

#### copy

```python
@staticmethod
def copy(df: UnifiedDataFrame) -> UnifiedDataFrame
```

Create copy (Dask returns same reference as immutable).

#### empty_check

```python
@staticmethod
def empty_check(df: UnifiedDataFrame) -> bool
```

Check if DataFrame is empty.

#### get_dtypes

```python
@staticmethod
def get_dtypes(df: UnifiedDataFrame) -> pd.Series
```

Get data types of all columns.

#### select_dtypes

```python
@staticmethod
def select_dtypes(
    df: UnifiedDataFrame,
    include: List[str] = None,
    exclude: List[str] = None
) -> UnifiedDataFrame
```

Select columns by data type.

### Module Functions

```python
# Convenience wrappers
from_sql(sql, conn, **kwargs) -> UnifiedDataFrame
to_pandas(df) -> pd.DataFrame
ensure_pandas(df, max_rows=None) -> pd.DataFrame
get_backend_name(df) -> str  # "Pandas" or "Dask"
get_info(df) -> dict
```

#### ensure_pandas

```python
def ensure_pandas(
    df: UnifiedDataFrame,
    max_rows: Optional[int] = None
) -> pd.DataFrame
```

Ensure Pandas DataFrame output, optionally limiting rows.

**Key function for visualization and display operations.**

#### get_info

```python
def get_info(df: UnifiedDataFrame) -> dict
```

**Returns:**

```python
{
    "backend": str,           # "Pandas" or "Dask"
    "rows": int,
    "columns": List[str],
    "column_count": int,
    "is_dask": bool,
    "dtypes": Dict[str, str]
}
```

---

## 6. GRADIO FUNCTIONS API

### Helper Functions

#### ensure_conversations_dir

```python
def ensure_conversations_dir() -> None
```

Create conversations directory if it doesn't exist.

#### get_conversation_list

```python
def get_conversation_list() -> List[Tuple[str, str]]
```

Get list of saved conversations for sidebar.

**Returns:** List of `(label, filename)` tuples, sorted by modification time (newest first).

#### save_current_conversation

```python
def save_current_conversation() -> None
```

Save current conversation state to disk.

### Event Handlers

#### initialize_agent

```python
def initialize_agent(
    db_path: str,
    vector_db: str,
    model: str
) -> Tuple[str, gr.update]
```

Initialize the QueryAgent and load history list.

**Returns:** `(status_message, history_list_update)`

#### process_question

```python
def process_question(
    question: str,
    history: List
) -> Tuple[List, gr.update]
```

Process a new question, update history, and save.

**Returns:** `(updated_history, history_list_update)`

#### load_conversation

```python
def load_conversation(filename: str) -> Tuple[List, str]
```

Load a conversation and reconstruct history with images.

**Returns:** `(chat_history, status_message)`

#### start_new_chat

```python
def start_new_chat() -> Tuple[List, str]
```

Reset state for new chat.

**Returns:** `(empty_history, status_message)`

#### delete_conversation

```python
def delete_conversation() -> Tuple[List, gr.update, str]
```

Delete the current conversation.

**Returns:** `(empty_history, history_list_update, status_message)`

---

## 7. RETURN VALUE STRUCTURES

### Successful Query Response

```python
{
    "success": True,
    "question": "Show me total sales by region",
    "sql_query": "SELECT region, SUM(sales) AS total_sales FROM orders GROUP BY region ORDER BY total_sales DESC",
    "answer": "The sales by region show that...",
    "data": pd.DataFrame,  # or dd.DataFrame
    "visualization": {
        "chart": plotly.graph_objects.Figure,
        "type": "bar",
        "rationale": "Bar chart best shows categorical comparisons"
    },
    "intent": "new_query",
    "reused_data": False,
    "conversation_id": "abc123-def456-..."
}
```

### Failed Query Response

```python
{
    "success": False,
    "error": "Failed to generate SQL query: Connection refused",
    "question": "Show me sales",
    "sql_query": None,  # or last attempted SQL
    "intent": "unknown",
    "reused_data": False
}
```

### Visualization Response

```python
{
    "chart": go.Figure(...),
    "type": "bar",
    "rationale": "Bar chart shows categorical comparisons effectively"
}
```

### Data Context Export

```python
{
    "query": "SELECT region, SUM(sales) FROM orders GROUP BY region",
    "columns": ["region", "total_sales"],
    "row_count": 5,
    "timestamp": "2026-01-13T10:30:05"
}
```

### Full Conversation Export

```python
{
    "conversation_id": "abc123-def456-ghi789",
    "start_time": "2026-01-13T10:00:00",
    "message_count": 10,
    "messages": [...],
    "data_contexts": [...],
    "visualizations": [...]
}
```

---

## 8. CONFIGURATION CONSTANTS

### QueryAgentEnhanced

```python
# Default model settings
LLM_MODEL = "qwen2.5:7b"
EMBEDDING_MODEL = "nomic-embed-text"
TEMPERATURE = 0.0

# Context limits
MAX_CONTEXT_MESSAGES = 10
MAX_DATA_CONTEXTS = 20

# Retry limits
SQL_GENERATION_RETRIES = 3
SQL_EXECUTION_RETRIES = 2

# Safety limits
MAX_DASHBOARD_ROWS = 100_000
VIZ_QUERY_LIMIT = 10_000
RAW_DATA_LIMIT = 1_000
```

### DataFrameFactory

```python
# Size thresholds
SMALL_DATA_THRESHOLD = 100_000      # < 100K -> Pandas
MEDIUM_DATA_THRESHOLD = 10_000_000  # 100K-10M -> Dask optimized

# Dask configuration
DASK_PARTITIONS = 8
ROWS_PER_PARTITION = 100_000

# Feature flags
ENABLE_DASK = True
```

### Gradio UI

```python
# Server settings
SERVER_NAME = "0.0.0.0"
SERVER_PORT = 6969

# Default paths
DEFAULT_DB = "analysis.db"
DEFAULT_VECTOR_DB = "./chroma_db_768dim"
CONVERSATIONS_DIR = "conversations"

# UI settings
CHATBOT_HEIGHT = 750
```

### ChromaDB

```python
# Collection names
TABLE_COLLECTION = "table_metadata"
COLUMN_COLLECTION = "column_metadata"

# Embedding dimension
EMBEDDING_DIM = 768

# Settings
ANONYMIZED_TELEMETRY = False
```

---

## ENUMS

### QuestionIntent

```python
class QuestionIntent(str, Enum):
    NEW_QUERY = "new_query"
    RE_VISUALIZE = "re_visualize"
    TRANSFORM = "transform"
    COMBINE = "combine"
    COMPARE = "compare"
    CLARIFY = "clarify"
```

---

**Document Version:** 3.0  
**Generated:** January 13, 2026
