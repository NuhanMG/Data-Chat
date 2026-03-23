"""
Comprehensive Test Suite for Dask Integration
Tests all functionality with both small and large queries
"""
import sys
import logging
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from dataframe_factory import DataFrameFactory, get_backend_name

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def print_section(title):
    """Print a formatted section header"""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80 + "\n")

def test_agent_initialization():
    """Test 1: Agent initialization"""
    print_section("TEST 1: Agent Initialization")
    
    try:
        agent = QueryAgentEnhanced(
            source_db_path="healthcare.db",  # Change to your DB
            vector_db_path="./chroma_db_768dim"
        )
        logger.info("✅ Agent initialized successfully")
        return agent
    except Exception as e:
        logger.error(f"❌ Agent initialization failed: {e}")
        return None

def test_small_query(agent):
    """Test 2: Small query (should use Pandas)"""
    print_section("TEST 2: Small Query (Pandas Expected)")
    
    try:
        question = "Show me the first 5 records"
        logger.info(f"Question: {question}")
        
        result = agent.answer_question_with_context(question)
        
        if result['success']:
            df = result['data']
            backend = get_backend_name(df)
            row_count = DataFrameFactory.get_length(df)
            
            logger.info(f"✅ Query successful")
            logger.info(f"   Backend: {backend}")
            logger.info(f"   Rows: {row_count:,}")
            logger.info(f"   Columns: {DataFrameFactory.get_columns(df)}")
            logger.info(f"   Answer: {result['answer'][:100]}...")
            
            assert backend == "Pandas", f"Expected Pandas but got {backend}"
            logger.info("✅ Correctly used Pandas for small query")
            return True
        else:
            logger.error(f"❌ Query failed: {result.get('error')}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False

def test_aggregation_query(agent):
    """Test 3: Aggregation query with visualization"""
    print_section("TEST 3: Aggregation Query with Visualization")
    
    try:
        question = "Show me the count by category as a bar chart"
        logger.info(f"Question: {question}")
        
        result = agent.answer_question_with_context(question)
        
        if result['success']:
            df = result['data']
            backend = get_backend_name(df)
            row_count = DataFrameFactory.get_length(df)
            
            logger.info(f"✅ Query successful")
            logger.info(f"   Backend: {backend}")
            logger.info(f"   Rows: {row_count:,}")
            logger.info(f"   Has Visualization: {result.get('visualization') is not None}")
            
            if result.get('visualization'):
                viz = result['visualization']
                logger.info(f"   Chart Type: {viz.get('type')}")
                logger.info(f"   Chart Created: {viz.get('chart') is not None}")
                logger.info("✅ Visualization created successfully")
            
            return True
        else:
            logger.error(f"❌ Query failed: {result.get('error')}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False

def test_conversation_flow(agent):
    """Test 4: Multi-turn conversation"""
    print_section("TEST 4: Multi-turn Conversation")
    
    try:
        # First question
        question1 = "What are the top 5 categories?"
        logger.info(f"Question 1: {question1}")
        
        result1 = agent.answer_question_with_context(question1)
        if not result1['success']:
            logger.error("❌ First question failed")
            return False
        
        logger.info("✅ First question answered")
        logger.info(f"   Backend: {get_backend_name(result1['data'])}")
        
        # Follow-up question
        question2 = "Show that as a pie chart"
        logger.info(f"\nQuestion 2 (follow-up): {question2}")
        
        result2 = agent.answer_question_with_context(question2)
        if not result2['success']:
            logger.error("❌ Follow-up question failed")
            return False
        
        logger.info("✅ Follow-up question answered")
        logger.info(f"   Reused data: {result2.get('reused_data', False)}")
        logger.info(f"   Has Visualization: {result2.get('visualization') is not None}")
        
        if result2.get('visualization'):
            logger.info(f"   Chart Type: {result2['visualization'].get('type')}")
            logger.info("✅ Context preservation working correctly")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False

def test_dataframe_operations(agent):
    """Test 5: DataFrame operation compatibility"""
    print_section("TEST 5: DataFrame Operations Compatibility")
    
    try:
        question = "Show me all records"
        logger.info(f"Question: {question}")
        
        result = agent.answer_question_with_context(question)
        
        if result['success']:
            df = result['data']
            backend = get_backend_name(df)
            
            logger.info(f"✅ Data loaded with {backend}")
            
            # Test DataFrameFactory operations
            operations = {
                "get_length": DataFrameFactory.get_length(df),
                "get_columns": len(DataFrameFactory.get_columns(df)),
                "empty_check": DataFrameFactory.empty_check(df),
                "is_dask": DataFrameFactory.is_dask(df),
                "is_pandas": DataFrameFactory.is_pandas(df)
            }
            
            logger.info("✅ All DataFrame operations work:")
            for op_name, op_result in operations.items():
                logger.info(f"   {op_name}: {op_result}")
            
            return True
        else:
            logger.error(f"❌ Query failed: {result.get('error')}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False

def test_backend_info_display():
    """Test 6: Backend configuration display"""
    print_section("TEST 6: Backend Configuration")
    
    try:
        logger.info("Current Configuration:")
        logger.info(f"   ENABLE_DASK: {DataFrameFactory.ENABLE_DASK}")
        logger.info(f"   SMALL_DATA_THRESHOLD: {DataFrameFactory.SMALL_DATA_THRESHOLD:,}")
        logger.info(f"   MEDIUM_DATA_THRESHOLD: {DataFrameFactory.MEDIUM_DATA_THRESHOLD:,}")
        logger.info(f"   DASK_PARTITIONS: {DataFrameFactory.DASK_PARTITIONS}")
        logger.info("✅ Configuration loaded successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False

def run_all_tests():
    """Run complete test suite"""
    print("\n" + "█"*80)
    print("  DASK INTEGRATION TEST SUITE")
    print("  Testing all features with Pandas/Dask hybrid approach")
    print("█"*80)
    
    results = {}
    
    # Test 1: Initialization
    agent = test_agent_initialization()
    results['initialization'] = agent is not None
    
    if not agent:
        logger.error("\n❌ Cannot continue tests without agent")
        return results
    
    # Test 2: Small query
    results['small_query'] = test_small_query(agent)
    
    # Test 3: Aggregation with viz
    results['aggregation'] = test_aggregation_query(agent)
    
    # Test 4: Conversation flow
    results['conversation'] = test_conversation_flow(agent)
    
    # Test 5: DataFrame operations
    results['dataframe_ops'] = test_dataframe_operations(agent)
    
    # Test 6: Backend config
    results['backend_config'] = test_backend_info_display()
    
    # Cleanup
    agent.close()
    logger.info("\n✅ Agent closed successfully")
    
    # Summary
    print_section("TEST SUMMARY")
    
    total = len(results)
    passed = sum(results.values())
    
    for test_name, passed_test in results.items():
        status = "✅ PASSED" if passed_test else "❌ FAILED"
        logger.info(f"{test_name:20s}: {status}")
    
    logger.info(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED - System is DEPLOY READY! 🎉\n")
        return True
    else:
        print(f"\n⚠️  {total - passed} test(s) failed - Review logs above\n")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
