# ==============================================================================
# AI Business Query Assistant - BULLETPROOF VERSION (No Timeouts)
# ==============================================================================

import os
import streamlit as st
from sqlalchemy import create_engine, text
from langchain.prompts import PromptTemplate
import pandas as pd
from datetime import datetime
import logging
from groq import Groq
from urllib.parse import quote_plus
import warnings
import time
import threading

# Suppress warnings
warnings.filterwarnings("ignore", category=FutureWarning, module="torch")
warnings.filterwarnings("ignore", category=UserWarning, module="langchain")
warnings.filterwarnings("ignore", category=UserWarning, module="pandas")

# --- CONFIGURATION ---
DB_USER = "root"
DB_PASSWORD = "Sharad@12345"
DB_HOST = "127.0.0.1"
DB_PORT = "3306"
DB_NAME = "qad_db"

encoded_password = quote_plus(DB_PASSWORD)
DB_URI = f"mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

GROQ_API_KEY = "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"
GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"  

KNOWLEDGE_BASE_PATH = "./data_dictionary"
VECTOR_STORE_PATH = "./chroma_db"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==============================================================================
# BULLETPROOF LOADING - GUARANTEED NO TIMEOUTS
# ==============================================================================

def initialize_session_state():
    """Initialize session state"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "query_history" not in st.session_state:
        st.session_state.query_history = []
    if "app_ready" not in st.session_state:
        st.session_state.app_ready = False
    if "loading_in_progress" not in st.session_state:
        st.session_state.loading_in_progress = False

@st.cache_resource(show_spinner=False)
def load_groq_client():
    """Load Groq client - instant"""
    try:
        client = Groq(api_key=GROQ_API_KEY)
        test_response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=5
        )
        logger.info("Groq client loaded successfully")
        return client
    except Exception as e:
        logger.error(f"Groq connection error: {e}")
        return None

@st.cache_resource(show_spinner=False)
def test_database_connection():
    """Test database connection - instant"""
    try:
        import pymysql
        connection = pymysql.connect(
            host=DB_HOST,
            port=int(DB_PORT),
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=10
        )
        
        with connection.cursor() as cursor:
            cursor.execute("SELECT DATABASE(), VERSION(), USER()")
            db_info = cursor.fetchone()
            cursor.execute("SHOW TABLES")
            tables = [table[0] for table in cursor.fetchall()]
        
        connection.close()
        
        st.session_state.db_info = {
            'database': db_info[0],
            'version': db_info[1][:30] + "...",
            'user': db_info[2],
            'tables': tables
        }
        
        logger.info("Database connection tested successfully")
        return True
        
    except Exception as e:
        logger.error(f"Database error: {e}")
        return False

# CRITICAL: Load models in background thread to prevent timeout
class BackgroundModelLoader:
    def __init__(self):
        self.embedding_function = None
        self.vector_store = None
        self.loading_complete = False
        self.loading_error = None
        
    def load_models_background(self):
        """Load models in background thread"""
        try:
            # Import in thread to avoid blocking main thread
            try:
                from langchain_huggingface import HuggingFaceEmbeddings
            except ImportError:
                from langchain_community.embeddings import SentenceTransformerEmbeddings as HuggingFaceEmbeddings
            
            start_time = time.time()
            
            # Load embeddings
            self.embedding_function = HuggingFaceEmbeddings(
                model_name=EMBEDDING_MODEL,
                cache_folder=os.path.expanduser("~/.cache/huggingface/transformers")
            )
            
            load_time = time.time() - start_time
            logger.info(f"Embeddings model loaded in {load_time:.2f} seconds")
            
            # Load vector store
            try:
                try:
                    from langchain_chroma import Chroma
                except ImportError:
                    from langchain_community.vectorstores import Chroma
                
                if os.path.exists(VECTOR_STORE_PATH):
                    self.vector_store = Chroma(
                        persist_directory=VECTOR_STORE_PATH, 
                        embedding_function=self.embedding_function
                    )
                    logger.info("Vector store loaded successfully")
            except Exception as e:
                logger.warning(f"Vector store loading warning: {e}")
                # Continue without vector store
            
            self.loading_complete = True
            
        except Exception as e:
            self.loading_error = str(e)
            logger.error(f"Background loading error: {e}")

# Global model loader
if 'model_loader' not in st.session_state:
    st.session_state.model_loader = BackgroundModelLoader()

def start_background_loading():
    """Start loading models in background"""
    if not st.session_state.loading_in_progress:
        st.session_state.loading_in_progress = True
        
        # Start background thread
        thread = threading.Thread(
            target=st.session_state.model_loader.load_models_background,
            daemon=True
        )
        thread.start()

def check_loading_progress():
    """Check if background loading is complete"""
    loader = st.session_state.model_loader
    
    if loader.loading_complete:
        # Models loaded successfully
        st.session_state.embedding_function = loader.embedding_function
        st.session_state.vector_store = loader.vector_store
        return True
    elif loader.loading_error:
        # Loading failed
        st.warning(f"⚠️ AI models failed to load: {loader.loading_error}")
        return True  # Continue with basic functionality
    else:
        # Still loading
        return False

def initialize_app():
    """Initialize app components"""
    
    if st.session_state.app_ready:
        return True
    
    # Start with instant components
    success_count = 0
    
    # Component 1: Groq API (instant)
    groq_client = load_groq_client()
    if groq_client:
        st.session_state.groq_client = groq_client
        success_count += 1
    
    # Component 2: Database (instant)
    if test_database_connection():
        success_count += 1
    
    # Component 3 & 4: Start background loading for heavy models
    start_background_loading()
    
    if success_count >= 2:
        st.session_state.app_ready = True
        return True
    else:
        return False

# ==============================================================================
# QUERY EXECUTION
# ==============================================================================

def execute_query_simple(sql_query):
    """Execute SQL query"""
    try:
        import pymysql
        connection = pymysql.connect(
            host=DB_HOST,
            port=int(DB_PORT),
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=30
        )
        
        with connection.cursor() as cursor:
            cursor.execute(sql_query)
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
        
        connection.close()
        return data, None
        
    except Exception as e:
        return None, str(e)

def retrieve_context(query: str, top_k: int = 4):
    """Retrieve context from vector store if available"""
    try:
        if hasattr(st.session_state, 'vector_store') and st.session_state.vector_store:
            retriever = st.session_state.vector_store.as_retriever(search_kwargs={"k": top_k})
            
            if hasattr(retriever, 'invoke'):
                relevant_docs = retriever.invoke(query)
            else:
                relevant_docs = retriever.get_relevant_documents(query)
            
            if relevant_docs:
                context = "\n\n---\n\n".join([doc.page_content for doc in relevant_docs])
                return context
        
        return "Using QAD ERP standard table structure with available tables."
        
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return "Using QAD ERP standard table structure with available tables."

# SQL Generation Prompt
PROMPT_TEMPLATE = """
You are an expert MySQL developer working with a QAD ERP database. Your task is to write a single, executable SQL query to answer the user's question.

**QAD ERP Tables Available:**
- si_mstr: Sales Items Master
- pt_mstr: Parts Master  
- loc_mstr: Location Master
- in_mstr: Inventory Master
- ld_det: Load Details
- po_mstr: Purchase Order Master
- pod_det: Purchase Order Details
- lad_det: Load Address Details
- sct_det: Section Details
- tr_hist: Transaction History

**Rules:**
1. Analyze the user's question carefully
2. Use ONLY the tables and columns from the provided schema
3. Write syntactically correct MySQL queries
4. Include proper JOIN conditions when needed
5. Use appropriate WHERE, ORDER BY, LIMIT clauses
6. If you cannot answer with the available information, respond: "I cannot answer this question with the available information."
7. Wrap the SQL query in triple backticks: ```sql ... ```

**Table Schema & Context:**
{context}

**User Question:**
{question}

**SQL Query:**
"""

def generate_and_execute_query(user_query: str):
    """Generate and execute query"""
    try:
        # 1. Retrieve context (works with or without vector store)
        with st.spinner("🔍 Searching knowledge base..."):
            context = retrieve_context(user_query)

        # 2. Generate SQL using Groq
        with st.spinner("🤖 Generating SQL query..."):
            prompt = PromptTemplate(
                input_variables=["context", "question"],
                template=PROMPT_TEMPLATE,
            )
            full_prompt = prompt.format(context=context, question=user_query)
            
            completion = st.session_state.groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": full_prompt}],
                temperature=0,
                max_tokens=1000
            )
            
            llm_response = completion.choices[0].message.content

        # 3. Extract SQL query
        if "```sql" not in llm_response:
            return "Sorry, I could not generate a valid SQL query. Please try rephrasing.", None, None
        
        try:
            sql_query = llm_response.split("```sql")[1].split("```")[0].strip()
            if not sql_query:
                return "The generated SQL query is empty. Please try rephrasing.", None, None
        except IndexError:
            return "Failed to extract SQL query. Please try again.", None, None

        # 4. Execute query
        with st.spinner("⚡ Executing query on MySQL..."):
            data, error = execute_query_simple(sql_query)
            
            if error:
                return f"Database execution error: {error}\n\nGenerated SQL:\n```sql\n{sql_query}\n```", None, None

        # 5. Generate summary
        with st.spinner("📝 Generating summary..."):
            if not data:
                summary = "The query executed successfully but returned no results."
            else:
                summary_prompt = f"""
                Based on the user's question and the database results, provide a clear, concise summary.
                
                User Question: "{user_query}"
                Number of records: {len(data)}
                Sample Data: {data[:3] if len(data) > 3 else data}
                
                Provide a natural language summary that explains the results in business terms:
                """
                
                summary_completion = st.session_state.groq_client.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=[{"role": "user", "content": summary_prompt}],
                    temperature=0.3,
                    max_tokens=500
                )
                summary = summary_completion.choices[0].message.content

        return summary, data, sql_query

    except Exception as e:
        return f"An error occurred: {str(e)}", None, None

def display_chat_message(role, content, sql_query=None, data=None):
    """Display chat message"""
    with st.chat_message(role):
        if role == "assistant":
            st.markdown(content)
            
            if sql_query:
                with st.expander("🔍 View Generated SQL Query", expanded=False):
                    st.code(sql_query, language="sql")
            
            if data and len(data) > 0:
                with st.expander(f"📊 View Data ({len(data)} records)", expanded=False):
                    df = pd.DataFrame(data)
                    
                    if len(df) > 50:
                        st.warning("Large dataset. Showing first 50 rows.")
                        st.dataframe(df.head(50), use_container_width=True)
                        
                        csv = df.to_csv(index=False)
                        st.download_button(
                            label="📥 Download Full Dataset",
                            data=csv,
                            file_name=f"query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv"
                        )
                    else:
                        st.dataframe(df, use_container_width=True)
        else:
            st.markdown(content)

# ==============================================================================
# MAIN APP
# ==============================================================================

def main():
    st.set_page_config(
        page_title="AI Business Query Assistant", 
        layout="wide",
        initial_sidebar_state="expanded",
        page_icon="🤖"
    )
    
    # Initialize session state
    initialize_session_state()
    
    # Header
    st.title("🤖 AI Business Query Assistant")
    st.markdown("**Ask questions about your QAD ERP data in plain English**")
    
    # Initialize app (instant)
    if not st.session_state.app_ready:
        with st.spinner("🚀 Starting application..."):
            if not initialize_app():
                st.error("❌ Failed to initialize essential components.")
                st.stop()
    
    # Check background loading progress
    models_ready = check_loading_progress()
    
    # Sidebar
    with st.sidebar:
        st.header("🔧 System Status")
        
        # Refresh button
        if st.button("🔄 Refresh All", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.cache_resource.clear()
            st.rerun()
        
        st.markdown("---")
        
        # System status
        if hasattr(st.session_state, 'groq_client'):
            st.success("✅ Groq API")
        else:
            st.error("❌ Groq API")
            
        if hasattr(st.session_state, 'db_info'):
            st.success("✅ MySQL Database")
            st.info(f"""**Database:** {st.session_state.db_info['database']}
**Tables:** {len(st.session_state.db_info['tables'])} found""")
        else:
            st.error("❌ MySQL Database")
        
        # AI Models status
        if hasattr(st.session_state, 'embedding_function'):
            st.success("✅ AI Models (Loaded)")
        elif st.session_state.loading_in_progress and not models_ready:
            st.info("🔄 AI Models (Loading in background...)")
            # Auto-refresh to check progress
            time.sleep(2)
            st.rerun()
        else:
            st.warning("⚠️ AI Models (Basic mode)")
        
        # Knowledge Base status
        if hasattr(st.session_state, 'vector_store') and st.session_state.vector_store:
            st.success("✅ Knowledge Base")
        else:
            st.info("📚 Knowledge Base (Basic SQL mode)")
        
        st.markdown("---")
        
        # Example queries
        st.subheader("💡 Example Questions")
        examples = [
            "Show all inventory items",
            "List all customers", 
            "Display recent transactions",
            "Show purchase orders",
            "Count total parts in system"
        ]
        
        for i, example in enumerate(examples):
            if st.button(f"💬 {example}", key=f"ex_{i}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": example})
                st.rerun()
        
        st.markdown("---")
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

    # Main chat interface
    if st.session_state.app_ready:
        # App is ready! Show normal interface
        
        # Display chat history
        for message in st.session_state.messages:
            display_chat_message(
                message["role"], 
                message["content"],
                message.get("sql_query"),
                message.get("data")
            )
        
        # Chat input
        if prompt := st.chat_input("Ask me anything about your ERP data..."):
            # Add user message
            st.session_state.messages.append({"role": "user", "content": prompt})
            display_chat_message("user", prompt)
            
            # Generate response
            with st.chat_message("assistant"):
                start_time = datetime.now()
                summary, data, sql_query = generate_and_execute_query(prompt)
                execution_time = (datetime.now() - start_time).total_seconds()
                
                st.markdown(summary)
                
                if sql_query:
                    with st.expander("🔍 View Generated SQL Query", expanded=False):
                        st.code(sql_query, language="sql")
                
                if data and len(data) > 0:
                    with st.expander(f"📊 View Data ({len(data)} records)", expanded=False):
                        df = pd.DataFrame(data)
                        st.dataframe(df, use_container_width=True)
                
                st.caption(f"⏱️ Executed in {execution_time:.2f} seconds")
            
            # Add to history
            st.session_state.messages.append({
                "role": "assistant", 
                "content": summary,
                "sql_query": sql_query,
                "data": data
            })

if __name__ == "__main__":
    main()