"""
Quick Demo Script for Dask Integration
Shows the system working with automatic Pandas/Dask routing
"""
from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from dataframe_factory import DataFrameFactory, get_backend_name
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

def demo():
    """Run interactive demo"""
    
    print("\n" + "="*80)
    print("  🚀 DASK INTEGRATION DEMO - Chat with Database")
    print("="*80 + "\n")
    
    # Initialize agent
    print("📦 Initializing agent...")
    agent = QueryAgentEnhanced(
        source_db_path="healthcare.db",  # Change to your database
        vector_db_path="./chroma_db_768dim"
    )
    print("✅ Agent ready!\n")
    
    # Demo queries
    demo_queries = [
        {
            "question": "Show me sales variations by year as a line chart",
            "description": "Small aggregation query (Pandas expected)"
        },
        {
            "question": "What are the top 5 categories?",
            "description": "Top N query with ranking"
        },
        {
            "question": "Show that as a bar chart",
            "description": "Re-visualization (should reuse data)"
        }
    ]
    
    for i, query in enumerate(demo_queries, 1):
        print(f"\n{'─'*80}")
        print(f"Demo Query {i}: {query['description']}")
        print(f"{'─'*80}")
        print(f"❓ Question: \"{query['question']}\"")
        print()
        
        result = agent.answer_question_with_context(query['question'])
        
        if result['success']:
            # Show backend used
            if result.get('data') is not None:
                backend = get_backend_name(result['data'])
                row_count = DataFrameFactory.get_length(result['data'])
                print(f"⚙️  Backend: {backend}")
                print(f"📊 Rows: {row_count:,}")
            
            # Show answer
            print(f"\n💬 Answer:")
            print(f"   {result['answer'][:200]}...")
            
            # Show visualization info
            if result.get('visualization'):
                viz = result['visualization']
                print(f"\n📈 Visualization: {viz['type']} chart created")
            
            # Show SQL
            if result.get('sql_query'):
                print(f"\n🔍 SQL: {result['sql_query'][:100]}...")
            
            print("\n✅ Success!")
        else:
            print(f"❌ Error: {result.get('error')}")
    
    # Show configuration
    print(f"\n{'─'*80}")
    print("Configuration:")
    print(f"{'─'*80}")
    print(f"Dask Enabled: {DataFrameFactory.ENABLE_DASK}")
    print(f"Small Data Threshold: {DataFrameFactory.SMALL_DATA_THRESHOLD:,} rows")
    print(f"Medium Data Threshold: {DataFrameFactory.MEDIUM_DATA_THRESHOLD:,} rows")
    print(f"Dask Partitions: {DataFrameFactory.DASK_PARTITIONS}")
    
    # Cleanup
    agent.close()
    
    print("\n" + "="*80)
    print("  ✨ Demo Complete - System Ready for Production!")
    print("="*80 + "\n")

if __name__ == "__main__":
    try:
        demo()
    except KeyboardInterrupt:
        print("\n\n⚠️  Demo interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
