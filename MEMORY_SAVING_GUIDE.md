# Memory Saving & Conversation Persistence Guide

## Table of Contents

1. [Overview](#1-overview)
2. [Memory Architecture](#2-memory-architecture)
3. [Data Structures](#3-data-structures)
4. [In-Memory State Management](#4-in-memory-state-management)
5. [Disk Persistence](#5-disk-persistence)
6. [Memory Optimization](#6-memory-optimization)
7. [Complete Flow Diagrams](#7-complete-flow-diagrams)
8. [JSON File Format](#8-json-file-format)
9. [Function Reference](#9-function-reference)
10. [Developer Guide](#10-developer-guide)

---

## 1. Overview

### What is Memory Saving?

The Chat-with-DB system implements a **dual-layer memory system** that:

1. **In-Memory State**: Maintains conversation context during active sessions
2. **Disk Persistence**: Saves conversations to JSON files for long-term storage

This enables:
- Multi-turn conversations with context awareness
- Session restoration after browser refresh
- Conversation history browsing and management
- Data context reuse across questions

### Key Components

```mermaid
flowchart TB
    subgraph "UI Layer (Gradio)"
        UI[User Interface]
        CB[Chatbot Component]
        SB[Sidebar History]
    end

    subgraph "Application Logic"
        QA[QueryAgent]
        IA[Intent Analysis]
        DE[Data Execution]
    end
    
    subgraph "In-Memory State Layer (RAM)"
        CS[ConversationState Class]
        
        subgraph "Active Session Data"
            MSG[Messages List]
            DC[Data Context (Last 10)]
            VIZ[Visualization Records]
            META[Session Metadata]
        end
    end
    
    subgraph "Persistence Layer (Disk)"
        JSON[JSON Files]
        DIR[conversations/ directory]
        SER[Serialization Logic]
    end
    
    %% Flows
    UI -->|Input| QA
    QA -->|Process| IA
    IA -->|Execute| DE
    DE -->|Result| CS
    
    CS -->|Update| MSG
    CS -->|Update| DC
    CS -->|Update| VIZ
    
    CS -->|Trigger Save| SER
    SER -->|Export Dict| JSON
    JSON -->|Write| DIR
    
    DIR -.->|Load List| SB
    SB -.->|Select ID| JSON
    JSON -.->|Import Dict| CS
    CS -.->|Render History| CB
```

---

## 2. Memory Architecture

### 2.1 Two-Tier Memory System

```mermaid
flowchart LR
    subgraph "Tier 1: Runtime Memory"
        A[Python Objects]
        B[ConversationState instance]
        C[Message objects]
        D[DataFrame snapshots]
        E[Plotly figures]
    end
    
    subgraph "Tier 2: Persistent Storage"
        F[JSON Files]
        G[conversations/uuid.json]
        H[Serialized data]
    end
    
    A --> B
    B --> C
    B --> D
    B --> E
    
    B -->|export_conversation| F
    F --> G
    G --> H
    
    H -->|import_conversation| B
```











#####################################################################################################
### 2.2 Memory Scope

| Memory Type | Scope | Lifetime | Storage |
|-------------|-------|----------|---------|
| Messages    | Session | Until browser close | RAM → JSON |
| Data Contexts | Session | Last 10 queries | RAM → JSON |
| Visualizations | Session | All in session | RAM → JSON |
| DataFrame Snapshots | Per-message | With message | RAM (metadata only) |
| Plotly Figures | Per-message | With message | RAM → JSON |

######################################################################################################













### 2.3 File Locations

```
Chat-with-DB/
├── conversations/                    # Persistence directory
│   ├── 053dae09-377c-4c10-b05f-eb6328a3c060.json
│   ├── 10eb1515-4763-4055-8205-aa3f50be8066.json
│   └── ... (more conversation files)
└── app_gradio_enhanced.py           # Handles save/load
```

---



























## 3. Data Structures

### 3.1 Message Class

Represents a single message in the conversation.

```python
@dataclass
class Message:
    """Represents a single message in the conversation"""
    
    role: str                              # "user" or "assistant"
    content: str                           # Message text
    timestamp: datetime                    # When message was created
    sql_query: Optional[str]               # SQL if applicable
    dataframe_snapshot: Optional[Dict]     # DataFrame metadata
    visualization: Optional[str]           # Chart type name
    figure_json: Optional[str]             # Plotly figure as JSON string
    metadata: Dict                         # Additional info (intent, success)
```

#### Message Fields Explained

| Field | Type | Purpose | Saved to JSON? |
|-------|------|---------|----------------|
| `role` | str | Identifies speaker | ✅ Yes |
| `content` | str | Answer or question text | ✅ Yes |
| `timestamp` | datetime | When created | ✅ Yes (ISO format) |
| `sql_query` | str | Generated SQL | ✅ Yes |
| `dataframe_snapshot` | Dict | Sample data + metadata | ⚠️ Partial |
| `visualization` | str | Chart type | ✅ Yes |
| `figure_json` | str | Full Plotly figure | ✅ Yes |
| `metadata` | Dict | Intent, success flag | ✅ Yes |
















### 3.2 DataContext Class

Represents a dataset result from a query.

```python
@dataclass
class DataContext:
    """Represents a dataset context in the conversation"""
    
    query: str                    # SQL query that produced this data
    columns: List[str]            # Column names
    row_count: int                # Total rows
    sample_data: Dict             # First 5 rows as dict
    timestamp: datetime           # When created
```

#### DataContext Purpose

```mermaid
flowchart TD
    A[User asks new question] --> B{References previous data?}
    B -->|Yes| C[Look up DataContext]
    C --> D[Retrieve columns, row_count]
    D --> E[Use in context prompt]
    B -->|No| F[Fresh query]
```












### 3.3 VisualizationRecord Class

Records visualization history.

```python
@dataclass
class VisualizationRecord:
    """Records a visualization created during conversation"""
    
    question: str           # Original question
    chart_type: str         # Type of chart (bar, line, pie, etc.)
    data_summary: str       # Description of data (e.g., "1234 rows")
    timestamp: datetime     # When created
```

### 3.4 ConversationState Class

The master container managing all conversation data.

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

#### ConversationState Structure

```mermaid
classDiagram
    class ConversationState {
        +str conversation_id
        +List~Message~ messages
        +List~DataContext~ data_contexts
        +List~VisualizationRecord~ visualizations
        +datetime start_time
        +add_message(msg)
        +add_data_context(ctx)
        +add_visualization(viz)
        +get_recent_messages(n)
        +export_conversation()
        +import_conversation(data)
    }
    
    class Message {
        +str role
        +str content
        +datetime timestamp
        +str sql_query
        +Dict dataframe_snapshot
        +str visualization
        +str figure_json
        +Dict metadata
    }
    
    class DataContext {
        +str query
        +List~str~ columns
        +int row_count
        +Dict sample_data
        +datetime timestamp
    }
    
    class VisualizationRecord {
        +str question
        +str chart_type
        +str data_summary
        +datetime timestamp
    }
    
    ConversationState "1" --> "*" Message
    ConversationState "1" --> "*" DataContext
    ConversationState "1" --> "*" VisualizationRecord
```

















---

## 4. In-Memory State Management

### 4.1 State Update Flow

When a user asks a question, the system updates state in this sequence:

```mermaid
sequenceDiagram
    participant U as User
    participant QA as QueryAgent
    participant CS as ConversationState
    participant MSG as Messages[]
    participant DC as DataContexts[]
    participant VIZ as Visualizations[]
    
    U->>QA: ask question
    QA->>QA: process question
    QA->>QA: generate answer
    
    Note over QA,CS: _update_conversation_state()
    
    QA->>CS: Create user Message
    CS->>MSG: append(user_message)
    
    QA->>CS: Create assistant Message
    Note right of CS: Include: answer, SQL, <br/>df_snapshot, figure_json
    CS->>MSG: append(assistant_message)
    
    alt Has new data
        QA->>CS: Create DataContext
        CS->>DC: append(data_context)
        DC->>DC: Trim to last 10
    end
    
    alt Has visualization
        QA->>CS: Create VisualizationRecord
        CS->>VIZ: append(viz_record)
    end
    
    QA-->>U: return result
```

### 4.2 The `_update_conversation_state` Method

This is the core method that saves state after each interaction:

```python
def _update_conversation_state(
    self,
    question: str,
    result: Dict[str, Any],
    intent: IntentAnalysis
):
    """Update conversation state with new interaction"""
    
    # 1. Add user message
    self.conversation_state.add_message(Message(
        role="user",
        content=question,
        metadata={"intent": intent.intent}
    ))
    
    # 2. Create DataFrame snapshot (metadata only, not full data)
    df_snapshot = None
    if result.get("data") is not None:
        df = result["data"]
        df_snapshot = {
            "columns": list(df.columns),      # Column names
            "row_count": len(df),             # Total rows
            "sample": df.head(3).to_dict()    # First 3 rows only
        }
    
    # 3. Serialize visualization to JSON
    viz_info = None
    figure_json = None
    if result.get("visualization"):
        viz_info = result["visualization"].get("type")
        if result["visualization"].get("chart"):
            figure_json = result["visualization"]["chart"].to_json()
    
    # 4. Add assistant message with all data
    self.conversation_state.add_message(Message(
        role="assistant",
        content=result.get("answer", ""),
        sql_query=result.get("sql_query"),
        dataframe_snapshot=df_snapshot,
        visualization=viz_info,
        figure_json=figure_json,
        metadata={
            "intent": intent.intent,
            "success": result.get("success", False)
        }
    ))
    
    # 5. Add data context for future reference
    if result.get("data") is not None and result.get("sql_query"):
        self.conversation_state.add_data_context(DataContext(
            query=result["sql_query"],
            columns=list(result["data"].columns),
            row_count=len(result["data"]),
            sample_data=result["data"].head(5).to_dict()
        ))
    
    # 6. Add visualization record
    if result.get("visualization"):
        self.conversation_state.add_visualization(VisualizationRecord(
            question=question,
            chart_type=result["visualization"]["type"],
            data_summary=f"{len(result['data'])} rows"
        ))
```

















### 4.3 Memory-Efficient DataFrame Storage

The system does NOT store full DataFrames in memory. Instead, it stores:

```mermaid
flowchart TD
    subgraph "Full DataFrame (NOT stored)"
        A[10,000 rows × 20 columns]
        B[200,000 cells of data]
    end
    
    subgraph "What's Actually Stored"
        C[Column names list]
        D[Row count integer]
        E[First 3-5 rows only]
    end
    
    A -.->|"Reduced to"| C
    A -.->|"Reduced to"| D
    A -.->|"Sampled"| E
    
    style A fill:#ffcccc
    style B fill:#ffcccc
    style C fill:#ccffcc
    style D fill:#ccffcc
    style E fill:#ccffcc
```

#### DataFrame Snapshot Structure

```python
df_snapshot = {
    "columns": ["id", "name", "sales", "region", "date"],
    "row_count": 10000,
    "sample": {
        "id": {0: 1, 1: 2, 2: 3},
        "name": {0: "Product A", 1: "Product B", 2: "Product C"},
        "sales": {0: 1500, 1: 2300, 2: 1800},
        "region": {0: "North", 1: "South", 2: "East"},
        "date": {0: "2024-01-01", 1: "2024-01-02", 2: "2024-01-03"}
    }
}
```






















---

## 5. Disk Persistence

### 5.1 Save Flow

```mermaid
flowchart TD
    subgraph "Interaction Trigger"
        A[User Input] -->|Process| B[QueryAgent]
        B -->|Result| C[Update State]
    end

    subgraph "Data Preparation (In-Memory)"
        C --> D{Message Construction}
        D -->|Text| E[Content & Role]
        D -->|Data| F[DataFrame Snapshot]
        D -->|Visuals| G[Plotly Figure -> JSON String]
        
        E & F & G --> H[Append to ConversationState]
    end

    subgraph "Serialization Process"
        H --> I[save_current_conversation()]
        I --> J[export_conversation()]
        
        J --> K[Structure Dictionary]
        K -->|Convert Dates| L[ISO Format Strings]
        K -->|Convert Objects| M[Dict Representations]
        K -->|Filter Data| N[Exclude Full DataFrames]
    end

    subgraph "Disk Write"
        L & M & N --> O[Final JSON Dict]
        O --> P[Generate UUID Filename]
        P --> Q[Write to conversations/*.json]
        Q --> R[Update Sidebar UI]
    end
```

### 5.2 Save Function

```python
def save_current_conversation():
    """
    Save current conversation state to disk.
    Called after every user interaction.
    """
    if conversation_state and conversation_state.messages:
        # Ensure directory exists
        ensure_conversations_dir()
        
        # Export to dict
        data = conversation_state.export_conversation()
        
        # Generate filename from UUID
        filename = f"{conversation_state.conversation_id}.json"
        
        # Write JSON
        with open(os.path.join(CONVERSATIONS_DIR, filename), 'w') as f:
            json.dump(data, f, indent=2)
```

### 5.3 Load Flow

```mermaid
flowchart TD
    A[User clicks conversation in sidebar] --> B[load_conversation called]
    B --> C[Read JSON file]
    C --> D[Create new ConversationState]
    D --> E[import_conversation]
    E --> F[Parse messages]
    F --> G[Parse data_contexts]
    G --> H[Parse visualizations]
    H --> I[Reconstruct chat history]
    I --> J{Has figure_json?}
    J -->|Yes| K[Recreate Plotly figure]
    J -->|No| L[Text only]
    K --> M[Display in UI]
    L --> M
```

### 5.4 Load Function

```python
def load_conversation(filename: str) -> Tuple[List, str]:
    """
    Load a conversation and reconstruct history with images.
    """
    global conversation_state, agent
    
    filepath = os.path.join(CONVERSATIONS_DIR, filename)
    
    with open(filepath, 'r') as f:
        data = json.load(f)
    
    # Create fresh state
    conversation_state = ConversationState()
    conversation_state.import_conversation(data)
    
    # Update agent's state reference
    if agent:
        agent.conversation_state = conversation_state
    
    # Reconstruct history for UI
    history = []
    pending_user = None
    
    for msg in conversation_state.messages:
        if msg.role == "user":
            pending_user = msg.content
        elif msg.role == "assistant":
            # Build content
            content = msg.content
            if msg.sql_query:
                content += f"\n\n**Generated SQL:**\n```sql\n{msg.sql_query}\n```"
            
            # Pair with user message
            history.append((pending_user, content))
            pending_user = None
            
            # Recreate chart
            if msg.figure_json:
                fig = go.Figure(json.loads(msg.figure_json))
                history.append((None, gr.Plot(value=fig)))
            
            # Recreate data table
            if msg.dataframe_snapshot and msg.dataframe_snapshot.get('sample'):
                df = pd.DataFrame.from_dict(msg.dataframe_snapshot['sample'])
                history.append((None, df.to_html()))
    
    return history, f"Loaded: {filename}"
```

### 5.5 Export Method

```python
def export_conversation(self) -> Dict:
    """Export conversation state to dict for persistence"""
    return {
        "conversation_id": self.conversation_id,
        "start_time": self.start_time.isoformat(),
        "message_count": len(self.messages),
        
        "messages": [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat(),
                "sql_query": msg.sql_query,
                "has_dataframe": msg.dataframe_snapshot is not None,
                "visualization": msg.visualization,
                "figure_json": msg.figure_json,
                "metadata": msg.metadata
            }
            for msg in self.messages
        ],
        
        "data_contexts": [
            {
                "query": ctx.query,
                "columns": ctx.columns,
                "row_count": ctx.row_count,
                "timestamp": ctx.timestamp.isoformat()
            }
            for ctx in self.data_contexts
        ],
        
        "visualizations": [
            {
                "question": viz.question,
                "chart_type": viz.chart_type,
                "data_summary": viz.data_summary,
                "timestamp": viz.timestamp.isoformat()
            }
            for viz in self.visualizations
        ]
    }
```

### 5.6 Import Method

```python
def import_conversation(self, data: Dict):
    """Import conversation state from dict"""
    
    self.conversation_id = data.get("conversation_id", str(uuid.uuid4()))
    self.start_time = parse_datetime(data.get("start_time"))
    
    # Import messages
    self.messages = [
        Message(
            role=msg["role"],
            content=msg["content"],
            timestamp=parse_datetime(msg["timestamp"]),
            sql_query=msg.get("sql_query"),
            dataframe_snapshot=None,  # Cannot restore full DataFrame
            visualization=msg.get("visualization"),
            figure_json=msg.get("figure_json"),
            metadata=msg.get("metadata", {})
        )
        for msg in data.get("messages", [])
    ]
    
    # Import data contexts
    self.data_contexts = [
        DataContext(
            query=ctx["query"],
            columns=ctx["columns"],
            row_count=ctx["row_count"],
            sample_data={},  # Not stored in JSON
            timestamp=parse_datetime(ctx["timestamp"])
        )
        for ctx in data.get("data_contexts", [])
    ]
    
    # Import visualizations
    self.visualizations = [
        VisualizationRecord(
            question=viz["question"],
            chart_type=viz["chart_type"],
            data_summary=viz["data_summary"],
            timestamp=parse_datetime(viz["timestamp"])
        )
        for viz in data.get("visualizations", [])
    ]
```






















---

## 6. Memory Optimization

### 6.1 Data Context Limiting

The system automatically limits data contexts to prevent memory bloat:

```python
def add_data_context(self, context: DataContext):
    """Add a data context (query result) to history"""
    self.data_contexts.append(context)
    
    # Keep only last N contexts to manage memory
    if len(self.data_contexts) > 10:
        self.data_contexts = self.data_contexts[-10:]
```

### 6.2 Memory Limit Visualization

```mermaid
flowchart TD
    A[New DataContext created] --> B[Append to list]
    B --> C{len > 10?}
    C -->|No| D[Keep all]
    C -->|Yes| E[Slice to last 10]
    E --> F[Old contexts garbage collected]
    
    style F fill:#ffcccc
```

### 6.3 What's Stored vs. What's Discarded

| Data Type | Stored in Memory | Saved to JSON | Notes |
|-----------|-----------------|---------------|-------|
| Full DataFrame | ❌ No | ❌ No | Too large |
| DataFrame sample (3 rows) | ✅ Yes | ⚠️ Partial | Only in df_snapshot |
| Column names | ✅ Yes | ✅ Yes | Always preserved |
| Row count | ✅ Yes | ✅ Yes | Always preserved |
| SQL query | ✅ Yes | ✅ Yes | Always preserved |
| Plotly figure | ✅ Yes | ✅ Yes (JSON) | Full chart preserved |
| Answer text | ✅ Yes | ✅ Yes | Always preserved |

### 6.4 Caching Systems

The system also uses in-memory caches for performance (separate from conversation memory):

```python
class QueryAgentEnhanced:
    def __init__(self, ...):
        # Performance caches (not persisted)
        self._metadata_cache = {}       # Vector search results
        self._embedding_cache = {}      # Embedding vectors
        self._sql_validation_cache = {} # Validated SQL queries
```

#### Cache Architecture

```mermaid
flowchart LR
    subgraph "Not Persisted (Session Only)"
        A[_metadata_cache]
        B[_embedding_cache]
        C[_sql_validation_cache]
    end
    
    subgraph "Persisted"
        D[ConversationState]
    end
    
    style A fill:#ffeecc
    style B fill:#ffeecc
    style C fill:#ffeecc
    style D fill:#ccffcc
```

---

## 7. Complete Flow Diagrams

### 7.1 Full Save/Load Lifecycle

```mermaid
flowchart TD
    %% Initialization Phase
    subgraph "Phase 1: Application Start"
        START((Start)) --> INIT[Initialize QueryAgent]
        INIT --> STATE_INIT[Create Empty ConversationState]
        STATE_INIT --> LOAD_LIST[Scan conversations/ folder]
        LOAD_LIST --> SIDEBAR[Populate Sidebar UI]
    end
    
    %% Active usage phase
    subgraph "Phase 2: Conversation Loop (Repeats)"
        USER_IN[User Question] --> PROCESS[process_question()]
        PROCESS --> GEN_SQL{Needs Data?}
        
        GEN_SQL -->|Yes| EXE_SQL[Execute SQL]
        EXE_SQL --> RET_DF[Get DataFrame]
        RET_DF --> SNAP[Create DF Snapshot (3 rows)]
        RET_DF --> VIZ_CHK{Needs Chart?}
        
        VIZ_CHK -->|Yes| CREATE_VIZ[Generate Plotly Fig]
        CREATE_VIZ --> SER_VIZ[Serialize Fig to JSON]
        
        GEN_SQL -->|No| TXT_ANS[Text Answer]
        
        %% State Update
        SNAP & SER_VIZ & TXT_ANS --> UPDATE[_update_conversation_state()]
        
        UPDATE --> ADD_MSG[Add Message Object]
        UPDATE --> ADD_CTX[Add DataContext]
        UPDATE --> TRIM_CTX[Trim Contexts > 10]
        
        %% Auto-Save
        ADD_MSG --> AUTO_SAVE[save_current_conversation()]
        AUTO_SAVE --> EXPORT[export_conversation()]
        EXPORT --> SERIALIZE[Serialize to JSON Struct]
        SERIALIZE --> WRITE_DISK[Write .json File]
        WRITE_DISK --> REFRESH_UI[Update UI History]
    end

    %% Restoration Phase
    subgraph "Phase 3: Session Restoration"
        CLICK[User Clicks History] --> LOAD[load_conversation(id)]
        LOAD --> READ[Read JSON File]
        READ --> IMPORT[import_conversation()]
        
        IMPORT --> PARSE_MSG[Parse Messages]
        IMPORT --> PARSE_CTX[Parse DataContexts]
        
        PARSE_MSG --> RECONSTRUCT[Reconstruct Objects]
        
        RECONSTRUCT --> RENDER_TXT[Render Text]
        RECONSTRUCT --> RENDER_SQL[Format SQL Code]
        
        RECONSTRUCT --> HAS_FIG{Has Figure?}
        HAS_FIG -->|Yes| DESER_PLT[json.loads(figure_json)]
        DESER_PLT --> PLT_OBJ[Create go.Figure]
        PLT_OBJ --> RENDER_PLT[Render Request Plot]
        
        HAS_FIG -->|No| RENDER_DF[Render HTML Table]
        
        RENDER_TXT & RENDER_PLT & RENDER_DF --> DISPLAY[Update Chatbot Component]
    end

    %% Cleanup Phase
    subgraph "Phase 4: Management"
        DEL_BTN[Click Delete] --> DELETE[delete_conversation()]
        DELETE --> RM_FILE[os.remove(.json)]
        RM_FILE --> NEW_STATE[Reset ConversationState]
        NEW_STATE --> CLR_UI[Clear Interface]
    end

    SIDEBAR --> CLICK
    REFRESH_UI -.-> SIDEBAR
    USER_IN --> PROCESS
```

### 7.2 Message Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Created: User asks question
    Created --> InMemory: Add to messages[]
    InMemory --> Serialized: export_conversation()
    Serialized --> OnDisk: json.dump()
    
    OnDisk --> Loaded: json.load()
    Loaded --> Deserialized: import_conversation()
    Deserialized --> InMemory: Messages restored
    InMemory --> Displayed: Render in UI
    
    InMemory --> [*]: Session ends
    OnDisk --> [*]: User deletes
```






















### 7.3 Visualization Persistence Flow

This section details exactly how a rich, interactive Plotly chart is converted into a text string for storage and back again.

#### The Serialization Process (Python Object → JSON String)

When a chart is created, it exists as a `plotly.graph_objects.Figure` object in Python memory. To save it, we must convert it to a portable JSON string.

```mermaid
flowchart TD
    subgraph "1. Creation (In-Memory)"
        DF[Pandas DataFrame] -->|Analysis| LOGIC[Chart Logic]
        LOGIC -->|plotly.express.bar()| PY_FIG[Python Figure Object\n(plotly.graph_objects.Figure)]
        
        style PY_FIG fill:#d4f1f4,stroke:#0077b6
    end
    
    subgraph "2. Serialization (Conversion)"
        PY_FIG -->|Method Call| TO_JSON[fig.to_json()]
        TO_JSON -->|Returns| JSON_STR[JSON String Representation]
        
        note1[The .to_json() method handles\nconverting all numpy arrays\nto standard lists]
        TO_JSON -.- note1
    end
    
    subgraph "3. Storage (Persistence)"
        JSON_STR -->|Assign| MSG_ATTR[Message.figure_json]
        MSG_ATTR -->|export_conversation()| DICT_VAL[Dict Value]
        DICT_VAL -->|json.dump()| DISK[File on Disk (.json)]
    end

    subgraph "4. Deserialization (Restoration)"
        DISK -->|json.load()| LOADED_STR[Loaded String]
        LOADED_STR -->|json.loads()| PY_DICT[Python Dictionary]
        PY_DICT -->|plotly.io.from_json()| NEW_FIG[New Figure Object]
    end
```

#### Detailed Transformation Steps

1.  **Object State**: The `Figure` object contains `data` (traces like bars, lines) and `layout` (titles, axes).
2.  **`fig.to_json()`**: This Plotly method does the heavy lifting:
    *   Converts NumPy arrays in data traces to standard Python lists.
    *   Handles `datetime` objects.
    *   Serializes the entire figure definition into a specifically formatted JSON string.
3.  **Embedding**: This JSON string is embedded *inside* our main conversation JSON as the `figure_json` field. It is "double-encoded" (assigning a JSON string as a value to a JSON key).

#### Data Transformation Example

**Python Object (Conceptual):**
```python
Figure(
    data=[Bar(x=array([1, 2]), y=array([10, 20]))],
    layout=Layout(title="Sales")
)
```

**Serialized JSON String:**
```json
"{\"data\":[{\"type\":\"bar\",\"x\":[1,2],\"y\":[10,20]}],\"layout\":{\"title\":{\"text\":\"Sales\"}}}"
```
*Note the escaped quotes `\"` because it is a string inside the main JSON file.*

---




















## 8. JSON File Format

### 8.1 Complete JSON Structure

```json
{
  "conversation_id": "053dae09-377c-4c10-b05f-eb6328a3c060",
  "start_time": "2024-01-15T10:30:00.123456",
  "message_count": 4,
  
  "messages": [
    {
      "role": "user",
      "content": "Show me total sales by region",
      "timestamp": "2024-01-15T10:30:05.123456",
      "sql_query": null,
      "has_dataframe": false,
      "visualization": null,
      "figure_json": null,
      "metadata": {"intent": "new_query"}
    },
    {
      "role": "assistant",
      "content": "Here are the total sales by region...",
      "timestamp": "2024-01-15T10:30:08.123456",
      "sql_query": "SELECT region, SUM(sales) FROM data GROUP BY region",
      "has_dataframe": true,
      "visualization": "bar",
      "figure_json": "{\"data\":[{\"type\":\"bar\",\"x\":[...],\"y\":[...]}],\"layout\":{...}}",
      "metadata": {"intent": "new_query", "success": true}
    }
  ],
  
  "data_contexts": [
    {
      "query": "SELECT region, SUM(sales) FROM data GROUP BY region",
      "columns": ["region", "total_sales"],
      "row_count": 5,
      "timestamp": "2024-01-15T10:30:08.123456"
    }
  ],
  
  "visualizations": [
    {
      "question": "Show me total sales by region",
      "chart_type": "bar",
      "data_summary": "5 rows",
      "timestamp": "2024-01-15T10:30:08.123456"
    }
  ]
}
```

### 8.2 Figure JSON Example

The `figure_json` field contains a full Plotly figure:

```json
{
  "data": [
    {
      "type": "bar",
      "x": ["North", "South", "East", "West"],
      "y": [150000, 120000, 180000, 95000],
      "marker": {"color": "#1f77b4"}
    }
  ],
  "layout": {
    "title": {"text": "Total Sales by Region"},
    "xaxis": {"title": {"text": "Region"}},
    "yaxis": {"title": {"text": "Total Sales"}},
    "template": "plotly_dark"
  }
}
```

### 8.3 File Naming Convention

```
conversations/
├── 053dae09-377c-4c10-b05f-eb6328a3c060.json  # UUID v4 format
├── 10eb1515-4763-4055-8205-aa3f50be8066.json
└── ...
```

- Each file is named with the `conversation_id` (UUID v4)
- UUID ensures uniqueness across sessions
- Files sorted by modification time in sidebar

---

























## 9. Function Reference

### 9.1 ConversationState Methods

| Method | Purpose | Parameters | Returns |
|--------|---------|------------|---------|
| `add_message(msg)` | Add message to history | `Message` object | None |
| `add_data_context(ctx)` | Add data context (auto-limits to 10) | `DataContext` object | None |
| `add_visualization(viz)` | Add viz record | `VisualizationRecord` | None |
| `get_recent_messages(n)` | Get last N messages | `n: int` (default 5) | `List[Message]` |
| `get_latest_dataframe()` | Try to get latest DataFrame | None | `Optional[DataFrame]` |
| `clear_old_contexts(max)` | Trim data contexts | `max_keep: int` | None |
| `export_conversation()` | Serialize to dict | None | `Dict` |
| `import_conversation(data)` | Load from dict | `Dict` | None |

### 9.2 App Functions

| Function | Purpose | Location |
|----------|---------|----------|
| `ensure_conversations_dir()` | Create conversations/ if needed | app_gradio_enhanced.py |
| `get_conversation_list()` | List saved conversations for sidebar | app_gradio_enhanced.py |
| `save_current_conversation()` | Save to JSON | app_gradio_enhanced.py |
| `load_conversation(filename)` | Load from JSON | app_gradio_enhanced.py |
| `start_new_chat()` | Reset state | app_gradio_enhanced.py |
| `delete_conversation()` | Delete JSON and reset | app_gradio_enhanced.py |

### 9.3 Helper Functions

| Function | Purpose |
|----------|---------|
| `parse_datetime(dt_str)` | Robust datetime parsing with multiple formats |

---
'





















## 10. Developer Guide

### 10.1 Adding New Fields to Messages

To add a new field to messages:

1. **Update Message dataclass**:
```python
@dataclass
class Message:
    # ... existing fields
    new_field: Optional[str] = None  # Add new field
```

2. **Update export_conversation()**:
```python
"messages": [
    {
        # ... existing fields
        "new_field": msg.new_field
    }
    for msg in self.messages
]
```

3. **Update import_conversation()**:
```python
self.messages = [
    Message(
        # ... existing fields
        new_field=msg.get("new_field")
    )
    for msg in data.get("messages", [])
]
```

4. **Update _update_conversation_state()**:
```python
self.conversation_state.add_message(Message(
    # ... existing fields
    new_field=result.get("new_field")
))
```

### 10.2 Changing Memory Limits

To adjust the data context limit:

```python
# In conversation_manager.py
def add_data_context(self, context: DataContext):
    self.data_contexts.append(context)
    
    # Change this value to adjust limit
    MAX_CONTEXTS = 10  # Default: 10
    
    if len(self.data_contexts) > MAX_CONTEXTS:
        self.data_contexts = self.data_contexts[-MAX_CONTEXTS:]
```

### 10.3 Adding a New Collection Type

To track a new type of data:

1. **Create dataclass**:
```python
@dataclass
class NewRecord:
    field1: str
    field2: int
    timestamp: datetime = field(default_factory=datetime.now)
```

2. **Add to ConversationState**:
```python
class ConversationState:
    def __init__(self, ...):
        # ... existing
        self.new_records: List[NewRecord] = []
    
    def add_new_record(self, record: NewRecord):
        self.new_records.append(record)
```

3. **Update export/import methods** (see pattern above)

### 10.4 Debugging Memory Issues

To inspect current state:

```python
# Get conversation summary
summary = agent.get_conversation_summary()
print(f"Messages: {summary['message_count']}")
print(f"Data Contexts: {len(agent.conversation_state.data_contexts)}")
print(f"Visualizations: {len(agent.conversation_state.visualizations)}")

# Export full state
full_state = agent.export_conversation()
print(json.dumps(full_state, indent=2))
```

### 10.5 Common Issues & Solutions

| Issue | Cause | Solution |
|-------|-------|----------|
| Charts not loading | Invalid figure_json | Check Plotly serialization |
| Large JSON files | Too many messages | Implement message limiting |
| Slow sidebar loading | Many conversation files | Add pagination |
| Memory growing | DataFrames not cleaned | Ensure df_snapshot is small |
| Timestamps broken | Format mismatch | Use parse_datetime helper |

---

## Summary

The memory saving system provides:

1. **In-Memory State**: `ConversationState` holds all active session data
2. **Automatic Saving**: Every interaction triggers `save_current_conversation()`
3. **Full Restoration**: Charts, SQL, and context are fully restored on load
4. **Memory Efficiency**: Only metadata and samples stored, not full DataFrames
5. **Automatic Cleanup**: Data contexts limited to 10 entries

The design balances **persistence** (everything needed to restore a conversation) with **efficiency** (minimal memory footprint).
