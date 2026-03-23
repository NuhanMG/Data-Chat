# Chat-with-DB: Visual Architecture Guide

This document provides visual flowcharts for every major system component and scenario.

---

## 1. User Scenario Flowcharts

### 1.1 Scenario: First-Time User Setup

```mermaid
flowchart TD
    A[User Installs System] --> B[Install Python Dependencies]
    B --> C[Install Ollama]
    C --> D[Pull Required Models]
    D --> E{Have Existing Database?}
    E -->|Yes| F[Run analyze_existing_db.py]
    E -->|No| G[Import Data with csv_to_db.py]
    G --> F
    F --> H[Vector Database Created]
    H --> I[Run app_gradio_enhanced.py]
    I --> J[Open Browser to localhost:6969]
    J --> K[Click Initialize Agent]
    K --> L[System Ready!]
```

### 1.2 Scenario: Simple Question

```mermaid
flowchart TD
    A[User: What is total sales?] --> B[Intent: NEW_QUERY]
    B --> C[Vector Search: Find relevant tables]
    C --> D[Metadata: sales table found]
    D --> E[Generate SQL: SELECT SUM...]
    E --> F[Execute: Returns single row]
    F --> G[Generate Answer: Total sales is $X]
    G --> H{Visualization requested?}
    H -->|No| I[Display Text Answer]
```

### 1.3 Scenario: Visualization Request

```mermaid
flowchart TD
    A[User: Show me sales by region in a bar chart] --> B[Intent: NEW_QUERY]
    B --> C[Vector Search]
    C --> D[Generate SQL: SELECT region, SUM...]
    D --> E[Execute: Returns aggregated data]
    E --> F[Generate Answer]
    F --> G{Keywords: chart, show, bar?}
    G -->|Yes| H[LLM Visualization Analysis]
    H --> I[Recommend: Bar Chart]
    I --> J[Create Plotly Figure]
    J --> K[Display: Answer + Chart + Table]
```

### 1.4 Scenario: Follow-up Question

```mermaid
flowchart TD
    A[Previous: Sales by region chart displayed]
    B[User: Now show that as a pie chart] --> C[Intent Analysis]
    C --> D{References previous? that}
    D -->|Yes| E[Check: references_previous = True]
    E --> F{Intent type?}
    F -->|re_visualize| G[_handle_revisualization]
    G --> H[Get Previous DataFrame]
    H --> I[New Viz Analysis: Pie chart]
    I --> J[Create Pie Chart with Same Data]
    J --> K[Display New Chart]
```

### 1.5 Scenario: Data Transformation Request

```mermaid
flowchart TD
    A[Previous: 1000 rows of sales data]
    B[User: Filter this to only show 2024] --> C[Intent: TRANSFORM]
    C --> D[Get Previous DataFrame]
    D --> E[LLM: Generate Pandas Code]
    E --> F["df = df[df['year'] == 2024]"]
    F --> G[Execute Transformation]
    G --> H[Return Filtered Data]
    H --> I[Display: Filtered 300 rows]
```

### 1.6 Scenario: Complex Multi-Step Query

```mermaid
flowchart TD
    A[User: Which region has highest sales<br/>and what percentage by product?] --> B[Specialized Handler Check]
    B --> C{Pattern Match?}
    C -->|Yes| D[_maybe_handle_top_category_region_breakdown]
    D --> E[Step 1: Find top region]
    E --> F["SQL: SELECT region, SUM(amount)<br/>GROUP BY region ORDER BY DESC LIMIT 1"]
    F --> G[Result: North = $1M]
    G --> H[Step 2: Get breakdown]
    H --> I["SQL: SELECT product, SUM(amount)<br/>WHERE region='North' GROUP BY product"]
    I --> J[Calculate Percentages]
    J --> K[Create Combined Answer + Chart]
```

### 1.7 Scenario: Error Recovery

```mermaid
flowchart TD
    A[User: Show sales by xyz] --> B[Generate SQL]
    B --> C["SQL: SELECT xyz, SUM(amount) FROM sales"]
    C --> D[Execute]
    D --> E{Error: column xyz not found}
    E --> F[Create Error Feedback]
    F --> G[Regenerate SQL]
    G --> H["New prompt includes:<br/>Error: xyz not found<br/>Available columns: region, product..."]
    H --> I[LLM Corrects: SELECT region...]
    I --> J[Execute Successfully]
    J --> K[Return Results]
```

---

## 2. Component Flowcharts

### 2.1 QueryAgentEnhanced Initialization

```mermaid
flowchart TD
    subgraph "Configuration"
        A1[Store paths & settings]
        A2[Set default values]
    end
    
    subgraph "Cache Setup"
        B1[_metadata_cache = dict]
        B2[_embedding_cache = dict]
        B3[_sql_validation_cache = dict]
        B4[_ollama_connection_verified = False]
    end
    
    subgraph "Parallel Processing"
        C1[ThreadPoolExecutor 3 workers]
    end
    
    subgraph "Database Connections"
        D1[SQLite direct connection]
        D2[SQLAlchemy engine]
        D3[LangChain SQLDatabase]
    end
    
    subgraph "Vector Database"
        E1[Connect ChromaDB]
        E2[Get table_metadata collection]
        E3[Get column_metadata collection]
        E4[Load metadata to memory]
    end
    
    subgraph "LLM Setup"
        F1[Initialize ChatOllama]
        F2[Create SQL query chain]
        F3[Initialize parsers]
    end
    
    A1 --> A2 --> B1 --> B2 --> B3 --> B4
    B4 --> C1 --> D1 --> D2 --> D3
    D3 --> E1 --> E2 --> E3 --> E4
    E4 --> F1 --> F2 --> F3 --> G[Ready]
```

### 2.2 SQL Query Chain

```mermaid
flowchart TD
    subgraph "Input"
        A[User Question]
    end
    
    subgraph "Context Building"
        B[Get Conversation History]
        C[Build Context Prompt]
        D[Add Dashboard Hints if viz request]
    end
    
    subgraph "Metadata Retrieval"
        E[Check Metadata Cache]
        F{Cache Hit?}
        G[Generate Query Embedding]
        H[Search ChromaDB]
        I[Format Results]
        J[Cache Results]
    end
    
    subgraph "SQL Generation"
        K[Combine: Context + Metadata + Question]
        L[LangChain SQL Chain]
        M[LLM Generates SQL]
    end
    
    subgraph "Validation"
        N[Check SQL Validation Cache]
        O{Cache Hit?}
        P[_clean_sql]
        Q[_validate_and_fix_tables]
        R[_add_safety_limits]
        S[Cache Result]
    end
    
    subgraph "Output"
        T[Final Valid SQL]
    end
    
    A --> B --> C --> D --> E --> F
    F -->|Yes| K
    F -->|No| G --> H --> I --> J --> K
    K --> L --> M --> N --> O
    O -->|Yes| T
    O -->|No| P --> Q --> R --> S --> T
```

### 2.3 DataFrameFactory Routing

```mermaid
flowchart TD
    subgraph "Input"
        A[SQL Query + Connection]
    end
    
    subgraph "Configuration Check"
        B{ENABLE_DASK?}
        C{force_pandas?}
        D{Has params?}
    end
    
    subgraph "Size Estimation"
        E[Check Row Count Cache]
        F{Cache Hit?}
        G[Try LIMIT clause]
        H[Try GROUP BY heuristic]
        I[Try sqlite_stat1]
        J[Try Fast COUNT]
        K[Subquery COUNT]
        L[Cache Estimate]
    end
    
    subgraph "Backend Selection"
        M{< 100K rows?}
        N{< 10M rows?}
        O[Use Pandas]
        P[Use Dask Optimized<br/>2-4 partitions]
        Q[Use Dask Full<br/>8+ partitions]
    end
    
    subgraph "Execution"
        R[pd.read_sql_query]
        S[Load to Pandas then<br/>dd.from_pandas]
        T[Return DataFrame]
    end
    
    A --> B
    B -->|No| O
    B -->|Yes| C
    C -->|Yes| O
    C -->|No| D
    D -->|Yes| O
    D -->|No| E --> F
    F -->|Yes| M
    F -->|No| G --> H --> I --> J --> K --> L --> M
    M -->|Yes| O
    M -->|No| N
    N -->|Yes| P
    N -->|No| Q
    O --> R --> T
    P --> S --> T
    Q --> S --> T
```

### 2.4 Vector Search Pipeline

```mermaid
flowchart TD
    subgraph "Input"
        A[Search Query Text]
    end
    
    subgraph "Embedding Generation"
        B[Check Embedding Cache]
        C{Cache Hit?}
        D[Normalize Text]
        E[POST to Ollama /api/embeddings]
        F[Receive 768-dim Vector]
        G[Cache Embedding]
    end
    
    subgraph "ChromaDB Query"
        H[Query table_collection]
        I[Cosine Similarity Search]
        J[Return Top-K Results]
    end
    
    subgraph "Output"
        K[Documents + Metadata]
    end
    
    A --> B --> C
    C -->|Yes| H
    C -->|No| D --> E --> F --> G --> H
    H --> I --> J --> K
```

### 2.5 Answer Generation Pipeline

```mermaid
flowchart TD
    subgraph "Input"
        A[Question + DataFrame + SQL]
    end
    
    subgraph "Data Preparation"
        B{DataFrame Empty?}
        C[Return: No results found]
        D[Get Row Count]
        E[Get Column Names]
        F[Ensure Pandas max 30 rows]
        G[Convert to String]
    end
    
    subgraph "Prompt Construction"
        H[Build Answer Prompt]
        I[Include: Question]
        J[Include: Data Summary]
        K[Include: Column Types]
        L[Include: Sample Data]
        M[Include: Format Instructions]
    end
    
    subgraph "LLM Invocation"
        N[Send to Ollama]
        O[Receive Response]
        P[Strip/Clean Response]
    end
    
    subgraph "Output"
        Q[Natural Language Answer]
    end
    
    A --> B
    B -->|Yes| C
    B -->|No| D --> E --> F --> G
    G --> H --> I --> J --> K --> L --> M
    M --> N --> O --> P --> Q
```

### 2.6 Visualization Creation Pipeline

```mermaid
flowchart TD
    subgraph "Input"
        A[DataFrame + VizResponse]
    end
    
    subgraph "Dask Handling"
        B{Is Dask DataFrame?}
        C{> 10K rows?}
        D[Sample 10,000 rows]
        E[Compute to Pandas]
        F[Use Pandas directly]
    end
    
    subgraph "Axis Normalization"
        G[Resolve x_axis column]
        H[Resolve y_axis column]
        I[Resolve color_by column]
        J[Set defaults if None]
    end
    
    subgraph "Data Type Check"
        K{All columns categorical?}
        L[Compute value counts]
        M[Use data directly]
    end
    
    subgraph "Chart Creation"
        N{Chart Type}
        O[px.bar]
        P[px.line]
        Q[px.pie]
        R[px.scatter]
        S[px.histogram]
        T[px.box]
        U[Melt + px.bar grouped]
    end
    
    subgraph "Styling"
        V[Apply Template]
        W[Configure Legend]
        X[Add Gridlines]
        Y[Set Height]
    end
    
    subgraph "Category Ordering"
        Z{Range-like categories?}
        AA[Apply Custom Order]
    end
    
    subgraph "Output"
        BB[Plotly Figure]
    end
    
    A --> B
    B -->|Yes| C
    C -->|Yes| D --> G
    C -->|No| E --> G
    B -->|No| F --> G
    G --> H --> I --> J --> K
    K -->|Yes| L --> N
    K -->|No| M --> N
    N -->|bar| O
    N -->|line| P
    N -->|pie| Q
    N -->|scatter| R
    N -->|histogram| S
    N -->|box| T
    N -->|multiple_bar| U
    O --> V
    P --> V
    Q --> V
    R --> V
    S --> V
    T --> V
    U --> V
    V --> W --> X --> Y --> Z
    Z -->|Yes| AA --> BB
    Z -->|No| BB
```

---

## 3. State Management Flowcharts

### 3.1 Conversation State Lifecycle

```mermaid
flowchart TD
    subgraph "Creation"
        A[New Chat Started]
        B[Generate UUID]
        C[Initialize Empty Lists]
        D[Set Start Time]
    end
    
    subgraph "During Conversation"
        E[User Asks Question]
        F[Add User Message]
        G[Process Question]
        H[Add Assistant Message]
        I[Add Data Context]
        J[Add Visualization Record]
        K[Trim Old Contexts if > 10]
    end
    
    subgraph "Persistence"
        L[Export to Dict]
        M[Write to JSON File]
        N[Store in conversations/]
    end
    
    subgraph "Restoration"
        O[User Selects History]
        P[Read JSON File]
        Q[Import from Dict]
        R[Restore Messages]
        S[Restore Data Contexts]
        T[Restore Visualizations]
    end
    
    A --> B --> C --> D --> E
    E --> F --> G --> H --> I --> J --> K
    K --> L --> M --> N
    
    O --> P --> Q --> R --> S --> T
```

### 3.2 Message Structure

```mermaid
flowchart TD
    subgraph "User Message"
        A1[role: user]
        A2[content: question text]
        A3[timestamp: now]
        A4[metadata: intent type]
    end
    
    subgraph "Assistant Message"
        B1[role: assistant]
        B2[content: answer text]
        B3[timestamp: now]
        B4[sql_query: generated SQL]
        B5[dataframe_snapshot]
        B6[visualization: chart type]
        B7[figure_json: Plotly JSON]
        B8[metadata: success, intent]
    end
    
    subgraph "DataFrame Snapshot"
        C1[columns: list of names]
        C2[row_count: integer]
        C3[sample: first 3 rows as dict]
    end
    
    B5 --> C1
    B5 --> C2
    B5 --> C3
```

### 3.3 Cache Management

```mermaid
flowchart TD
    subgraph "Embedding Cache"
        A1[Key: MD5 of normalized text]
        A2[Value: 768-dim vector]
        A3[Eviction: None automatic]
    end
    
    subgraph "Metadata Cache"
        B1[Key: MD5 of sorted question words]
        B2[Value: Formatted metadata string]
        B3[Eviction: None automatic]
    end
    
    subgraph "SQL Validation Cache"
        C1[Key: MD5 of SQL query]
        C2[Value: Validated SQL]
        C3[Eviction: Remove 50 oldest when > 100]
    end
    
    subgraph "Row Count Cache"
        D1[Key: MD5 of SQL query]
        D2[Value: Estimated row count]
        D3[Eviction: None automatic]
    end
    
    subgraph "Ollama Connection Cache"
        E1[Key: Single boolean]
        E2[Value: Connection verified]
        E3[Eviction: Session-based]
    end
```

---

## 4. Error Handling Flowcharts

### 4.1 SQL Generation Error Flow

```mermaid
flowchart TD
    A[Generate SQL Attempt 1] --> B{Success?}
    B -->|Yes| C[Return SQL]
    B -->|No| D[Log Error]
    D --> E{Attempt < 3?}
    E -->|No| F[Raise Exception]
    E -->|Yes| G[Simplify Prompt]
    G --> H[Generate SQL Attempt N]
    H --> I{Success?}
    I -->|Yes| C
    I -->|No| E
```

### 4.2 SQL Execution Error Flow

```mermaid
flowchart TD
    A[Execute SQL] --> B{Success?}
    B -->|Yes| C[Return DataFrame]
    B -->|No| D[Capture Error Message]
    D --> E{Attempt < 2?}
    E -->|No| F[Return Error Response]
    E -->|Yes| G[Analyze Error]
    G --> H[Get Alias Summary]
    H --> I[Create Error Feedback Prompt]
    I --> J[Regenerate SQL]
    J --> K[Clean & Validate]
    K --> L[Execute Again]
    L --> M{Success?}
    M -->|Yes| C
    M -->|No| F
```

### 4.3 Visualization Error Flow

```mermaid
flowchart TD
    A[Create Visualization] --> B{Success?}
    B -->|Yes| C[Return Figure]
    B -->|No| D[Log Error]
    D --> E[Try Fallback]
    E --> F{Fallback Type?}
    F -->|Box Plot Fail| G[Try Bar Chart]
    F -->|Other| H[Return None]
    G --> I{Bar Success?}
    I -->|Yes| C
    I -->|No| H
```

### 4.4 Vector Database Error Flow

```mermaid
flowchart TD
    A[Vector DB Operation] --> B{Connection OK?}
    B -->|No| C[Log Warning]
    C --> D[Use Basic Schema]
    D --> E[Continue with Limited Accuracy]
    B -->|Yes| F{Collection Exists?}
    F -->|No| C
    F -->|Yes| G{Query Success?}
    G -->|No| C
    G -->|Yes| H[Return Results]
```

---

## 5. UI Event Flowcharts

### 5.1 Initialize Agent Flow

```mermaid
flowchart TD
    A[User Clicks Initialize] --> B[Get Form Values]
    B --> C[db_path, vector_db, model]
    C --> D{Database Exists?}
    D -->|No| E[Return Error: DB not found]
    D -->|Yes| F[Create ConversationState]
    F --> G[Create QueryAgentEnhanced]
    G --> H{Initialization Success?}
    H -->|No| I[Return Error Message]
    H -->|Yes| J[Get Conversation List]
    J --> K[Update UI: Status + History]
```

### 5.2 Process Question Flow

```mermaid
flowchart TD
    A[User Submits Question] --> B{Agent Initialized?}
    B -->|No| C[Add Warning to History]
    B -->|Yes| D{Question Empty?}
    D -->|Yes| E[Return Unchanged]
    D -->|No| F[Call answer_question_with_context]
    F --> G[Get Backend Info]
    G --> H[Build Answer Text]
    H --> I[Add to Chat History]
    I --> J{Has Visualization?}
    J -->|Yes| K[Add Chart to History]
    J -->|No| L{Has Data?}
    K --> L
    L -->|Yes| M[Add Table to History]
    L -->|No| N[Save Conversation]
    M --> N
    N --> O[Update History List]
    O --> P[Clear Input Box]
```

### 5.3 Load Conversation Flow

```mermaid
flowchart TD
    A[User Selects History Item] --> B{Filename Valid?}
    B -->|No| C[Return Empty]
    B -->|Yes| D{File Exists?}
    D -->|No| E[Return: File not found]
    D -->|Yes| F[Read JSON File]
    F --> G[Create New ConversationState]
    G --> H[Import Conversation Data]
    H --> I[Link to Agent]
    I --> J[Reconstruct History]
    
    subgraph "Reconstruction Loop"
        K[For each message]
        L{Role = user?}
        M[Store as pending_user]
        N[Build content with SQL]
        O[Add user-assistant pair]
        P{Has figure_json?}
        Q[Recreate Plotly Figure]
        R[Add chart to history]
        S{Has dataframe_snapshot?}
        T[Recreate DataFrame sample]
        U[Add table to history]
    end
    
    J --> K --> L
    L -->|Yes| M --> K
    L -->|No| N --> O --> P
    P -->|Yes| Q --> R --> S
    P -->|No| S
    S -->|Yes| T --> U --> K
    S -->|No| K
```

### 5.4 New Chat Flow

```mermaid
flowchart TD
    A[User Clicks New Chat] --> B[Create New ConversationState]
    B --> C[Generate New UUID]
    C --> D[Update Agent's State]
    D --> E[Clear Chat Display]
    E --> F[Update Status: New Chat Started]
```

### 5.5 Delete Conversation Flow

```mermaid
flowchart TD
    A[User Clicks Delete] --> B{Conversation Exists?}
    B -->|No| C[Show: Not saved yet]
    B -->|Yes| D[Build File Path]
    D --> E{File Exists?}
    E -->|No| C
    E -->|Yes| F[Delete JSON File]
    F --> G{Delete Success?}
    G -->|No| H[Show: Error deleting]
    G -->|Yes| I[Show: Deleted]
    I --> J[Create New ConversationState]
    J --> K[Update Agent's State]
    K --> L[Clear Chat Display]
    L --> M[Refresh History List]
```

---

## 6. Database Analysis Flowcharts

### 6.1 analyze_existing_db.py Flow

```mermaid
flowchart TD
    A[Start Script] --> B[Parse Arguments]
    B --> C[Initialize ExistingDatabaseAnalyzer]
    C --> D[Connect to Source SQLite]
    D --> E[Setup ChromaDB Collections]
    E --> F[Get All Table Names]
    
    subgraph "For Each Table"
        G[analyze_table]
        H[Get Row Count]
        I[Get Column Schema]
        J[Sample Random Rows]
        K[LLM: Analyze Table Metadata]
        
        subgraph "For Each Column"
            L[Get Unique Count]
            M[Get Null Count]
            N[Get Sample Values]
            O[LLM: Analyze Column Type]
        end
        
        P[Generate Embeddings]
        Q[Store in ChromaDB]
    end
    
    F --> G --> H --> I --> J --> K
    K --> L --> M --> N --> O
    O --> P --> Q
    Q --> R{More Tables?}
    R -->|Yes| G
    R -->|No| S[Complete!]
```

### 6.2 Vector Database Creation

```mermaid
flowchart TD
    subgraph "Table Metadata"
        A1[Table Name]
        A2[Description from LLM]
        A3[Business Context]
        A4[Category]
        A5[Row Count]
        A6[Column Count]
    end
    
    subgraph "Column Metadata"
        B1[Table Name]
        B2[Column Name]
        B3[SQL Type]
        B4[Python Type]
        B5[Description]
        B6[Business Meaning]
        B7[Constraints]
    end
    
    subgraph "Embedding Generation"
        C1[Combine: Description + Context]
        C2[Send to Ollama nomic-embed-text]
        C3[Receive 768-dim Vector]
    end
    
    subgraph "ChromaDB Storage"
        D1[table_metadata Collection]
        D2[column_metadata Collection]
    end
    
    A1 --> C1
    A2 --> C1
    A3 --> C1
    C1 --> C2 --> C3 --> D1
    
    B2 --> C1
    B5 --> C1
    B6 --> C1
```

---

## 7. Performance Optimization Flowcharts

### 7.1 Parallel Execution Strategy

```mermaid
flowchart TD
    subgraph "Sequential Approach (Old)"
        A1[Execute SQL] --> A2[Wait]
        A2 --> A3[Generate Answer] --> A4[Wait]
        A4 --> A5[Check Visualization] --> A6[Wait]
        A6 --> A7[Create Chart]
    end
    
    subgraph "Parallel Approach (Current)"
        B1[Execute SQL] --> B2[Wait]
        B2 --> B3[Submit to ThreadPool]
        B3 --> B4[Thread 1: Generate Answer]
        B3 --> B5[Thread 2: Check Visualization]
        B4 --> B6[Collect Results]
        B5 --> B6
        B6 --> B7[Create Chart if needed]
    end
    
    A7 -.->|~6s total| Z1[Result]
    B7 -.->|~4s total| Z2[Result]
```

### 7.2 Caching Strategy

```mermaid
flowchart TD
    subgraph "Request Arrives"
        A[Operation Request]
    end
    
    subgraph "Cache Check Layer"
        B{Check Cache}
        C[Cache Hit: Return Immediately]
        D[Cache Miss: Proceed]
    end
    
    subgraph "Compute Layer"
        E[Perform Operation]
        F[Store in Cache]
        G[Return Result]
    end
    
    A --> B
    B -->|Hit| C
    B -->|Miss| D --> E --> F --> G
```

### 7.3 Dask Lazy Evaluation

```mermaid
flowchart TD
    subgraph "Traditional Pandas"
        A1[Load All Data] --> A2[Filter] --> A3[Aggregate] --> A4[Result]
        A1 -.->|Memory: 100%| A2
        A2 -.->|Memory: 50%| A3
        A3 -.->|Memory: 1%| A4
    end
    
    subgraph "Dask Lazy Evaluation"
        B1[Create Task Graph] --> B2[Optimize Graph] --> B3[Execute on Demand]
        B1 -.->|Memory: 0%| B2
        B2 -.->|Memory: 0%| B3
        B3 -.->|Memory: ~10%| B4[Result]
    end
```

---

## 8. Quick Reference Diagrams

### 8.1 File Dependency Graph

```mermaid
flowchart LR
    subgraph "Entry Point"
        APP[app_gradio_enhanced.py]
    end
    
    subgraph "Core"
        QA[QueryAgent_Ollama_Enhanced.py]
        CM[conversation_manager.py]
        DF[dataframe_factory.py]
    end
    
    subgraph "Setup"
        ADB[PRE/analyze_existing_db.py]
    end
    
    subgraph "External"
        OL[Ollama API]
        CHR[ChromaDB]
        SQL[SQLite]
        GR[Gradio]
        PL[Plotly]
    end
    
    APP --> QA
    APP --> CM
    APP --> GR
    QA --> CM
    QA --> DF
    QA --> OL
    QA --> CHR
    QA --> SQL
    QA --> PL
    ADB --> OL
    ADB --> CHR
    ADB --> SQL
```

### 8.2 Data Type Flow

```mermaid
flowchart LR
    subgraph "Input"
        Q[User Question<br/>str]
    end
    
    subgraph "Processing"
        I[IntentAnalysis<br/>Pydantic]
        VR[VisualizationResponse<br/>Pydantic]
        SQL[SQL Query<br/>str]
    end
    
    subgraph "Data"
        DF[UnifiedDataFrame<br/>Pandas/Dask]
        PD[pd.DataFrame]
    end
    
    subgraph "Output"
        ANS[Answer<br/>str]
        FIG[Figure<br/>Plotly]
        RESULT[Result Dict]
    end
    
    Q --> I
    Q --> SQL
    SQL --> DF
    DF --> PD
    PD --> VR
    VR --> FIG
    DF --> ANS
    ANS --> RESULT
    FIG --> RESULT
```

---

*Visual Architecture Guide Version: 1.0*
