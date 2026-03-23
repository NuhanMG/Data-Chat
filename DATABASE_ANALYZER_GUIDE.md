# Database Analyzer Guide

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Data Models](#3-data-models)
4. [ExistingDatabaseAnalyzer Class](#4-existingdatabaseanalyzer-class)
5. [Analysis Pipeline](#5-analysis-pipeline)
6. [Embedding Generation](#6-embedding-generation)
7. [Vector Database Storage](#7-vector-database-storage)
8. [LLM Integration](#8-llm-integration)
9. [Command Line Interface](#9-command-line-interface)
10. [Function Reference](#10-function-reference)
11. [Developer Guide](#11-developer-guide)

---

## 1. Overview

### What is This Script?

`analyze_existing_db.py` is a **one-time setup script** that:

1. Connects to an existing SQLite database
2. Analyzes each table's structure and content using LLM
3. Generates semantic embeddings for metadata
4. Stores everything in ChromaDB vector database

This creates the knowledge base that enables the RAG system to understand your database schema.

### When to Run This Script

```mermaid
flowchart LR
    A[New Database] --> B[Run analyze_existing_db.py]
    B --> C[ChromaDB Created]
    C --> D[RAG System Ready]
    
    E[Schema Changed] --> B
    F[New Tables Added] --> B
```

Run this script:
- **Once** when setting up a new database
- **Again** when database schema changes significantly
- **Again** when new tables are added

### Key Technologies

| Component | Technology | Purpose |
|-----------|------------|---------|
| Source DB | SQLite | Database to analyze |
| Vector DB | ChromaDB | Store embeddings |
| LLM | Ollama (qwen2.5:7b) | Generate descriptions |
| Embeddings | nomic-embed-text | 768-dim vectors |
| Framework | LangChain | LLM orchestration |

---

## 2. Architecture

### 2.1 High-Level Flow

```mermaid
flowchart TD
    A[SQLite Database] --> B[ExistingDatabaseAnalyzer]
    
    subgraph "Analysis Phase"
        B --> C[Get Table Names]
        C --> D[For Each Table]
        D --> E[Sample Data]
        E --> F[LLM Analysis]
        F --> G[Generate Embeddings]
    end
    
    subgraph "Storage Phase"
        G --> H[Table Collection]
        G --> I[Column Collection]
    end
    
    H --> J[ChromaDB]
    I --> J
```

### 2.2 Component Diagram

```mermaid
flowchart TB
    subgraph "analyze_existing_db.py"
        EDA[ExistingDatabaseAnalyzer]
        MR[MetadataResponse Model]
        DTR[DataTypeResponse Model]
        PROMPTS[Prompt Templates]
    end
    
    subgraph "External Services"
        OLLAMA[Ollama LLM Server]
        EMB[Embedding API]
    end
    
    subgraph "Data Stores"
        SQLITE[(SQLite Source)]
        CHROMA[(ChromaDB Vector)]
    end
    
    EDA --> SQLITE
    EDA --> OLLAMA
    EDA --> EMB
    EDA --> CHROMA
    EDA --> MR
    EDA --> DTR
    EDA --> PROMPTS
```

### 2.3 File Location

```
Chat-with-DB/
├── PRE/
│   └── analyze_existing_db.py    # This script
├── chroma_db_768dim/             # Output vector database
│   ├── chroma.sqlite3
│   └── [collection folders]/
└── your_database.db              # Input SQLite database
```

---

## 3. Data Models

### 3.1 MetadataResponse Model

Captures table-level analysis from LLM:

```python
class MetadataResponse(BaseModel):
    """Metadata response model for table analysis"""
    
    table_name: str = Field(
        description="Table name"
    )
    
    description: str = Field(
        description="Detailed description of the table content"
    )
    
    suggested_primary_key: str | None = Field(
        default=None,
        description="Suggested primary key"
    )
    
    category: str = Field(
        default="unknown",
        description="Business category"
    )
    
    business_context: str = Field(
        description="Business context"
    )
    
    data_quality_notes: List[str] = Field(
        default_factory=list,
        description="Data quality observations"
    )
```

#### Field Explanations

| Field | Purpose | Example |
|-------|---------|---------|
| `table_name` | Confirms which table is being analyzed | "orders" |
| `description` | What the table contains | "Customer purchase transactions" |
| `suggested_primary_key` | Best candidate for PK | "order_id" |
| `category` | Semantic grouping | "sales", "healthcare", "financial" |
| `business_context` | Business meaning | "Active orders pending fulfillment" |
| `data_quality_notes` | Issues found | ["20% null emails", "Mixed date formats"] |

### 3.2 DataTypeResponse Model

Captures column-level analysis from LLM:

```python
class DataTypeResponse(BaseModel):
    """Data type response model for column analysis"""
    
    sql_type: str = Field(
        description="SQL data type (TEXT, INTEGER, REAL, DATE, BOOLEAN)"
    )
    
    python_type: str = Field(
        description="Python data type"
    )
    
    description: str = Field(
        description="Column description"
    )
    
    business_meaning: str = Field(
        description="Business meaning"
    )
    
    constraints: List[str] = Field(
        default_factory=list,
        description="SQL constraints"
    )
    
    is_nullable: bool = Field(
        default=True,
        description="Can contain NULL"
    )
    
    suggested_index: bool = Field(
        default=False,
        description="Should be indexed"
    )
```

#### Field Explanations

| Field | Purpose | Example |
|-------|---------|---------|
| `sql_type` | For SQL query generation | "INTEGER", "TEXT", "REAL" |
| `python_type` | For chart/data processing | "int", "str", "float" |
| `description` | What the column contains | "Customer email address" |
| `business_meaning` | Business interpretation | "Primary contact for order notifications" |
| `constraints` | SQL rules | ["NOT NULL", "UNIQUE"] |
| `is_nullable` | Null allowed? | True/False |
| `suggested_index` | Performance hint | True for frequently queried columns |

### 3.3 Model Relationship

```mermaid
classDiagram
    class MetadataResponse {
        +str table_name
        +str description
        +str suggested_primary_key
        +str category
        +str business_context
        +List~str~ data_quality_notes
    }
    
    class DataTypeResponse {
        +str sql_type
        +str python_type
        +str description
        +str business_meaning
        +List~str~ constraints
        +bool is_nullable
        +bool suggested_index
    }
    
    class TableAnalysis {
        +str table_name
        +MetadataResponse metadata
        +List~DataTypeResponse~ column_analyses
        +int row_count
    }
    
    TableAnalysis "1" --> "1" MetadataResponse
    TableAnalysis "1" --> "*" DataTypeResponse
```

---

## 4. ExistingDatabaseAnalyzer Class

### 4.1 Constructor

```python
def __init__(
    self,
    source_db_path: str,           # Path to SQLite database
    vector_db_path: str,           # ChromaDB output path (default: "./chroma_db_768dim")
    llm_model: str,                # Ollama model (default: "qwen2.5:7b")
    ollama_base_url: str,          # Ollama server URL (default: "http://localhost:11434")
    temperature: float,            # LLM temperature (default: 0.1)
    embedding_model: str,          # Embedding model (default: "nomic-embed-text")
    chunk_size: int,               # Rows per chunk (default: 10000)
    sample_size: int               # Sample rows for LLM (default: 1000)
)
```

### 4.2 Configuration Parameters

| Parameter | Default | Purpose |
|-----------|---------|---------|
| `source_db_path` | required | SQLite database to analyze |
| `vector_db_path` | `./chroma_db_768dim` | Where to store ChromaDB |
| `llm_model` | `qwen2.5:7b` | LLM for generating descriptions |
| `embedding_model` | `nomic-embed-text` | Model for 768-dim embeddings |
| `temperature` | `0.1` | Low for consistent analysis |
| `chunk_size` | `10000` | Memory management for large tables |
| `sample_size` | `1000` | Rows sampled for LLM analysis |

### 4.3 Initialization Flow

```mermaid
flowchart TD
    A[Constructor Called] --> B[Store Configuration]
    B --> C[Initialize ChatOllama LLM]
    C --> D[Create Pydantic Parsers]
    D --> E[setup_prompts]
    E --> F[setup_vector_database]
    F --> G[Analyzer Ready]
    
    subgraph "setup_prompts"
        E1[Create metadata_prompt]
        E2[Create datatype_prompt]
    end
    
    subgraph "setup_vector_database"
        F1[Create ChromaDB Client]
        F2[Create table_collection]
        F3[Create column_collection]
    end
    
    E --> E1 --> E2
    F --> F1 --> F2 --> F3
```

### 4.4 Key Attributes

| Attribute | Type | Purpose |
|-----------|------|---------|
| `self.llm` | ChatOllama | LLM instance |
| `self.chroma_client` | PersistentClient | ChromaDB connection |
| `self.table_collection` | Collection | Table metadata storage |
| `self.column_collection` | Collection | Column metadata storage |
| `self.metadata_parser` | PydanticOutputParser | Parse table responses |
| `self.datatype_parser` | PydanticOutputParser | Parse column responses |

---

## 5. Analysis Pipeline

### 5.1 Complete Analysis Flow

```mermaid
flowchart TD
    A[analyze_all_tables] --> B[get_table_names]
    B --> C[For Each Table]
    
    C --> D[analyze_table]
    
    subgraph "analyze_table"
        D --> E[Get Row Count via SQL]
        E --> F[Get Column Names via PRAGMA]
        F --> G[Sample Random Rows]
        G --> H[_analyze_table_metadata]
        H --> I[For Each Column]
        I --> J[_analyze_column_efficient]
    end
    
    J --> K[save_analysis]
    
    subgraph "save_analysis"
        K --> L[Create Table Document]
        L --> M[Generate Table Embedding]
        M --> N[Upsert to table_collection]
        N --> O[For Each Column]
        O --> P[Create Column Document]
        P --> Q[Generate Column Embedding]
        Q --> R[Batch Upsert to column_collection]
    end
    
    R --> S[Next Table]
    S --> C
    
    C --> T[print_summary]
```

### 5.2 Table Analysis Process

```python
def analyze_table(self, table_name: str) -> Dict[str, Any]:
    """Analyze a single table using SQL-based statistics"""
    
    conn = sqlite3.connect(self.source_db_path)
    
    # Step 1: Get row count efficiently (no full scan)
    count_query = f"SELECT COUNT(*) as total FROM {table_name}"
    total_rows = pd.read_sql_query(count_query, conn).iloc[0]['total']
    
    # Step 2: Get column names from PRAGMA (instant)
    schema_query = f"PRAGMA table_info({table_name})"
    columns_info = pd.read_sql_query(schema_query, conn)
    column_names = columns_info['name'].tolist()
    
    # Step 3: Get random sample for LLM (not full data)
    sample_query = f"SELECT * FROM {table_name} ORDER BY RANDOM() LIMIT {sample_size}"
    sample_df = pd.read_sql_query(sample_query, conn)
    
    # Step 4: LLM analyzes table metadata
    metadata = self._analyze_table_metadata(table_name, sample_df, total_rows)
    
    # Step 5: Analyze each column using SQL stats
    column_analyses = []
    for col in column_names:
        col_analysis = self._analyze_column_efficient(conn, table_name, col, total_rows)
        column_analyses.append(col_analysis)
    
    conn.close()
    
    return {
        'table_name': table_name,
        'metadata': metadata,
        'column_analyses': column_analyses,
        'row_count': total_rows
    }
```

### 5.3 Efficient Column Analysis

The script uses **SQL-based statistics** instead of loading full data:

```python
def _analyze_column_efficient(self, conn, table_name, column_name, total_rows):
    # Get statistics via SQL (no full data loading)
    stats_query = f"""
    SELECT 
        COUNT(DISTINCT "{column_name}") as unique_count,
        COUNT(*) - COUNT("{column_name}") as null_count,
        COUNT(*) as total_count
    FROM {table_name}
    """
    stats = pd.read_sql_query(stats_query, conn).iloc[0]
    
    # Get sample values for LLM (only 20 distinct values)
    sample_query = f"""
    SELECT DISTINCT "{column_name}" 
    FROM {table_name} 
    WHERE "{column_name}" IS NOT NULL
    ORDER BY RANDOM()
    LIMIT 20
    """
    sample_values = pd.read_sql_query(sample_query, conn)[column_name].tolist()
    
    # LLM analyzes based on sample
    # ...
```

### 5.4 Memory-Efficient Design

```mermaid
flowchart LR
    subgraph "What's NOT Loaded"
        A[Full Table Data]
        B[All Column Values]
    end
    
    subgraph "What IS Loaded"
        C[1000 Sample Rows]
        D[20 Sample Values per Column]
        E[SQL Aggregations]
    end
    
    style A fill:#ffcccc
    style B fill:#ffcccc
    style C fill:#ccffcc
    style D fill:#ccffcc
    style E fill:#ccffcc
```

---

## 6. Embedding Generation

### 6.1 How Embeddings Are Created

```python
def _get_embedding(self, text: str) -> List[float]:
    """Get embedding from Ollama"""
    try:
        response = requests.post(
            f"{self.ollama_base_url}/api/embeddings",
            json={
                "model": self.embedding_model,  # nomic-embed-text
                "prompt": text
            }
        )
        response.raise_for_status()
        return response.json()["embedding"]  # List of 768 floats
    except Exception as e:
        logger.error(f"Failed to get embedding: {e}")
        # Return zero vector as fallback
        return [0.0] * 768
```

### 6.2 Embedding Flow

```mermaid
sequenceDiagram
    participant A as Analyzer
    participant O as Ollama Server
    participant C as ChromaDB
    
    A->>A: Create semantic document
    A->>O: POST /api/embeddings
    Note right of O: model: nomic-embed-text<br/>prompt: document text
    O-->>A: 768-dim vector
    A->>C: Store with embedding
```

### 6.3 What Gets Embedded

#### Table Document Format

```python
table_doc = f"""
Table: {table_name}
Description: {metadata.get('description', '')}
Category: {metadata.get('category', 'unknown')}
Business Context: {metadata.get('business_context', '')}
Primary Key: {metadata.get('suggested_primary_key', 'None')}
Data Quality: {', '.join(metadata.get('data_quality_notes', []))}
Row Count: {analysis.get('row_count', 0)}
Column Count: {len(analysis['column_analyses'])}
"""
```

#### Column Document Format

```python
col_doc = f"""
Table: {table_name}
Column: {col_name}
Type: {col_analysis.get('sql_type', 'TEXT')} ({col_analysis.get('python_type', 'str')})
Description: {col_analysis.get('description', '')}
Business Meaning: {col_analysis.get('business_meaning', '')}
Constraints: {', '.join(col_analysis.get('constraints', []))}
Nullable: {col_analysis.get('is_nullable', True)}
Unique Values: {col_analysis.get('unique_count', 0)}
Null Count: {col_analysis.get('null_count', 0)}
"""
```

---

## 7. Vector Database Storage

### 7.1 ChromaDB Collections

The script creates two collections:

```mermaid
flowchart TB
    subgraph "ChromaDB"
        subgraph "table_metadata Collection"
            T1[table_orders]
            T2[table_customers]
            T3[table_products]
        end
        
        subgraph "column_metadata Collection"
            C1[column_orders_id]
            C2[column_orders_date]
            C3[column_orders_amount]
            C4[column_customers_name]
        end
    end
```

### 7.2 Table Collection Schema

```python
self.table_collection.upsert(
    ids=[f"table_{table_name}"],
    documents=[table_doc],           # Semantic text for search
    embeddings=[table_embedding],    # 768-dim vector
    metadatas=[{
        "table_name": table_name,
        "description": "...",
        "category": "sales",
        "business_context": "...",
        "suggested_primary_key": "order_id",
        "data_quality_notes": "[...]",  # JSON string
        "row_count": 10000,
        "column_count": 15
    }]
)
```

### 7.3 Column Collection Schema

```python
self.column_collection.upsert(
    ids=[f"column_{table_name}_{col_name}"],
    documents=[col_doc],
    embeddings=[col_embedding],
    metadatas=[{
        "table_name": table_name,
        "column_name": col_name,
        "sql_type": "INTEGER",
        "python_type": "int",
        "description": "...",
        "business_meaning": "...",
        "constraints": "[\"NOT NULL\"]",  # JSON string
        "is_nullable": "False",
        "suggested_index": "True",
        "unique_count": 5000,
        "null_count": 0
    }]
)
```

### 7.4 Storage Location

```
chroma_db_768dim/
├── chroma.sqlite3                    # ChromaDB internal storage
├── 713a0b44-97d9-4ac1-af76-eccab1250757/  # table_metadata collection
│   └── [internal files]
└── 74b5e108-e29a-4217-8bf3-9d05a0eb0e8f/  # column_metadata collection
    └── [internal files]
```

---

## 8. LLM Integration

### 8.1 Prompt Templates

#### Table Metadata Prompt

```python
self.metadata_prompt = PromptTemplate(
    input_variables=["table_name", "columns", "sample_data", "row_count"],
    partial_variables={"format_instructions": self.metadata_parser.get_format_instructions()},
    template="""Analyze this database table and provide metadata:

Table Name: {table_name}
Total Rows: {row_count}
Columns: {columns}
Sample Data (first 5 rows):
{sample_data}

Determine:
1. Detailed business description and purpose
2. Suggested primary key column (if any)
3. Data category (sales, financial, educational, healthcare, etc.)
4. Business context
5. Any data quality observations

{format_instructions}"""
)
```

#### Column Data Type Prompt

```python
self.datatype_prompt = PromptTemplate(
    input_variables=["table_name", "column_name", "sample_values", 
                     "unique_count", "null_count", "total_rows"],
    partial_variables={"format_instructions": self.datatype_parser.get_format_instructions()},
    template="""Analyze this column and determine its data type and business meaning:

Table: {table_name}
Column Name: {column_name}
Sample Values: {sample_values}
Unique Values: {unique_count} out of {total_rows} rows
Null Count: {null_count}

Determine the optimal:
1. SQL data type (TEXT, INTEGER, REAL, DATE, BOOLEAN)
2. Python type equivalent
3. Description of what this column contains
4. Business meaning
5. Constraints (UNIQUE, NOT NULL, etc.)
6. Whether it should be indexed

{format_instructions}"""
)
```

### 8.2 LLM Analysis Flow

```mermaid
sequenceDiagram
    participant A as Analyzer
    participant P as Prompt Template
    participant L as Ollama LLM
    participant PA as Pydantic Parser
    
    A->>P: Inject variables
    P->>L: Formatted prompt
    L-->>A: Raw text response
    A->>PA: Parse response
    
    alt Parsing succeeds
        PA-->>A: MetadataResponse/DataTypeResponse
    else Parsing fails
        A->>A: Try JSON extraction
        alt JSON found
            A-->>A: Parsed dict
        else No JSON
            A-->>A: Use fallback data
        end
    end
```

### 8.3 Fallback Parsing

```python
def _parse_with_fallback(self, response_text: str, parser, fallback_data: dict = None):
    """Parse LLM response with fallback"""
    try:
        # Try Pydantic parsing first
        return parser.parse(response_text)
    except Exception as e:
        logger.debug(f"Pydantic parsing failed: {e}")
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                json_str = json_str.replace("'", '"')
                json_str = re.sub(r',\s*}', '}', json_str)
                json_str = re.sub(r',\s*]', ']', json_str)
                return json.loads(json_str)
        except Exception:
            pass
        
        # Return fallback data
        return fallback_data if fallback_data else {"result": response_text, "success": False}
```

### 8.4 Auto Type Detection (Fallback)

```python
def _auto_detect_type(self, column_data: pd.Series) -> Dict:
    """Auto-detect column type as fallback when LLM fails"""
    if pd.api.types.is_integer_dtype(column_data):
        sql_type, python_type = "INTEGER", "int"
    elif pd.api.types.is_float_dtype(column_data):
        sql_type, python_type = "REAL", "float"
    elif pd.api.types.is_datetime64_any_dtype(column_data):
        sql_type, python_type = "DATE", "datetime"
    elif pd.api.types.is_bool_dtype(column_data):
        sql_type, python_type = "BOOLEAN", "bool"
    else:
        sql_type, python_type = "TEXT", "str"
    
    return {
        "sql_type": sql_type,
        "python_type": python_type,
        "description": "Auto-detected column",
        "business_meaning": "Data column",
        "constraints": [],
        "is_nullable": bool(column_data.isna().any()),
        "suggested_index": False
    }
```

---

## 9. Command Line Interface

### 9.1 Basic Usage

```bash
# Analyze a database
python analyze_existing_db.py your_database.db

# Specify output location
python analyze_existing_db.py your_database.db --vector-db ./my_vectors

# Use different models
python analyze_existing_db.py your_database.db --model qwen2.5:14b --embedding-model mxbai-embed-large
```

### 9.2 All Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `source_db` | required | Path to SQLite database |
| `--vector-db` | `./chroma_db_768dim` | Output vector database path |
| `--model` | `qwen2.5:7b` | Ollama LLM model |
| `--embedding-model` | `nomic-embed-text` | Embedding model (768-dim) |
| `--ollama-url` | `http://localhost:11434` | Ollama server URL |
| `--temperature` | `0.1` | LLM temperature |
| `--chunk-size` | `10000` | Rows per chunk |
| `--sample-size` | `1000` | Sample size for LLM |

### 9.3 Example Commands

```bash
# Basic analysis
python analyze_existing_db.py healthcare.db

# Custom vector database location
python analyze_existing_db.py healthcare.db --vector-db ./health_vectors

# Use larger model for better analysis
python analyze_existing_db.py healthcare.db --model qwen2.5:14b

# Use 1024-dim embeddings
python analyze_existing_db.py healthcare.db --embedding-model mxbai-embed-large

# Remote Ollama server
python analyze_existing_db.py healthcare.db --ollama-url http://192.168.1.100:11434

# Large tables with more sampling
python analyze_existing_db.py big_data.db --sample-size 5000
```

### 9.4 Output Example

```
================================================================================
🔍 DATABASE ANALYZER (Vector DB Edition)
================================================================================
Source Database: healthcare.db
Vector Database: ./chroma_db_768dim
LLM Model: qwen2.5:7b
Embedding Model: nomic-embed-text
Ollama URL: http://localhost:11434
================================================================================

📊 Found 3 table(s) to analyze: ['patients', 'diagnoses', 'treatments']

[1/3] Processing: patients
🔍 Analyzing table: patients
   Found 50000 rows and 12 columns
   Analyzing column 1/12: patient_id
   Analyzing column 2/12: name
   ...
💾 Saved analysis for table: patients to vector database
✅ Successfully analyzed and saved: patients

[2/3] Processing: diagnoses
...

🎉 Analysis complete!

================================================================================
📊 ANALYSIS SUMMARY
================================================================================
Tables Analyzed: 3
Total Columns: 28
Vector Database: ./chroma_db_768dim
================================================================================
```

---

## 10. Function Reference

### 10.1 Main Methods

| Method | Purpose | Returns |
|--------|---------|---------|
| `analyze_all_tables()` | Analyze all tables in database | None |
| `analyze_table(table_name)` | Analyze single table | Dict with metadata |
| `save_analysis(analysis)` | Save to vector DB | None |
| `search_tables(query, n)` | Semantic table search | ChromaDB results |
| `search_columns(query, n)` | Semantic column search | ChromaDB results |

### 10.2 Internal Methods

| Method | Purpose |
|--------|---------|
| `get_table_names()` | List all tables in source DB |
| `_analyze_table_metadata()` | LLM analysis of table |
| `_analyze_column_efficient()` | SQL-based column analysis |
| `_get_embedding()` | Generate embedding vector |
| `_parse_with_fallback()` | Robust LLM response parsing |
| `_auto_detect_type()` | Fallback type detection |
| `setup_prompts()` | Initialize prompt templates |
| `setup_vector_database()` | Initialize ChromaDB |

### 10.3 Search Functions

```python
# Search tables by semantic query
results = analyzer.search_tables("customer information", n_results=3)

# Search columns by semantic query
results = analyzer.search_columns("total sales amount", n_results=5)
```

---

## 11. Developer Guide

### 11.1 Adding New Metadata Fields

1. **Update Pydantic model**:
```python
class MetadataResponse(BaseModel):
    # ... existing fields
    new_field: str = Field(description="New field description")
```

2. **Update prompt template**:
```python
template="""...
Determine:
...
6. New field information

{format_instructions}"""
```

3. **Update save_analysis**:
```python
metadatas=[{
    # ... existing
    "new_field": metadata.get('new_field', '')
}]
```

### 11.2 Changing Embedding Dimensions

If using a different embedding model:

```python
# For mxbai-embed-large (1024-dim)
analyzer = ExistingDatabaseAnalyzer(
    source_db_path="db.sqlite",
    vector_db_path="./chroma_db_1024dim",  # New path
    embedding_model="mxbai-embed-large"
)

# Update fallback in _get_embedding:
return [0.0] * 1024  # Instead of 768
```

### 11.3 Re-analyzing Specific Tables

```python
# Analyze only specific tables
analyzer = ExistingDatabaseAnalyzer("db.sqlite")

for table in ["orders", "customers"]:  # Only these tables
    analysis = analyzer.analyze_table(table)
    analyzer.save_analysis(analysis)
```

### 11.4 Debugging Analysis

```python
# Increase logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Analyze single table and inspect
analysis = analyzer.analyze_table("orders")
print(json.dumps(analysis, indent=2))

# Check what's stored
print(f"Tables: {analyzer.table_collection.count()}")
print(f"Columns: {analyzer.column_collection.count()}")

# View stored data
results = analyzer.table_collection.get(include=["documents", "metadatas"])
print(results)
```

### 11.5 Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Empty embeddings | Ollama not running | Start Ollama server |
| Parsing errors | LLM output malformed | Fallback handles this |
| Slow analysis | Large tables | Reduce `sample_size` |
| Memory issues | Too many columns | Process in batches |
| Wrong types | LLM hallucination | `_auto_detect_type` fallback |

### 11.6 Testing the Output

After running the analyzer, verify with:

```python
# Quick verification
import chromadb
client = chromadb.PersistentClient(path="./chroma_db_768dim")

table_col = client.get_collection("table_metadata")
column_col = client.get_collection("column_metadata")

print(f"Tables indexed: {table_col.count()}")
print(f"Columns indexed: {column_col.count()}")

# Test search
results = table_col.query(
    query_texts=["sales data"],
    n_results=3
)
print(results)
```

---

## Summary

The Database Analyzer script provides:

1. **One-Time Setup**: Run once to create the vector database
2. **Memory Efficient**: Uses SQL aggregations, not full data loads
3. **LLM-Powered**: Rich semantic descriptions via Ollama
4. **Robust Fallbacks**: Auto-detection when LLM fails
5. **Searchable Output**: ChromaDB enables semantic search

This creates the foundation for the RAG system's database understanding.
