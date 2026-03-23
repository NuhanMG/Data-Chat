# DEVELOPER IMPLEMENTATION GUIDE
# RAG System Components - Code Reference & Examples

**Version:** 3.0  
**Last Updated:** January 13, 2026

---

## TABLE OF CONTENTS

1. [Quick Start](#1-quick-start)
2. [Component Integration](#2-component-integration)
3. [QueryAgentEnhanced - Deep Dive](#3-queryagentenhanced---deep-dive)
4. [ConversationManager - Usage Patterns](#4-conversationmanager---usage-patterns)
5. [DataFrameFactory - Scaling Guide](#5-dataframefactory---scaling-guide)
6. [Gradio UI - Customization](#6-gradio-ui---customization)
7. [Extension Points](#7-extension-points)
8. [Troubleshooting Guide](#8-troubleshooting-guide)

---

## 1. QUICK START

### Installation

```bash
# Clone or navigate to project directory
cd Chat-with-DB

# Install dependencies
pip install -r requirements.txt

# Ensure Ollama is running
ollama serve

# Pull required models
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

### Launch Application

```bash
# Start the Gradio web interface
python app_gradio_enhanced.py

# Access at http://localhost:6969
```

### Minimal Code Example

```python
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from conversation_manager import ConversationState

# Initialize
agent = QueryAgentEnhanced(
    source_db_path="your_database.db",
    vector_db_path="./chroma_db_768dim",
    llm_model="qwen2.5:7b"
)

# Ask a question
result = agent.answer_question_with_context("Show me total sales by region")

# Access results
print(result['answer'])           # Natural language answer
print(result['sql_query'])        # Generated SQL
print(result['data'])             # DataFrame (Pandas or Dask)
print(result['visualization'])    # Chart info (if applicable)

# Cleanup
agent.close()
```

---

## 2. COMPONENT INTEGRATION

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        COMPONENT RELATIONSHIPS                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  app_gradio_enhanced.py                                                 │
│         │                                                               │
│         │ creates & manages                                             │
│         ▼                                                               │
│  QueryAgentEnhanced ◄────────────────────────────────────────────────┐ │
│         │                                                             │ │
│         ├─── uses ───► ConversationState                              │ │
│         │                    │                                        │ │
│         │                    ├─ Message                               │ │
│         │                    ├─ DataContext                           │ │
│         │                    └─ VisualizationRecord                   │ │
│         │                                                             │ │
│         ├─── uses ───► DataFrameFactory                               │ │
│         │                    │                                        │ │
│         │                    ├─ from_sql()                            │ │
│         │                    ├─ ensure_pandas()                       │ │
│         │                    └─ get_backend_name()                    │ │
│         │                                                             │ │
│         ├─── uses ───► ChromaDB (vector search)                       │ │
│         │                                                             │ │
│         ├─── uses ───► Ollama LLM (qwen2.5:7b)                        │ │
│         │                                                             │ │
│         └─── uses ───► Plotly (visualizations)                        │ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Import Structure

```python
# In app_gradio_enhanced.py
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from conversation_manager import ConversationState, parse_datetime
from dataframe_factory import DataFrameFactory, ensure_pandas, get_backend_name

# In QueryAgent_Ollama_Enhanced.py
from dataframe_factory import (
    from_sql, 
    ensure_pandas, 
    DataFrameFactory, 
    UnifiedDataFrame,
    get_backend_name
)
from conversation_manager import ConversationState, Message, DataContext, VisualizationRecord
```

---

## 3. QUERYAGENTENHANCED - DEEP DIVE

### Constructor Options

```python
agent = QueryAgentEnhanced(
    # Required
    source_db_path="path/to/database.db",
    
    # Optional with defaults
    vector_db_path="./chroma_db_768dim",    # ChromaDB location
    llm_model="qwen2.5:7b",                  # Ollama model
    conversation_state=None,                  # Or pass existing state
    max_context_messages=10,                  # Context window
    max_data_contexts=20,                     # Data snapshot limit
    temperature=0.0,                          # LLM temperature
    ollama_base_url="http://localhost:11434", # Ollama API URL
    embedding_model="nomic-embed-text"        # Embedding model
)
```

### Main Entry Point

```python
def answer_question_with_context(
    self,
    question: str,
    reuse_data: bool = False
) -> Dict[str, Any]:
    """
    Main entry point for processing questions.
    
    Args:
        question: User's natural language question
        reuse_data: If True, prefer reusing previous DataFrame
    
    Returns:
        {
            "success": bool,
            "question": str,
            "sql_query": Optional[str],
            "answer": str,
            "data": UnifiedDataFrame,
            "visualization": {
                "chart": go.Figure,
                "type": str,
                "rationale": str
            } or None,
            "intent": str,
            "reused_data": bool,
            "conversation_id": str
        }
    """
```

### Intent-Based Processing

```python
# Intent types and their handlers
INTENT_HANDLERS = {
    "new_query": "_process_new_query",        # Fresh SQL query
    "re_visualize": "_handle_revisualization", # New chart, same data
    "transform": "_handle_transformation",     # Filter/sort/calculate
    "combine": "_process_new_query",           # Currently treated as new
    "compare": "_process_new_query",           # Currently treated as new
    "clarify": "_process_with_existing_data"   # Explain existing data
}

# Heuristic intent detection (fast, no LLM call)
def _analyze_question_intent(self, question: str) -> IntentAnalysis:
    q_lower = question.lower()
    
    # Check for visualization keywords
    if any(w in q_lower for w in ["show again", "visualize", "chart", "graph"]):
        intent = "re_visualize"
    # Check for transformation keywords
    elif any(w in q_lower for w in ["calculate", "filter", "sort", "group by"]):
        intent = "transform"
    # ... more heuristics
    else:
        intent = "new_query"
    
    # Check for references to previous data
    reference_keywords = ["that", "this", "previous", "last", "it"]
    references_previous = any(word in q_lower for word in reference_keywords)
    
    return IntentAnalysis(
        intent=intent,
        references_previous=references_previous,
        referenced_concepts=[],
        needs_context=references_previous,
        confidence=0.8
    )
```

### SQL Generation with Retry

```python
def _generate_sql_with_retry(self, question, context_prompt, metadata_str, max_retries=3):
    """Generate SQL with automatic retry on failure"""
    
    for attempt in range(max_retries):
        try:
            # Combine metadata and context
            full_prompt = f"{metadata_str}\n\n{context_prompt}"
            
            # Simplify prompt on retry
            if attempt > 0:
                full_prompt = f"""Generate a valid SQLite query.
Return ONLY the SQL query, nothing else.

Question: {question}

Available tables and columns:
{metadata_str}"""
            
            # Invoke LangChain SQL chain
            sql_query = self.query_chain.invoke({"question": full_prompt})
            
            # Pre-validate
            cleaned = self._clean_sql(sql_query)
            if re.match(r"(?i)^(SELECT|WITH)\b", cleaned):
                return sql_query
                
        except Exception as e:
            last_error = str(e)
    
    raise Exception(f"Failed to generate SQL: {last_error}")
```

### SQL Cleaning Pipeline

```python
def _clean_sql(self, query: str) -> str:
    """
    Comprehensive SQL cleaning:
    
    1. Detect malformed responses (echoed prompts)
    2. Remove markdown fences (```sql ... ```)
    3. Extract SQL after markers (SQLQuery:, SQL:)
    4. Remove explanatory text before SELECT/WITH
    5. Handle numbered steps
    6. Extract first valid statement
    7. Fix syntax issues (quotes, aliases)
    8. Balance unmatched quotes
    """
```

### Visualization Creation

```python
def _create_visualization(self, df, viz_response) -> Optional[go.Figure]:
    """
    Create Plotly visualization.
    
    Supports:
    - bar, multiple_bar (grouped)
    - line (with markers)
    - pie (top 10, with legend)
    - scatter
    - histogram (smart: bar for categorical)
    - box (with outliers)
    
    Features:
    - Dask to Pandas conversion (samples if >10K)
    - Smart column selection
    - Category ordering for ranges
    - Count aggregation for all-categorical data
    """
    
    # Example: Handle categorical-only data
    if len(numeric_cols) == 0:
        # Compute counts for visualization
        df_counts = df.groupby([x_col, color_col]).size().reset_index(name='count')
        y_axis = 'count'
```

---

## 4. CONVERSATIONMANAGER - USAGE PATTERNS

### Creating and Managing State

```python
from conversation_manager import ConversationState, Message, DataContext

# Create new conversation
conversation = ConversationState()
print(f"Conversation ID: {conversation.conversation_id}")

# Add user message
conversation.add_message(Message(
    role="user",
    content="What are the top selling products?",
    metadata={"intent": "new_query"}
))

# Add assistant response with data
conversation.add_message(Message(
    role="assistant",
    content="Here are the top selling products...",
    sql_query="SELECT product, SUM(sales) FROM orders GROUP BY product",
    dataframe_snapshot={
        "columns": ["product", "total_sales"],
        "row_count": 10,
        "sample": {"product": ["A", "B"], "total_sales": [1000, 800]}
    },
    visualization="bar",
    figure_json='{"data":[...],"layout":{...}}',
    metadata={"intent": "new_query", "success": True}
))

# Add data context
conversation.add_data_context(DataContext(
    query="SELECT product, SUM(sales) FROM orders GROUP BY product",
    columns=["product", "total_sales"],
    row_count=10,
    sample_data={"product": ["A", "B"], "total_sales": [1000, 800]}
))
```

### Exporting and Importing

```python
# Export to JSON-serializable dict
exported = conversation.export_conversation()

# Save to file
import json
with open("conversation.json", "w") as f:
    json.dump(exported, f, indent=2)

# Load from file
with open("conversation.json", "r") as f:
    data = json.load(f)

# Import into new ConversationState
new_conversation = ConversationState()
new_conversation.import_conversation(data)
```

### Reconstructing History with Charts

```python
def load_conversation(filename: str):
    """Reconstruct chat history from saved conversation"""
    
    with open(filepath, 'r') as f:
        data = json.load(f)
    
    conversation_state = ConversationState()
    conversation_state.import_conversation(data)
    
    history = []
    pending_user = None
    
    for msg in conversation_state.messages:
        if msg.role == "user":
            pending_user = msg.content
        elif msg.role == "assistant":
            # Build content with SQL
            content = msg.content
            if msg.sql_query:
                content += f"\n\n**SQL:**\n```sql\n{msg.sql_query}\n```"
            
            history.append((pending_user, content))
            pending_user = None
            
            # Reconstruct chart from JSON
            if msg.figure_json:
                fig = go.Figure(json.loads(msg.figure_json))
                history.append((None, gr.Plot(value=fig, render=False)))
            
            # Reconstruct data table
            if msg.dataframe_snapshot and msg.dataframe_snapshot.get('sample'):
                df = pd.DataFrame.from_dict(msg.dataframe_snapshot['sample'])
                html = df.to_html(classes='data-table', index=False)
                history.append((None, f"<div>{html}</div>"))
    
    return history
```

---

## 5. DATAFRAMEFACTORY - SCALING GUIDE

### Automatic Backend Selection

```python
from dataframe_factory import from_sql, ensure_pandas, get_backend_name

# Automatic routing based on data size
df = from_sql("SELECT * FROM large_table", conn)
print(f"Backend: {get_backend_name(df)}")  # "Pandas" or "Dask"

# Force specific backend
df_pandas = from_sql(sql, conn, force_pandas=True)
df_dask = from_sql(sql, conn, force_dask=True)
```

### Working with Unified DataFrames

```python
from dataframe_factory import DataFrameFactory, UnifiedDataFrame

def process_data(df: UnifiedDataFrame):
    """Process data regardless of backend"""
    
    # Get info (works for both)
    row_count = DataFrameFactory.get_length(df)
    columns = DataFrameFactory.get_columns(df)
    is_empty = DataFrameFactory.empty_check(df)
    
    # Get sample (always returns Pandas)
    sample = DataFrameFactory.head(df, 10)
    
    # Select numeric columns (works for both)
    numeric_df = DataFrameFactory.select_dtypes(df, include=['number'])
    
    # Convert to Pandas for operations that need it
    pandas_df = DataFrameFactory.to_pandas(df)
```

### Ensure Pandas for Visualization

```python
from dataframe_factory import ensure_pandas

def create_chart(df: UnifiedDataFrame):
    """Create visualization with guaranteed Pandas"""
    
    # Convert to Pandas, sample if large
    display_df = ensure_pandas(df, max_rows=10_000)
    
    # Now safe to use with Plotly
    fig = px.bar(display_df, x='category', y='value')
    return fig
```

### Row Count Estimation

```python
from dataframe_factory import DataFrameFactory

# Fast estimation without executing query
estimated_rows = DataFrameFactory.estimate_row_count(sql, conn)

# Uses multiple strategies:
# 1. LIMIT clause detection
# 2. GROUP BY heuristic (~500 rows)
# 3. sqlite_stat1 statistics
# 4. Fast COUNT on table
# 5. Subquery COUNT fallback
```

### Disabling Dask

```python
# Global disable
DataFrameFactory.ENABLE_DASK = False

# All queries now use Pandas regardless of size
df = from_sql("SELECT * FROM huge_table", conn)
# Returns pd.DataFrame
```

---

## 6. GRADIO UI - CUSTOMIZATION

### Custom CSS Styling

```python
custom_css = """
/* Full screen layout */
.gradio-container {
    max-width: 100% !important;
    height: 100vh !important;
}

/* Sidebar styling */
#sidebar_col {
    border-right: 1px solid var(--border-color-primary);
}

/* Chat history scrolling */
#history_list {
    overflow-y: auto !important;
}

/* Data table styling */
.data-table {
    width: 100%;
    border-collapse: collapse;
}
.data-table th {
    background-color: var(--background-fill-secondary);
}
"""
```

### Adding New Models

```python
model_input = gr.Dropdown(
    label="Model", 
    choices=[
        "qwen2.5:7b",
        "qwen2.5-coder:7b",
        "llama3.2:3b",
        "gemma3:4b",
        # Add new models here
        "mistral:7b",
        "codellama:7b",
    ], 
    value="qwen2.5:7b"
)
```

### Custom Event Handlers

```python
# Add custom processing
def custom_process_question(question: str, history: List):
    """Custom question processing with logging"""
    
    # Pre-processing
    logger.info(f"Received question: {question}")
    
    # Call standard processing
    result = agent.answer_question_with_context(question)
    
    # Post-processing
    if result.get('success'):
        # Custom analytics
        track_query(question, result['sql_query'])
    
    # Build response
    # ...
    return history, gr.update()

# Wire to UI
msg_input.submit(fn=custom_process_question, inputs=[msg_input, chatbot], outputs=[chatbot, history_list])
```

### Embedding in Flask/FastAPI

```python
# Flask integration
from flask import Flask
import gradio as gr

app = Flask(__name__)

# Mount Gradio at /chat
gr.mount_gradio_app(app, demo, path="/chat")

@app.route("/")
def home():
    return "Welcome! Chat available at /chat"
```

---

## 7. EXTENSION POINTS

### Custom Intent Handlers

```python
class ExtendedQueryAgent(QueryAgentEnhanced):
    """Extended agent with custom intent handling"""
    
    def _analyze_question_intent(self, question: str) -> IntentAnalysis:
        q_lower = question.lower()
        
        # Custom intent: export
        if any(w in q_lower for w in ["export", "download", "save as"]):
            return IntentAnalysis(
                intent="export",
                references_previous=True,
                referenced_concepts=[],
                needs_context=True,
                confidence=0.9
            )
        
        # Fall back to parent
        return super()._analyze_question_intent(question)
    
    def _handle_export(self, question: str, df: UnifiedDataFrame) -> Dict:
        """Handle export requests"""
        pandas_df = ensure_pandas(df)
        
        # Detect format from question
        if "csv" in question.lower():
            pandas_df.to_csv("export.csv", index=False)
            return {"success": True, "answer": "Exported to export.csv"}
        elif "excel" in question.lower():
            pandas_df.to_excel("export.xlsx", index=False)
            return {"success": True, "answer": "Exported to export.xlsx"}
```

### Custom Visualization Types

```python
def _create_visualization(self, df, viz_response):
    """Extended visualization with custom charts"""
    
    chart_type = viz_response.primary_chart.lower()
    
    # Custom: heatmap
    if chart_type == "heatmap":
        return self._create_heatmap(df, viz_response)
    
    # Custom: treemap
    if chart_type == "treemap":
        return self._create_treemap(df, viz_response)
    
    # Fall back to parent
    return super()._create_visualization(df, viz_response)

def _create_heatmap(self, df, viz_response):
    """Create heatmap visualization"""
    import plotly.express as px
    
    fig = px.imshow(
        df.pivot_table(
            values=viz_response.y_axis,
            index=viz_response.x_axis,
            columns=viz_response.color_by
        ),
        title=viz_response.title
    )
    return fig
```

### Custom SQL Post-Processing

```python
def _validate_and_fix_tables(self, sql_query: str) -> str:
    """Extended SQL validation with custom rules"""
    
    # Standard validation
    sql = super()._validate_and_fix_tables(sql_query)
    
    # Custom: Add company filter for multi-tenant
    if "company_id" not in sql.upper():
        # Add company filter
        sql = self._add_company_filter(sql)
    
    return sql

def _add_company_filter(self, sql: str) -> str:
    """Add company_id filter for multi-tenant isolation"""
    # Implementation...
    pass
```

---

## 8. TROUBLESHOOTING GUIDE

### Common Issues

#### Ollama Connection Failed

```python
# Check Ollama is running
# Terminal: ollama serve

# Verify in code
if not agent.test_ollama_connection():
    print("Ollama not running!")
    print("Run: ollama serve")
```

#### Model Not Found

```bash
# Pull required models
ollama pull qwen2.5:7b
ollama pull nomic-embed-text

# List available models
ollama list
```

#### SQL Generation Failures

```python
# Check for common issues
result = agent.answer_question_with_context(question)

if not result['success']:
    print(f"Error: {result.get('error')}")
    
    # Common causes:
    # 1. Question too vague
    # 2. Table/column names not in metadata
    # 3. Complex JOINs needed
```

#### Memory Issues with Large Data

```python
# Reduce data size
DataFrameFactory.SMALL_DATA_THRESHOLD = 50_000  # Lower threshold

# Or disable Dask and add explicit limits
DataFrameFactory.ENABLE_DASK = False

# Query-level limit
result = agent.answer_question_with_context("Show first 1000 sales")
```

#### ChromaDB Errors

```python
# Rebuild vector database
from PRE.analyze_existing_db import create_metadata_vectordb

create_metadata_vectordb(
    db_path="your_database.db",
    output_path="./chroma_db_768dim"
)
```

### Debugging Tips

```python
# Enable verbose logging
import logging
logging.getLogger().setLevel(logging.DEBUG)

# Inspect conversation state
print(agent.conversation_state.export_conversation())

# Check caches
print(f"Metadata cache: {len(agent._metadata_cache)} entries")
print(f"Embedding cache: {len(agent._embedding_cache)} entries")

# Test SQL cleaning
raw_sql = "```sql\nSELECT * FROM table\n```"
cleaned = agent._clean_sql(raw_sql)
print(f"Cleaned: {cleaned}")
```

### Performance Profiling

```python
import time

# Profile query execution
start = time.time()
result = agent.answer_question_with_context(question)
total = time.time() - start

print(f"Total time: {total:.2f}s")
print(f"SQL: {result.get('sql_query', 'N/A')}")
print(f"Rows: {len(result.get('data', [])):,}")
print(f"Backend: {get_backend_name(result.get('data'))}")
```

---

## QUICK REFERENCE CARD

### Essential Imports

```python
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from conversation_manager import ConversationState, Message, DataContext
from dataframe_factory import from_sql, ensure_pandas, get_backend_name, DataFrameFactory
```

### Minimal Usage

```python
# Initialize
agent = QueryAgentEnhanced("database.db")

# Query
result = agent.answer_question_with_context("Show sales by region")

# Access
answer = result['answer']
data = result['data']
chart = result.get('visualization', {}).get('chart')

# Cleanup
agent.close()
```

### Key Configuration

```python
# DataFrameFactory thresholds
DataFrameFactory.SMALL_DATA_THRESHOLD = 100_000
DataFrameFactory.MEDIUM_DATA_THRESHOLD = 10_000_000
DataFrameFactory.ENABLE_DASK = True

# QueryAgent settings
agent.max_context_messages = 10
agent.max_data_contexts = 20
```

---

**Document Version:** 3.0  
**Generated:** January 13, 2026
