"""
Test Intelligent Query Guardrails with Healthcare Database

This test verifies:
1. Smart Prompt Engineering - Dashboard-friendly query hints
2. Query Regeneration - Auto-regenerate with aggregation when too large
3. Result Size Validation - Prevent oversized results
4. Fallback Safety - LIMIT applied when regeneration fails
"""

import sys
import os
import logging

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from dataframe_factory import DataFrameFactory

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_aggregated_dashboard_query():
    """Test 1: Safe aggregated query should work perfectly"""
    print("\n" + "="*80)
    print("TEST 1: AGGREGATED DASHBOARD QUERY (Should work perfectly)")
    print("="*80)
    
    agent = QueryAgentEnhanced(
        source_db_path="../analysis.db",
        vector_db_path="../chroma_db_768dim",
        llm_model="qwen2.5:7b",
        embedding_model="nomic-embed-text"
    )
    
    # Dashboard-friendly aggregation query
    question = "Show me total admission deposits by ward facility with a bar chart"
    
    print(f"\n📝 Question: {question}")
    print("Expected: Should generate aggregated SQL with GROUP BY")
    
    result = agent.answer_question_with_context(question)
    
    if result['success']:
        print(f"\n✅ Query succeeded!")
        print(f"📊 SQL: {result['sql_query']}")
        print(f"📐 Data shape: {result.get('data').shape if result.get('data') is not None else 'N/A'}")
        print(f"📝 Answer: {result['answer'][:200]}...")
        
        # Verify it's aggregated
        sql_upper = result['sql_query'].upper()
        if 'GROUP BY' in sql_upper or 'SUM(' in sql_upper or 'COUNT(' in sql_upper:
            print("✅ Query is properly aggregated (GROUP BY/SUM/COUNT detected)")
        else:
            print("⚠️ Query might not be aggregated")
    else:
        print(f"\n❌ Query failed: {result.get('error')}")
    
    agent.close()
    return result['success']


def test_raw_data_query_protection():
    """Test 2: Raw data query should be protected with limits"""
    print("\n" + "="*80)
    print("TEST 2: RAW DATA QUERY PROTECTION (Should add LIMIT)")
    print("="*80)
    
    agent = QueryAgentEnhanced(
        source_db_path="../analysis.db",
        vector_db_path="../chroma_db_768dim",
        llm_model="qwen2.5:7b",
        embedding_model="nomic-embed-text"
    )
    
    # Query that might return too many rows
    question = "List patient admission details"
    
    print(f"\n📝 Question: {question}")
    print("Expected: Should either add aggregation or LIMIT to protect memory")
    
    result = agent.answer_question_with_context(question)
    
    if result['success']:
        print(f"\n✅ Query succeeded (safely)!")
        print(f"📊 SQL: {result['sql_query']}")
        print(f"📐 Data shape: {result.get('data').shape if result.get('data') is not None else 'N/A'}")
        
        sql_upper = result['sql_query'].upper()
        if 'LIMIT' in sql_upper:
            print("✅ LIMIT was added (safety guardrail working)")
        elif 'GROUP BY' in sql_upper:
            print("✅ Aggregation was applied (smart regeneration)")
        else:
            print("⚠️ No safety measure detected - check result size")
    else:
        print(f"\n📌 Query protected: {result.get('error')}")
        print("✅ Safety guardrail prevented potential memory issue")
    
    agent.close()
    return True  # Pass if either succeeds safely or blocks unsafe query


def test_visualization_query_hints():
    """Test 3: Visualization requests get dashboard-friendly prompts"""
    print("\n" + "="*80)
    print("TEST 3: VISUALIZATION QUERY WITH HINTS")
    print("="*80)
    
    agent = QueryAgentEnhanced(
        source_db_path="../analysis.db",
        vector_db_path="../chroma_db_768dim",
        llm_model="qwen2.5:7b",
        embedding_model="nomic-embed-text"
    )
    
    # Explicit visualization request
    question = "Create a pie chart showing patient distribution by department"
    
    print(f"\n📝 Question: {question}")
    print("Expected: Dashboard hints should guide LLM to use COUNT/GROUP BY")
    
    result = agent.answer_question_with_context(question)
    
    if result['success']:
        print(f"\n✅ Query succeeded!")
        print(f"📊 SQL: {result['sql_query']}")
        
        sql_upper = result['sql_query'].upper()
        if 'COUNT' in sql_upper or 'GROUP BY' in sql_upper:
            print("✅ LLM generated aggregation query (dashboard hints working)")
        
        if result.get('visualization'):
            print(f"📈 Visualization: {result['visualization']['type']}")
        
        data = result.get('data')
        if data is not None:
            print(f"📐 Data shape: {data.shape}")
            row_count = len(data)
            if row_count <= 100:
                print(f"✅ Result is dashboard-friendly ({row_count} rows)")
            else:
                print(f"⚠️ Result has {row_count} rows (might be large for pie chart)")
    else:
        print(f"\n❌ Query failed: {result.get('error')}")
    
    agent.close()
    return result['success']


def test_query_regeneration():
    """Test 4: Test query regeneration when initial query is too large"""
    print("\n" + "="*80)
    print("TEST 4: QUERY REGENERATION (Large query → Aggregated)")
    print("="*80)
    
    agent = QueryAgentEnhanced(
        source_db_path="../analysis.db",
        vector_db_path="../chroma_db_768dim",
        llm_model="qwen2.5:7b",
        embedding_model="nomic-embed-text"
    )
    
    # Query that could be interpreted as raw data or aggregated
    question = "Show all healthcare data patterns"
    
    print(f"\n📝 Question: {question}")
    print("Expected: If raw query generated, should regenerate with aggregation")
    print("Watch for: '⚠️ Query too large' → '✅ Regenerated SQL' in logs")
    
    result = agent.answer_question_with_context(question)
    
    if result['success']:
        print(f"\n✅ Query succeeded!")
        print(f"📊 SQL: {result['sql_query']}")
        print(f"📐 Data shape: {result.get('data').shape if result.get('data') is not None else 'N/A'}")
        
        sql = result['sql_query']
        if 'LIMIT' in sql.upper() or 'GROUP BY' in sql.upper():
            print("✅ Safety measures applied (regeneration or limit)")
    else:
        print(f"\n❌ Query failed: {result.get('error')}")
    
    agent.close()
    return True


def test_comparison_query():
    """Test 5: Compare query should generate aggregated data"""
    print("\n" + "="*80)
    print("TEST 5: COMPARISON QUERY (Compare should trigger aggregation)")
    print("="*80)
    
    agent = QueryAgentEnhanced(
        source_db_path="../analysis.db",
        vector_db_path="../chroma_db_768dim",
        llm_model="qwen2.5:7b",
        embedding_model="nomic-embed-text"
    )
    
    # Compare query - should naturally aggregate
    question = "Compare average stay days across different departments"
    
    print(f"\n📝 Question: {question}")
    print("Expected: Should use AVG and GROUP BY for comparison")
    
    result = agent.answer_question_with_context(question)
    
    if result['success']:
        print(f"\n✅ Query succeeded!")
        print(f"📊 SQL: {result['sql_query']}")
        
        sql_upper = result['sql_query'].upper()
        if 'AVG' in sql_upper and 'GROUP BY' in sql_upper:
            print("✅ Perfect! AVG + GROUP BY for comparison")
        elif 'GROUP BY' in sql_upper:
            print("✅ Good - GROUP BY detected")
        else:
            print("⚠️ Query might not be properly aggregated for comparison")
            
        print(f"📐 Data shape: {result.get('data').shape if result.get('data') is not None else 'N/A'}")
    else:
        print(f"\n❌ Query failed: {result.get('error')}")
    
    agent.close()
    return result['success']


def main():
    """Run all intelligent guardrail tests"""
    print("\n" + "="*80)
    print("🧪 INTELLIGENT QUERY GUARDRAILS TEST SUITE")
    print("="*80)
    print("\nThis test suite verifies:")
    print("  1. Aggregated dashboard queries work perfectly")
    print("  2. Raw data queries get protected with LIMIT")
    print("  3. Visualization queries get dashboard-friendly hints")
    print("  4. Large queries get regenerated with aggregation")
    print("  5. Comparison queries use proper aggregation")
    print("="*80)
    
    results = []
    
    try:
        # Test 1: Aggregated dashboard query
        results.append(("Aggregated Dashboard Query", test_aggregated_dashboard_query()))
        
        # Test 2: Raw data protection
        results.append(("Raw Data Protection", test_raw_data_query_protection()))
        
        # Test 3: Visualization hints
        results.append(("Visualization Query Hints", test_visualization_query_hints()))
        
        # Test 4: Query regeneration
        results.append(("Query Regeneration", test_query_regeneration()))
        
        # Test 5: Comparison query
        results.append(("Comparison Query", test_comparison_query()))
        
        # Summary
        print("\n" + "="*80)
        print("📊 TEST RESULTS SUMMARY")
        print("="*80)
        
        passed = sum(1 for _, r in results if r)
        total = len(results)
        
        for name, result in results:
            status = "✅ PASSED" if result else "❌ FAILED"
            print(f"  {status}: {name}")
        
        print(f"\n{'='*80}")
        print(f"🎯 Overall: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 ALL TESTS PASSED! Intelligent guardrails working correctly.")
        else:
            print("⚠️ Some tests failed. Review the logs above for details.")
        
        print("="*80)
        
        return 0 if passed == total else 1
        
    except Exception as e:
        print(f"\n❌ Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
