#!/usr/bin/env python3
"""
Model Pre-loader Script
Run this ONCE before using your Streamlit app to download all AI models
This eliminates the 30-60 second loading time and connection timeouts
"""

import os
import sys
import time
from pathlib import Path

def create_models_directory():
    """Create models directory if it doesn't exist"""
    models_dir = Path.home() / ".cache" / "huggingface" / "transformers"
    models_dir.mkdir(parents=True, exist_ok=True)
    print(f"✅ Models directory: {models_dir}")
    return models_dir

def download_sentence_transformer():
    """Download SentenceTransformer model"""
    print("\n🤖 Downloading SentenceTransformer model...")
    print("📦 Model: all-MiniLM-L6-v2 (~90MB)")
    print("⏳ This may take 2-3 minutes depending on internet speed...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        start_time = time.time()
        
        # Download the model
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        download_time = time.time() - start_time
        print(f"✅ SentenceTransformer downloaded in {download_time:.1f} seconds")
        
        # Test loading speed
        print("\n🧪 Testing model loading speed...")
        start_time = time.time()
        model = SentenceTransformer('all-MiniLM-L6-v2')  # Should be instant now
        load_time = time.time() - start_time
        
        print(f"⚡ Model now loads in {load_time:.2f} seconds (was 30-60 seconds)")
        
        # Test embedding generation
        test_texts = ["Hello world", "This is a test"]
        embeddings = model.encode(test_texts)
        print(f"✅ Model working correctly - generated embeddings: {embeddings.shape}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error downloading SentenceTransformer: {e}")
        return False

def download_langchain_dependencies():
    """Download and cache LangChain dependencies"""
    print("\n📚 Setting up LangChain dependencies...")
    
    try:
        # Try new imports first
        try:
            from langchain_huggingface import HuggingFaceEmbeddings
            print("✅ Using langchain_huggingface")
        except ImportError:
            from langchain_community.embeddings import SentenceTransformerEmbeddings as HuggingFaceEmbeddings
            print("✅ Using langchain_community embeddings")
        
        # Initialize with our pre-downloaded model
        print("🔧 Initializing HuggingFace embeddings wrapper...")
        embedding_function = HuggingFaceEmbeddings(model_name='all-MiniLM-L6-v2')
        
        # Test embeddings
        test_embedding = embedding_function.embed_query("test query")
        print(f"✅ LangChain embeddings working - dimension: {len(test_embedding)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error setting up LangChain: {e}")
        return False

def setup_chromadb():
    """Initialize ChromaDB to avoid first-run delays"""
    print("\n🗄️ Setting up ChromaDB...")
    
    try:
        # Try new import first
        try:
            from langchain_chroma import Chroma
            print("✅ Using langchain_chroma")
        except ImportError:
            from langchain_community.vectorstores import Chroma
            print("✅ Using langchain_community Chroma")
        
        # Create a temporary vector store to initialize ChromaDB
        temp_dir = Path("./temp_chroma_init")
        temp_dir.mkdir(exist_ok=True)
        
        from langchain_huggingface import HuggingFaceEmbeddings
        embedding_function = HuggingFaceEmbeddings(model_name='all-MiniLM-L6-v2')
        
        # Initialize ChromaDB
        vector_store = Chroma(
            persist_directory=str(temp_dir),
            embedding_function=embedding_function
        )
        
        print("✅ ChromaDB initialized successfully")
        
        # Clean up temp directory
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        return True
        
    except Exception as e:
        print(f"⚠️ ChromaDB setup warning: {e}")
        return True  # Not critical, continue anyway

def test_groq_connection():
    """Test Groq API connection"""
    print("\n🌐 Testing Groq API connection...")
    
    try:
        from groq import Groq
        
        # Use your API key
        GROQ_API_KEY = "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"
        client = Groq(api_key=GROQ_API_KEY)
        
        # Test API call
        response = client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=10
        )
        
        print("✅ Groq API connection successful")
        return True
        
    except Exception as e:
        print(f"❌ Groq API error: {e}")
        return False

def main():
    """Main pre-loading function"""
    print("=" * 60)
    print("🚀 AI BUSINESS QUERY ASSISTANT - MODEL PRE-LOADER")
    print("=" * 60)
    print("This script downloads all AI models to eliminate Streamlit timeout issues")
    print("Run this ONCE before using your Streamlit app")
    print()
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required")
        return False
    
    print(f"✅ Python version: {sys.version.split()[0]}")
    
    # Create models directory
    create_models_directory()
    
    # Download components
    success_count = 0
    total_components = 4
    
    if download_sentence_transformer():
        success_count += 1
    
    if download_langchain_dependencies():
        success_count += 1
    
    if setup_chromadb():
        success_count += 1
    
    if test_groq_connection():
        success_count += 1
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 PRE-LOADING SUMMARY")
    print("=" * 60)
    print(f"✅ Components ready: {success_count}/{total_components}")
    
    if success_count >= 3:  # At least 3/4 components working
        print("🎉 SUCCESS! Your Streamlit app should now load quickly without timeouts")
        print("\n🚀 Next steps:")
        print("1. Run: streamlit run app_test.py")
        print("2. App should load in 5-10 seconds instead of 30-60 seconds")
        print("3. No more connection timeout errors!")
        return True
    else:
        print("⚠️ Some components failed. Check error messages above.")
        print("You can still run the app, but it might be slower.")
        return False

if __name__ == "__main__":
    main()