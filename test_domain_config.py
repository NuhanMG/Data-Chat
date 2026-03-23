"""Test the domain config features"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from domain_config import DomainConfigManager

def test_domain_config():
    print("=" * 80)
    print("TESTING DOMAIN CONFIG")
    print("=" * 80)
    
    # Initialize with the healthcare database
    manager = DomainConfigManager("analysis.db")
    
    print("\n📋 AUTO-DETECTED TERM MAPPINGS:")
    for term, col in manager.config.term_to_column.items():
        print(f"  '{term}' → '{col}'")
    
    print("\n🔧 AUTO-DETECTED FILTER MAPPINGS:")
    for term, (col, val) in manager.config.term_to_filter.items():
        print(f"  '{term}' → {col} = '{val}'")
    
    print("\n📅 AUTO-DETECTED DATE COLUMNS:")
    for col in manager.config.date_columns:
        print(f"  - {col}")
    
    print("\n🔗 AUTO-DETECTED RELATIONSHIPS:")
    for table, rels in manager.config.relationships.items():
        for col, ref in rels.items():
            print(f"  {table}.{col} → {ref['references']}.{ref['column']}")
    
    print("\n" + "=" * 80)
    print("TESTING QUESTION EXPANSION")
    print("=" * 80)
    
    test_questions = [
        "Show me diabetic patients",
        "Count female patients with insurance",
        "How many insured males are there?",
    ]
    
    for q in test_questions:
        expanded, expansions = manager.expand_question(q)
        print(f"\n📝 Original: {q}")
        if expansions:
            print(f"   Expansions: {list(expansions.keys())}")
        else:
            print("   No expansions")
    
    print("\n" + "=" * 80)
    print("FULL DOMAIN CONTEXT")
    print("=" * 80)
    print(manager.get_full_context())
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    test_domain_config()
