# Chat-with-DB: Developer Quick Start Guide

## Getting Started in 5 Minutes

### Prerequisites

```bash
# 1. Python 3.10+
python --version  # Should be 3.10 or higher

# 2. Ollama (download from https://ollama.com)
ollama --version

# 3. Start Ollama server
ollama serve
```

### Installation

```bash
# Clone the repository
git clone <your-repo-url>
cd Chat-with-DB

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Pull Required Models

```bash
# Main LLM model (choose one)
ollama pull qwen2.5:7b       # Recommended: Good balance
ollama pull qwen2.5:3b       # Lighter: Faster, less accurate
ollama pull llama3.2:3b      # Alternative

# Embedding model (required)
ollama pull nomic-embed-text
```

### Prepare Your Database

```bash
# Option 1: Use provided sample
# (If you have analysis.db already, skip this)

# Option 2: Import from CSV
cd PRE
python csv_to_db.py --input your_data.csv --output ../analysis.db

# Option 3: Import from Excel
python excel_to_db.py --input your_data.xlsx --output ../analysis.db
```

### Create Vector Database

```bash
cd PRE
python analyze_existing_db.py --source ../analysis.db --output ../chroma_db_768dim

# This takes 1-5 minutes depending on database size
# You'll see progress for each table and column
```

### Run the Application

```bash
cd ..  # Back to Chat-with-DB folder
python app_gradio_enhanced.py

# Open browser: http://localhost:6969
```

---

## Quick Code Examples

### Using QueryAgentEnhanced Directly

```python
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced

# Initialize
agent = QueryAgentEnhanced(
    source_db_path="analysis.db",
    vector_db_path="./chroma_db_768dim",
    llm_model="qwen2.5:7b"
)

# Ask a question
result = agent.answer_question_with_context("Show total sales by region")

# Access results
print(result["answer"])       # Natural language answer
print(result["sql_query"])    # Generated SQL
print(result["data"])         # DataFrame
print(result["visualization"]) # Chart info

# Clean up
agent.close()
```

### Custom Conversation Flow

```python
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from conversation_manager import ConversationState

# Create shared conversation state
state = ConversationState()

# Initialize agent with state
agent = QueryAgentEnhanced(
    source_db_path="analysis.db",
    conversation_state=state
)

# Multi-turn conversation
result1 = agent.answer_question_with_context("Show sales by region")
result2 = agent.answer_question_with_context("Now show that as a pie chart")  # Uses context
result3 = agent.answer_question_with_context("Filter to only 2024")  # Transforms data

# Export conversation
conversation_data = state.export_conversation()
```

### Using DataFrameFactory

```python
from dataframe_factory import from_sql, ensure_pandas, get_backend_name
import sqlite3

conn = sqlite3.connect("analysis.db")

# Auto-routing (Pandas for small, Dask for large)
df = from_sql("SELECT * FROM sales", conn)
print(f"Backend: {get_backend_name(df)}")  # "Pandas" or "Dask"

# Force Pandas
df = from_sql("SELECT * FROM sales", conn, force_pandas=True)

# Convert to Pandas (safe for any type)
pandas_df = ensure_pandas(df)

# Limit rows for display
display_df = ensure_pandas(df, max_rows=100)
```

### Custom Visualization

```python
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced, VisualizationResponse

agent = QueryAgentEnhanced(source_db_path="analysis.db")
result = agent.answer_question_with_context("Get sales by region")

# Create custom visualization
custom_viz = VisualizationResponse(
    should_visualize=True,
    chart_types=["pie"],
    primary_chart="pie",
    x_axis="region",
    y_axis="total_sales",
    color_by=None,
    title="Regional Sales Distribution",
    visualization_rationale="Pie chart for proportional view"
)

fig = agent._create_visualization(result["data"], custom_viz)
fig.show()  # Display in browser
```

---

## API Reference

### QueryAgentEnhanced

#### Constructor
```python
QueryAgentEnhanced(
    source_db_path: str,
    vector_db_path: str = "./chroma_db_768dim",
    llm_model: str = "qwen2.5:7b",
    conversation_state: Optional[ConversationState] = None,
    max_context_messages: int = 10,
    max_data_contexts: int = 20,
    temperature: float = 0.0,
    ollama_base_url: str = "http://localhost:11434",
    embedding_model: str = "nomic-embed-text"
)
```

#### Main Methods

| Method | Description | Returns |
|--------|-------------|---------|
| `answer_question_with_context(question, reuse_data=False)` | Process question | `Dict` with answer, data, viz |
| `search_tables(query, n_results=5)` | Semantic table search | `Dict` with results |
| `search_columns(query, n_results=10)` | Semantic column search | `Dict` with results |
| `get_summary()` | Database summary | `Dict` with table info |
| `export_conversation()` | Export conversation | `Dict` (JSON-serializable) |
| `close()` | Cleanup resources | `None` |

### DataFrameFactory

| Function | Description |
|----------|-------------|
| `from_sql(sql, conn, **kwargs)` | Load data with auto-routing |
| `to_pandas(df)` | Convert to Pandas |
| `ensure_pandas(df, max_rows=None)` | Guarantee Pandas output |
| `get_backend_name(df)` | Get "Pandas" or "Dask" |
| `get_length(df)` | Row count |
| `is_dask(df)` | Check if Dask |
| `empty_check(df)` | Check if empty |

### ConversationState

| Method | Description |
|--------|-------------|
| `add_message(msg)` | Add Message to history |
| `add_data_context(ctx)` | Add DataContext |
| `get_recent_messages(n)` | Get last N messages |
| `export_conversation()` | Serialize to dict |
| `import_conversation(data)` | Load from dict |

---

## Configuration

### Environment Variables

Create `.env` file in project root:

```env
# Optional: Override Ollama URL
OLLAMA_BASE_URL=http://localhost:11434

# Optional: Set default model
LLM_MODEL=qwen2.5:7b
```

### Tuning Parameters

```python
# In DataFrameFactory
SMALL_DATA_THRESHOLD = 100_000      # Below this: always Pandas
MEDIUM_DATA_THRESHOLD = 10_000_000  # Above this: full Dask
DASK_PARTITIONS = 8                 # Dask partition count
ENABLE_DASK = True                  # Set False to disable Dask

# In QueryAgentEnhanced
MAX_DASHBOARD_ROWS = 100_000        # Max rows before forced aggregation
```

### Available Models

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| `qwen2.5:7b` | 4.4GB | Medium | High |
| `qwen2.5:3b` | 2.0GB | Fast | Medium |
| `qwen2.5-coder:7b` | 4.4GB | Medium | High (code) |
| `llama3.2:3b` | 2.0GB | Fast | Medium |
| `gemma3:4b` | 2.5GB | Fast | Medium |
| `deepseek-r1:8b` | 4.9GB | Slow | High |

---

## Common Tasks

### Add Support for New Chart Type

```python
# In _create_visualization method, add:
elif chart_type == "treemap":
    fig = px.treemap(
        df,
        path=[x_axis],
        values=y_axis,
        title=title
    )
```

### Add New Intent Type

```python
# 1. Add to QuestionIntent enum
class QuestionIntent(str, Enum):
    FORECAST = "forecast"

# 2. Add detection in _analyze_question_intent
if any(w in q_lower for w in ["predict", "forecast", "future"]):
    intent = "forecast"

# 3. Handle in answer_question_with_context
if intent.intent == "forecast":
    result = self._handle_forecast(question, df)
```

### Customize Answer Format

```python
# Override _generate_answer or modify the prompt template
def _generate_answer_custom(self, question, df, sql_query):
    # Your custom prompt
    answer_prompt = f"""
    Your custom template here...
    """
    response = self.llm.invoke(answer_prompt)
    return response.content
```

### Add Logging

```python
import logging

# Set debug level
logging.basicConfig(level=logging.DEBUG)

# Or specific logger
logger = logging.getLogger("QueryAgent_Ollama_Enhanced")
logger.setLevel(logging.DEBUG)
```

---

## Troubleshooting

### "Cannot connect to Ollama"
```bash
# Check if Ollama is running
ollama list

# Start Ollama server
ollama serve
```

### "Model not found"
```bash
# Pull the model
ollama pull qwen2.5:7b
```

### "Vector database not found"
```bash
# Run the analyzer
cd PRE
python analyze_existing_db.py --source ../analysis.db --output ../chroma_db_768dim
```

### "Out of memory"
```python
# Option 1: Reduce thresholds
DataFrameFactory.SMALL_DATA_THRESHOLD = 50_000

# Option 2: Force Pandas with limits
df = from_sql(sql, conn, force_pandas=True)
df = df.head(10000)

# Option 3: Add manual LIMIT
sql = sql + " LIMIT 10000"
```

### "SQL execution error"
```python
# Enable SQL debugging
import logging
logging.getLogger("QueryAgent_Ollama_Enhanced").setLevel(logging.DEBUG)

# Check generated SQL
result = agent.answer_question_with_context("your question")
print("Generated SQL:", result.get("sql_query"))
```

---

## Project Structure

```
Chat-with-DB/
├── app_gradio_enhanced.py      # 🖥️ Web UI entry point
├── QueryAgent_Ollama_Enhanced.py # 🧠 Core RAG engine
├── conversation_manager.py     # 💬 State management
├── dataframe_factory.py        # 📊 Data processing
├── requirements.txt            # 📦 Dependencies
│
├── chroma_db_768dim/           # 🗄️ Vector database
│   ├── chroma.sqlite3
│   └── [collection folders]/
│
├── conversations/              # 💾 Saved chats (JSON)
│   └── *.json
│
├── PRE/                        # 🛠️ Setup utilities
│   ├── analyze_existing_db.py  # Create vector DB
│   ├── csv_to_db.py            # Import CSV
│   └── excel_to_db.py          # Import Excel
│
├── TEST/                       # 🧪 Test files
│
└── Documentation/
    ├── COMPREHENSIVE_RAG_DOCUMENTATION.md
    ├── TECHNICAL_REFERENCE.md
    ├── VISUAL_ARCHITECTURE_GUIDE.md
    └── DEVELOPER_QUICKSTART.md (this file)
```

---

## Next Steps

1. **Read the comprehensive docs**: [COMPREHENSIVE_RAG_DOCUMENTATION.md](COMPREHENSIVE_RAG_DOCUMENTATION.md)
2. **Explore the visual guides**: [VISUAL_ARCHITECTURE_GUIDE.md](VISUAL_ARCHITECTURE_GUIDE.md)
3. **Deep dive into functions**: [TECHNICAL_REFERENCE.md](TECHNICAL_REFERENCE.md)

---

*Quick Start Guide Version: 1.0*
