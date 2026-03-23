"""
Domain Configuration for RAG System

This module provides:
1. Custom term mappings (business terms → column names)
2. Synonym handling (alternative ways to refer to data)
3. Value mappings (e.g., "diabetic" → "health_conditions = 'Diabetes'")
4. Auto-detection of common patterns from column names
"""

import re
import sqlite3
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class TermMapping:
    """Represents a mapping from business term to database column/filter"""
    term: str                          # Business term (e.g., "patient", "diabetic")
    target_column: Optional[str]       # Target column name (e.g., "patientid")
    filter_value: Optional[str]        # Optional filter value (e.g., "Diabetes")
    synonyms: List[str] = field(default_factory=list)  # Alternative terms


@dataclass
class DomainConfig:
    """Configuration for domain-specific term mappings"""
    
    # Term → Column mappings
    term_to_column: Dict[str, str] = field(default_factory=dict)
    
    # Term → Filter value mappings (for condition-based terms)
    term_to_filter: Dict[str, Tuple[str, str]] = field(default_factory=dict)
    
    # Synonym groups
    synonyms: Dict[str, List[str]] = field(default_factory=dict)
    
    # Detected date columns
    date_columns: List[str] = field(default_factory=list)
    
    # Table relationships (foreign keys)
    relationships: Dict[str, Dict[str, str]] = field(default_factory=dict)


class DomainConfigManager:
    """Manages domain-specific configurations for the RAG system"""
    
    # Common patterns to auto-detect
    COMMON_PATTERNS = {
        # Singular → column patterns
        'patient': ['patientid', 'patient_id', 'patient_code', 'patient_no'],
        'doctor': ['doctor_name', 'doctorid', 'doctor_id', 'physician'],
        'department': ['department', 'dept', 'department_name', 'ward'],
        'age': ['age', 'age_group', 'patient_age', 'age_range'],
        'gender': ['gender', 'sex', 'patient_gender'],
        'date': ['date', 'admission_date', 'discharge_date', 'created_at', 'updated_at'],
        
        # Common condition terms
        'diabetic': {'column': 'health_conditions', 'value': 'Diabetes'},
        'heart': {'column': 'health_conditions', 'value': 'Heart disease'},
        'insured': {'column': 'insurance', 'value': 'Yes'},
        'uninsured': {'column': 'insurance', 'value': 'No'},
        'male': {'column': 'gender', 'value': 'Male'},
        'female': {'column': 'gender', 'value': 'Female'},
    }
    
    # Common date column patterns
    DATE_PATTERNS = [
        r'.*date.*', r'.*_at$', r'.*_on$', r'.*_time.*', 
        r'created.*', r'updated.*', r'modified.*',
        r'admission.*', r'discharge.*', r'birth.*', r'dob.*'
    ]
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize with optional database path for auto-detection"""
        self.config = DomainConfig()
        self.db_path = db_path
        
        if db_path:
            self._auto_detect_mappings()
    
    def _auto_detect_mappings(self):
        """Auto-detect term mappings from database schema"""
        if not self.db_path:
            return
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get all tables and columns
            tables = cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            
            all_columns = []
            column_to_table = {}
            
            for (table_name,) in tables:
                cols = cursor.execute(f"PRAGMA table_info('{table_name}')").fetchall()
                for col in cols:
                    col_name = col[1]
                    col_type = col[2] or ""
                    all_columns.append((col_name, col_type, table_name))
                    column_to_table[col_name.lower()] = (col_name, table_name)
            
            # Auto-detect term → column mappings
            for term, patterns in self.COMMON_PATTERNS.items():
                if isinstance(patterns, list):
                    # Simple column mapping
                    for pattern in patterns:
                        if pattern.lower() in column_to_table:
                            actual_col, table = column_to_table[pattern.lower()]
                            self.config.term_to_column[term] = actual_col
                            logger.info(f"Auto-mapped term '{term}' → column '{actual_col}'")
                            break
                elif isinstance(patterns, dict):
                    # Condition-based mapping
                    col_name = patterns.get('column', '').lower()
                    if col_name in column_to_table:
                        actual_col, table = column_to_table[col_name]
                        self.config.term_to_filter[term] = (actual_col, patterns['value'])
                        logger.info(f"Auto-mapped term '{term}' → filter '{actual_col} = {patterns['value']}'")
            
            # Auto-detect date columns
            for col_name, col_type, table_name in all_columns:
                col_lower = col_name.lower()
                
                # Check type first
                if any(dt in col_type.upper() for dt in ['DATE', 'TIME', 'TIMESTAMP']):
                    self.config.date_columns.append(col_name)
                    continue
                
                # Check name patterns
                for pattern in self.DATE_PATTERNS:
                    if re.match(pattern, col_lower, re.IGNORECASE):
                        self.config.date_columns.append(col_name)
                        break
            
            if self.config.date_columns:
                logger.info(f"Auto-detected date columns: {self.config.date_columns}")
            
            # Auto-detect foreign key relationships
            self._detect_relationships(cursor, tables)
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Failed to auto-detect mappings: {e}")
    
    def _detect_relationships(self, cursor, tables):
        """Detect table relationships from foreign keys and naming conventions"""
        table_names = [t[0] for t in tables]
        
        for (table_name,) in tables:
            # Check foreign keys
            try:
                fks = cursor.execute(f"PRAGMA foreign_key_list('{table_name}')").fetchall()
                for fk in fks:
                    ref_table = fk[2]
                    from_col = fk[3]
                    to_col = fk[4]
                    
                    if table_name not in self.config.relationships:
                        self.config.relationships[table_name] = {}
                    
                    self.config.relationships[table_name][from_col] = {
                        'references': ref_table,
                        'column': to_col
                    }
                    logger.info(f"Detected FK: {table_name}.{from_col} → {ref_table}.{to_col}")
            except:
                pass
            
            # Also detect by naming convention (table_id pattern)
            cols = cursor.execute(f"PRAGMA table_info('{table_name}')").fetchall()
            for col in cols:
                col_name = col[1].lower()
                
                # Check for tablename_id or tablenameid patterns
                for other_table in table_names:
                    if other_table.lower() == table_name.lower():
                        continue
                    
                    patterns = [
                        f"{other_table.lower()}_id",
                        f"{other_table.lower()}id",
                        f"fk_{other_table.lower()}",
                    ]
                    
                    if col_name in patterns:
                        if table_name not in self.config.relationships:
                            self.config.relationships[table_name] = {}
                        
                        # Assume references 'id' column in other table
                        self.config.relationships[table_name][col[1]] = {
                            'references': other_table,
                            'column': 'id'
                        }
                        logger.info(f"Detected relationship by naming: {table_name}.{col[1]} → {other_table}.id")
    
    def add_term_mapping(self, term: str, column: str):
        """Add a custom term → column mapping"""
        self.config.term_to_column[term.lower()] = column
    
    def add_filter_mapping(self, term: str, column: str, value: str):
        """Add a term → filter condition mapping"""
        self.config.term_to_filter[term.lower()] = (column, value)
    
    def add_synonym(self, primary_term: str, synonyms: List[str]):
        """Add synonyms for a term"""
        self.config.synonyms[primary_term.lower()] = [s.lower() for s in synonyms]
    
    def expand_question(self, question: str) -> Tuple[str, Dict[str, Any]]:
        """
        Expand business terms in question to include technical hints.
        Returns expanded question and metadata about expansions made.
        """
        q_lower = question.lower()
        expansions = {}
        hints = []
        
        # Check for term → column mappings
        for term, column in self.config.term_to_column.items():
            if term in q_lower:
                expansions[term] = {'type': 'column', 'column': column}
                hints.append(f"'{term}' refers to column '{column}'")
        
        # Check for term → filter mappings
        for term, (column, value) in self.config.term_to_filter.items():
            if term in q_lower:
                expansions[term] = {'type': 'filter', 'column': column, 'value': value}
                hints.append(f"'{term}' means {column} = '{value}'")
        
        # Check synonyms
        for primary, syns in self.config.synonyms.items():
            for syn in syns:
                if syn in q_lower:
                    # Replace synonym with primary term in expansion check
                    if primary in self.config.term_to_column:
                        col = self.config.term_to_column[primary]
                        expansions[syn] = {'type': 'column', 'column': col}
                        hints.append(f"'{syn}' (synonym for '{primary}') refers to column '{col}'")
                    elif primary in self.config.term_to_filter:
                        col, val = self.config.term_to_filter[primary]
                        expansions[syn] = {'type': 'filter', 'column': col, 'value': val}
                        hints.append(f"'{syn}' (synonym for '{primary}') means {col} = '{val}'")
        
        # Build expanded question with hints
        if hints:
            hint_text = "\n\nDOMAIN TERM MAPPINGS:\n" + "\n".join(f"- {h}" for h in hints)
            return question + hint_text, expansions
        
        return question, expansions
    
    def get_relationship_hints(self) -> str:
        """Get JOIN hints based on detected relationships"""
        if not self.config.relationships:
            return ""
        
        hints = ["\n\nTABLE RELATIONSHIPS (use for JOINs):"]
        
        for table, rels in self.config.relationships.items():
            for col, ref in rels.items():
                ref_table = ref['references']
                ref_col = ref['column']
                hints.append(f"- {table}.{col} → {ref_table}.{ref_col}")
                hints.append(f"  JOIN: {table} JOIN {ref_table} ON {table}.{col} = {ref_table}.{ref_col}")
        
        return "\n".join(hints)
    
    def get_date_hints(self) -> str:
        """Get date handling hints for SQL generation"""
        if not self.config.date_columns:
            return ""
        
        hints = ["\n\nDATE/TIME COLUMNS:"]
        hints.append(f"Date columns: {', '.join(self.config.date_columns)}")
        hints.append("""
DATE FUNCTIONS (SQLite):
- DATE('now') - current date
- DATE('now', '-7 days') - 7 days ago
- DATE('now', '-1 month') - 1 month ago
- DATE('now', 'start of month') - first day of current month
- STRFTIME('%Y', date_column) - extract year
- STRFTIME('%m', date_column) - extract month
- STRFTIME('%Y-%m', date_column) - year-month format

RELATIVE DATE PHRASES:
- "last month" → DATE('now', '-1 month')
- "this year" → STRFTIME('%Y', date_column) = STRFTIME('%Y', 'now')
- "last 7 days" → date_column >= DATE('now', '-7 days')
- "yesterday" → DATE(date_column) = DATE('now', '-1 day')
""")
        return "\n".join(hints)
    
    def get_full_context(self) -> str:
        """Get full domain context for SQL generation prompt"""
        parts = []
        
        # Term mappings
        if self.config.term_to_column or self.config.term_to_filter:
            parts.append("\n🔤 DOMAIN TERM MAPPINGS:")
            for term, col in self.config.term_to_column.items():
                parts.append(f"  - '{term}' → column '{col}'")
            for term, (col, val) in self.config.term_to_filter.items():
                parts.append(f"  - '{term}' → filter: {col} = '{val}'")
        
        # Relationships
        rel_hints = self.get_relationship_hints()
        if rel_hints:
            parts.append(rel_hints)
        
        # Date hints
        date_hints = self.get_date_hints()
        if date_hints:
            parts.append(date_hints)
        
        return "\n".join(parts) if parts else ""


# Global instance for convenience
_default_manager: Optional[DomainConfigManager] = None


def get_domain_manager(db_path: Optional[str] = None) -> DomainConfigManager:
    """Get or create the default domain config manager"""
    global _default_manager
    
    if _default_manager is None or db_path:
        _default_manager = DomainConfigManager(db_path)
    
    return _default_manager
