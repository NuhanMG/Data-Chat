"""Test the demo question to verify fixes work"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced

def test_demo_question():
    print("=" * 80)
    print("TESTING DEMO QUESTION")
    print("=" * 80)
    
    question = "Using suitable graph, show the female count who has insurance and with or without diabetic. Take with or without diabetics as columns."
    
    print(f"\nQuestion: {question}\n")
    print("-" * 80)
    
    try:
        agent = QueryAgentEnhanced(
            source_db_path="analysis.db",
            vector_db_path="./chroma_db_768dim",
            llm_model="qwen2.5:7b",
            embedding_model="nomic-embed-text"
        )
        
        result = agent.answer_question_with_context(question)
        
        print(f"\n{'=' * 80}")
        print("RESULTS")
        print("=" * 80)
        
        print(f"Success: {result['success']}")
        
        if result.get('sql_query'):
            print(f"\nSQL Query:")
            print(result['sql_query'])
        
        if result.get('data') is not None:
            print(f"\nData shape: {result['data'].shape}")
            print(f"\nData:")
            print(result['data'].to_string())
        
        if result.get('visualization'):
            print(f"\nVisualization:")
            print(f"  Type: {result['visualization'].get('type')}")
            print(f"  Rationale: {result['visualization'].get('rationale')}")
        
        if result.get('answer'):
            print(f"\nAnswer (truncated):")
            print(result['answer'][:500])
        
        if result.get('error'):
            print(f"\nError: {result['error']}")
        
        agent.close()
        
        print("\n" + "=" * 80)
        print("TEST COMPLETE")
        print("=" * 80)
        
        return result['success']
        
    except Exception as e:
        print(f"\nTEST FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_demo_question()
    sys.exit(0 if success else 1)
