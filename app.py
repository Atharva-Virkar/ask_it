# ==============================================================================
# AI Business Query Assistant - Simple Connection Fix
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

# Suppress specific warnings
warnings.filterwarnings("ignore", category=FutureWarning, module="torch")
warnings.filterwarnings("ignore", category=UserWarning, module="langchain")

# Try to import updated packages, fall back to deprecated ones if needed
try:
    from langchain_chroma import Chroma
    from langchain_huggingface import HuggingFaceEmbeddings
    USING_NEW_LANGCHAIN = True
except ImportError:
    # Fallback to old imports with warning suppression
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from langchain_community.vectorstores import Chroma
        from langchain_community.embeddings import SentenceTransformerEmbeddings as HuggingFaceEmbeddings
    USING_NEW_LANGCHAIN = False

# --- CONFIGURATION ---
DB_USER = "root"
DB_PASSWORD = "Sharad@12345"
DB_HOST = "127.0.0.1"
DB_PORT = "3306"
DB_NAME = "qad_db"

# URL encode the password to handle special characters like @
encoded_password = quote_plus(DB_PASSWORD)
DB_URI = f"mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# --- FREE GROQ API CONFIGURATION ---
GROQ_API_KEY = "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"
GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"  

# --- VECTOR DATABASE CONFIGURATION ---
KNOWLEDGE_BASE_PATH = "./data_dictionary"
VECTOR_STORE_PATH = "./chroma_db"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- LOGGING CONFIGURATION ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==============================================================================
# SESSION STATE INITIALIZATION
# ==============================================================================
def initialize_session_state():
    """Initialize session state variables for chat functionality"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "query_history" not in st.session_state:
        st.session_state.query_history = []

# ==============================================================================
# SIMPLE CONNECTION REFRESH MECHANISM
# ==============================================================================
def refresh_all_connections():
    """Force refresh all cached connections"""
    st.cache_resource.clear()
    st.rerun()

# ==============================================================================
# KNOWLEDGE BASE INGESTION (SIMPLIFIED)
# ==============================================================================
def ingest_knowledge_base():
    """Check for existing knowledge base"""
    if os.path.exists(VECTOR_STORE_PATH):
        st.sidebar.success("✅ Knowledge Base is ready.")
        return

    if not os.path.exists(KNOWLEDGE_BASE_PATH):
        st.sidebar.error(f"❌ Knowledge Base folder `{KNOWLEDGE_BASE_PATH}` not found.")
        st.sidebar.info("Please create your knowledge base with markdown files containing your database schema.")
        return

    st.sidebar.warning("🧠 Building Knowledge Base... (one-time setup)")
    logger.info("Starting knowledge base ingestion...")

    documents_data = []
    file_names = []
    
    for filename in os.listdir(KNOWLEDGE_BASE_PATH):
        if filename.endswith(".md"):
            try:
                file_path = os.path.join(KNOWLEDGE_BASE_PATH, filename)
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if content.strip():
                        documents_data.append(content)
                        file_names.append(filename)
                        logger.info(f"Loaded: {filename}")
            except Exception as e:
                logger.error(f"Error reading {filename}: {e}")
                continue
    
    if not documents_data:
        st.sidebar.error(f"❌ No valid markdown files found in {KNOWLEDGE_BASE_PATH}.")
        return

    try:
        if USING_NEW_LANGCHAIN:
            embedding_function = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
        else:
            embedding_function = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
        
        st.sidebar.info(f"📚 Processing {len(documents_data)} documentation files...")
        
        vector_store = Chroma.from_texts(
            texts=documents_data,
            embedding=embedding_function,
            persist_directory=VECTOR_STORE_PATH,
            metadatas=[{"source": fname} for fname in file_names]
        )
        vector_store.persist()
        st.sidebar.success("✅ Knowledge Base created successfully!")
        logger.info(f"Ingestion complete. Vector store created at {VECTOR_STORE_PATH}")
    except Exception as e:
        st.sidebar.error("❌ Failed to build Knowledge Base.")
        logger.error(f"Error creating vector store: {e}")

# ==============================================================================
# FREE GROQ LLM SETUP
# ==============================================================================
@st.cache_resource
def get_groq_client():
    """Initialize Groq client with free API"""
    try:
        client = Groq(api_key=GROQ_API_KEY)
        # Test the connection
        test_response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=10
        )
        st.sidebar.success("✅ Groq API connection successful!")
        logger.info("Groq client initialized successfully")
        return client
    except Exception as e:
        st.sidebar.error("❌ Groq API connection failed.")
        st.error(f"""
        **Groq Connection Failed**: 
        
        Please check:
        1. API key is correct
        2. Internet connection is working
        3. Groq service is available
        
        Error: {str(e)}
        """)
        logger.error(f"Groq connection error: {e}")
        st.stop()

# ==============================================================================
# SIMPLIFIED DATABASE CONNECTION WITH BETTER TIMEOUT HANDLING
# ==============================================================================
def create_fresh_db_connection():
    """Create a fresh database connection every time"""
    try:
        # Create engine with aggressive timeout settings
        engine = create_engine(
            DB_URI, 
            pool_pre_ping=True,         # CRITICAL: Always validate connections
            pool_recycle=300,           # Recycle connections every 5 minutes
            pool_timeout=20,            # Timeout for getting connection from pool
            max_overflow=0,             # No overflow connections
            pool_size=1,                # Single connection
            connect_args={
                'connect_timeout': 30,
                'read_timeout': 30,
                'write_timeout': 30,
                'autocommit': True,
                'charset': 'utf8mb4'
            }
        )
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            result.fetchone()
        
        return engine
        
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        return None

def execute_query_with_fresh_connection(sql_query):
    """Execute query with fresh connection each time"""
    max_attempts = 3
    
    for attempt in range(max_attempts):
        try:
            # Create fresh connection for each query
            engine = create_fresh_db_connection()
            if not engine:
                raise Exception("Could not create database connection")
            
            # Execute query
            with engine.connect() as connection:
                result = connection.execute(text(sql_query))
                rows = result.fetchall()
                columns = result.keys()
                data = [dict(zip(columns, row)) for row in rows]
                
                # Close engine immediately
                engine.dispose()
                
                logger.info(f"Query executed successfully. Retrieved {len(data)} rows (attempt {attempt + 1})")
                return data, None
                
        except Exception as e:
            error_msg = str(e)
            logger.warning(f"Query attempt {attempt + 1} failed: {error_msg}")
            
            if attempt < max_attempts - 1:
                import time
                time.sleep(1)  # Wait 1 second before retry
                continue
            else:
                return None, f"Database execution failed after {max_attempts} attempts: {error_msg}"
    
    return None, "Maximum retry attempts exceeded"

@st.cache_resource
def get_db_engine():
    """Get database engine with connection info display"""
    try:
        engine = create_fresh_db_connection()
        
        if engine:
            # Test connection and get database info
            with engine.connect() as conn:
                result = conn.execute(text("SELECT DATABASE(), VERSION(), USER()"))
                db_info = result.fetchone()
                
                # Display connection info in sidebar
                st.sidebar.success("✅ MySQL connection successful!")
                st.sidebar.info(f"""
                **Database Info:**
                - Database: {db_info[0]}
                - MySQL Version: {db_info[1][:30]}...
                - User: {db_info[2]}
                - Host: {DB_HOST}:{DB_PORT}
                - Strategy: Fresh connection per query
                """)
                
                # Check for ERP tables
                tables_result = conn.execute(text("SHOW TABLES"))
                tables = [table[0] for table in tables_result.fetchall()]
                
                erp_tables = ['si_mstr', 'pt_mstr', 'loc_mstr', 'in_mstr', 'ld_det', 
                              'po_mstr', 'pod_det', 'lad_det', 'sct_det', 'tr_hist']
                
                found_tables = [table for table in erp_tables if table in tables]
                
                if found_tables:
                    st.sidebar.success(f"✅ Found {len(found_tables)} ERP tables")
                    with st.sidebar.expander("📋 Available Tables"):
                        for table in found_tables:
                            try:
                                count_result = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                                count = count_result.fetchone()[0]
                                st.write(f"• {table}: {count:,} rows")
                            except:
                                st.write(f"• {table}")
                else:
                    st.sidebar.warning("⚠️ No ERP tables found. You may need to load your data first.")
            
            # Dispose immediately after testing
            engine.dispose()
            
            logger.info("Database connection test successful")
            return True  # Return True to indicate DB is available
        else:
            return False
        
    except Exception as e:
        st.sidebar.error("❌ MySQL connection failed.")
        
        # Enhanced error handling
        error_str = str(e)
        if "Can't connect to MySQL server" in error_str:
            st.error("""
            **MySQL Server Not Running**
            
            **Quick Fix:**
            1. Start MySQL service
            2. Verify it's running on port 3306
            3. Click 'Refresh Connections' below
            """)
        elif "Access denied" in error_str:
            st.error(f"""
            **Authentication Failed**
            
            Please verify credentials:
            - Username: {DB_USER}
            - Password: {DB_PASSWORD}
            - Database: {DB_NAME}
            """)
        else:
            st.error(f"**Database Error:** {error_str}")
        
        logger.error(f"Database connection error: {e}")
        return False

def retrieve_context(query: str, top_k: int = 4):
    """Search vector store for relevant context"""
    try:
        if USING_NEW_LANGCHAIN:
            embedding_function = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
        else:
            embedding_function = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
        
        vector_store = Chroma(persist_directory=VECTOR_STORE_PATH, embedding_function=embedding_function)
        
        retriever = vector_store.as_retriever(search_kwargs={"k": top_k})
        
        # Use the new invoke method instead of deprecated get_relevant_documents
        if hasattr(retriever, 'invoke'):
            relevant_docs = retriever.invoke(query)
        else:
            # Fallback for older versions
            relevant_docs = retriever.get_relevant_documents(query)
        
        if not relevant_docs:
            return "No relevant schema information found."
        
        context = "\n\n---\n\n".join([doc.page_content for doc in relevant_docs])
        logger.info(f"Retrieved {len(relevant_docs)} relevant documents")
        return context
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return "Error retrieving schema information."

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

prompt = PromptTemplate(
    input_variables=["context", "question"],
    template=PROMPT_TEMPLATE,
)

def generate_and_execute_query(user_query: str, groq_client):
    """Main RAG pipeline using fresh connections"""
    try:
        # 1. Retrieve context
        with st.spinner("🔍 Searching knowledge base..."):
            context = retrieve_context(user_query)
            if "Error" in context or "No relevant" in context:
                context = "Using QAD ERP standard table structure with available tables."

        # 2. Generate SQL using Groq
        with st.spinner("🤖 Generating SQL query..."):
            full_prompt = prompt.format(context=context, question=user_query)
            
            completion = groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": full_prompt}],
                temperature=0,
                max_tokens=1000
            )
            
            llm_response = completion.choices[0].message.content
            logger.info("SQL query generated successfully")

        # 3. Extract SQL query
        if "```sql" not in llm_response:
            return "Sorry, I could not generate a valid SQL query. Please try rephrasing.", None, None
        
        try:
            sql_query = llm_response.split("```sql")[1].split("```")[0].strip()
            if not sql_query:
                return "The generated SQL query is empty. Please try rephrasing.", None, None
        except IndexError:
            return "Failed to extract SQL query. Please try again.", None, None

        # 4. Execute query using fresh connection
        with st.spinner("⚡ Executing query with fresh MySQL connection..."):
            data, error = execute_query_with_fresh_connection(sql_query)
            
            if error:
                return f"Database execution error: {error}\n\nGenerated SQL:\n```sql\n{sql_query}\n```", None, None

        # 5. Generate summary using Groq
        with st.spinner("📝 Generating summary..."):
            if not data:
                summary = "The query executed successfully but returned no results. This might mean:\n• No data matches your criteria\n• The ERP tables might be empty\n• You may need to load your data first"
            else:
                summary_prompt = f"""
                Based on the user's question and the database results, provide a clear, concise summary.
                
                User Question: "{user_query}"
                Number of records: {len(data)}
                Sample Data: {data[:3] if len(data) > 3 else data}
                
                Provide a natural language summary that explains the results in business terms:
                """
                
                summary_completion = groq_client.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=[{"role": "user", "content": summary_prompt}],
                    temperature=0.3,
                    max_tokens=500
                )
                summary = summary_completion.choices[0].message.content

        return summary, data, sql_query

    except Exception as e:
        error_message = f"An unexpected error occurred: {str(e)}"
        logger.error(error_message)
        return error_message, None, None

# ==============================================================================
# CHAT UI COMPONENTS
# ==============================================================================
def display_chat_message(role, content, sql_query=None, data=None):
    """Display a chat message with proper styling"""
    with st.chat_message(role):
        if role == "assistant":
            # Display the main response
            st.markdown(content)
            
            # Display SQL query if available
            if sql_query:
                with st.expander("🔍 View Generated SQL Query", expanded=False):
                    st.code(sql_query, language="sql")
            
            # Display data if available
            if data and len(data) > 0:
                with st.expander(f"📊 View Data ({len(data)} records)", expanded=False):
                    df = pd.DataFrame(data)
                    
                    if len(df) > 50:
                        st.warning(f"Large dataset. Showing first 50 rows.")
                        st.dataframe(df.head(50), use_container_width=True)
                        
                        # Download button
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

def get_example_queries():
    """Return a list of example queries"""
    return [
        "Show all inventory items",
        "List all customers", 
        "Display recent transactions",
        "Show purchase orders",
        "Count total parts in system",
        "Which items are low in stock?",
        "Show top 10 customers by order value",
        "List all locations",
        "Show inventory by location",
        "Recent sales transactions"
    ]

# ==============================================================================
# MAIN STREAMLIT APP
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
    
    # Show system info
    if USING_NEW_LANGCHAIN:
        st.success("✅ Using updated LangChain packages")
    else:
        st.info("ℹ️ Using legacy LangChain packages (consider upgrading)")
    
    # Sidebar setup
    with st.sidebar:
        st.header("🔧 System Status")
        
        # Add refresh button at the top
        if st.button("🔄 Refresh All Connections", use_container_width=True):
            refresh_all_connections()
        
        st.markdown("---")
        
        # System status checks
        ingest_knowledge_base()
        groq_client = get_groq_client()
        db_available = get_db_engine()
        
        st.markdown("---")
        
        # Configuration info
        st.subheader("ℹ️ Configuration")
        st.info(f"""
        **LLM**: Groq API (FREE)
        **Model**: {GROQ_MODEL.split('/')[-1]}
        **Database**: Fresh Connection MySQL
        **Host**: {DB_HOST}:{DB_PORT}
        **Database**: {DB_NAME}
        **LangChain**: {"Updated" if USING_NEW_LANGCHAIN else "Legacy"}
        **Strategy**: No timeout issues
        """)
        
        st.markdown("---")
        
        # Example queries
        st.subheader("💡 Example Questions")
        example_queries = get_example_queries()
        
        for i, example in enumerate(example_queries[:6]):  # Show first 6 examples
            if st.button(f"💬 {example}", key=f"example_{i}", use_container_width=True):
                # Add to chat
                st.session_state.messages.append({"role": "user", "content": example})
                st.rerun()
        
        # Clear chat button
        st.markdown("---")
        if st.button("🗑️ Clear Chat History", use_container_width=True):
            st.session_state.messages = []
            st.session_state.query_history = []
            st.rerun()
        
        # Help section
        with st.expander("❓ How to Use"):
            st.markdown("""
            **Tips for better results:**
            
            ✅ **Good questions:**
            - "Show me all customers"
            - "List inventory by location"
            - "Recent purchase orders"
            
            ❌ **Avoid:**
            - Very complex multi-step questions
            - Questions about data not in your ERP
            
            **No Timeout Issues:**
            - ✅ Fresh connection per query
            - ✅ No persistent connections
            - ✅ Auto-retry on failures
            - ✅ Use 'Refresh' if issues persist
            """)

    # Main chat interface
    if db_available and groq_client:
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
            # Add user message to chat history
            st.session_state.messages.append({"role": "user", "content": prompt})
            
            # Display user message
            display_chat_message("user", prompt)
            
            # Generate and display assistant response
            with st.chat_message("assistant"):
                start_time = datetime.now()
                
                # Generate response using fresh connections
                summary, data, sql_query = generate_and_execute_query(prompt, groq_client)
                
                execution_time = (datetime.now() - start_time).total_seconds()
                
                # Display response
                st.markdown(summary)
                
                # Display SQL query if available
                if sql_query:
                    with st.expander("🔍 View Generated SQL Query", expanded=False):
                        st.code(sql_query, language="sql")
                
                # Display data if available
                if data and len(data) > 0:
                    with st.expander(f"📊 View Data ({len(data)} records)", expanded=False):
                        df = pd.DataFrame(data)
                        
                        if len(df) > 50:
                            st.warning(f"Large dataset. Showing first 50 rows.")
                            st.dataframe(df.head(50), use_container_width=True)
                            
                            # Download button
                            csv = df.to_csv(index=False)
                            st.download_button(
                                label="📥 Download Full Dataset",
                                data=csv,
                                file_name=f"query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                                mime="text/csv"
                            )
                        else:
                            st.dataframe(df, use_container_width=True)
                
                # Show execution time
                st.caption(f"⏱️ Executed in {execution_time:.2f} seconds | Fresh Connection")
            
            # Add assistant response to chat history
            st.session_state.messages.append({
                "role": "assistant", 
                "content": summary,
                "sql_query": sql_query,
                "data": data
            })
    
    else:
        st.error("❌ System not ready. Please check the sidebar for connection issues.")
        st.info("Make sure MySQL is running and click 'Refresh All Connections'.")

    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666; font-size: 0.8em;'>
        🤖 AI Business Query Assistant | Powered by Groq API + Fresh MySQL Connections | 
        No timeout issues - each query uses a fresh connection
        </div>
        """, 
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()