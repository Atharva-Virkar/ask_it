# ==============================================================================
# DEBUG VERSION - Find Why App Crashes on Query
# ==============================================================================

import os
import streamlit as st
import pandas as pd
from datetime import datetime
import logging
from groq import Groq
from urllib.parse import quote_plus
import warnings
import traceback
import sys

# Enhanced logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Suppress warnings
warnings.filterwarnings("ignore")

# --- CONFIGURATION ---
DB_USER = "root"
DB_PASSWORD = "Sharad@12345"
DB_HOST = "127.0.0.1"
DB_PORT = "3306"
DB_NAME = "qad_db"

GROQ_API_KEY = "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"
GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

def initialize_session_state():
    """Initialize session state"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "debug_info" not in st.session_state:
        st.session_state.debug_info = []

def log_debug(message):
    """Add debug info to session and log"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    debug_msg = f"[{timestamp}] {message}"
    st.session_state.debug_info.append(debug_msg)
    logger.info(message)
    print(f"DEBUG: {debug_msg}")  # Force print to console

@st.cache_resource
def load_groq_client():
    """Load Groq client with debug"""
    try:
        log_debug("Starting Groq client initialization...")
        client = Groq(api_key=GROQ_API_KEY)
        
        log_debug("Testing Groq connection...")
        test_response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=5
        )
        log_debug("Groq client loaded successfully")
        return client
        
    except Exception as e:
        log_debug(f"Groq error: {str(e)}")
        st.error(f"❌ Groq Error: {e}")
        return None

@st.cache_resource
def test_database_connection():
    """Test database with debug"""
    try:
        log_debug("Testing database connection...")
        import pymysql
        
        connection = pymysql.connect(
            host=DB_HOST,
            port=int(DB_PORT),
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=10
        )
        
        log_debug("Database connected, testing queries...")
        with connection.cursor() as cursor:
            cursor.execute("SELECT DATABASE(), VERSION(), USER()")
            db_info = cursor.fetchone()
            cursor.execute("SHOW TABLES")
            tables = [table[0] for table in cursor.fetchall()]
        
        connection.close()
        
        st.session_state.db_info = {
            'database': db_info[0],
            'version': db_info[1][:30],
            'user': db_info[2],
            'tables': tables
        }
        
        log_debug(f"Database test successful - {len(tables)} tables found")
        return True
        
    except Exception as e:
        log_debug(f"Database error: {str(e)}")
        st.error(f"❌ Database Error: {e}")
        return False

def execute_query_debug(sql_query):
    """Execute query with extensive debugging"""
    try:
        log_debug(f"Starting query execution: {sql_query[:50]}...")
        
        import pymysql
        log_debug("Importing pymysql - OK")
        
        log_debug("Creating database connection...")
        connection = pymysql.connect(
            host=DB_HOST,
            port=int(DB_PORT),
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=30
        )
        log_debug("Database connection created - OK")
        
        log_debug("Executing SQL query...")
        with connection.cursor() as cursor:
            cursor.execute(sql_query)
            log_debug("Query executed, fetching results...")
            
            columns = [desc[0] for desc in cursor.description]
            log_debug(f"Columns: {columns}")
            
            rows = cursor.fetchall()
            log_debug(f"Fetched {len(rows)} rows")
            
            data = [dict(zip(columns, row)) for row in rows]
            log_debug("Data conversion complete")
        
        connection.close()
        log_debug("Connection closed - Query execution complete")
        
        return data, None
        
    except Exception as e:
        error_msg = f"Query execution error: {str(e)}"
        log_debug(error_msg)
        log_debug(f"Traceback: {traceback.format_exc()}")
        return None, error_msg

def generate_and_execute_query_debug(user_query: str):
    """Debug version of query generation and execution"""
    try:
        log_debug(f"Starting query generation for: '{user_query}'")
        
        # Check if Groq client exists
        if not hasattr(st.session_state, 'groq_client') or not st.session_state.groq_client:
            log_debug("No Groq client found!")
            return "Error: Groq client not initialized", None, None
        
        log_debug("Groq client found, generating SQL...")
        
        # Simple prompt for debugging
        simple_prompt = f"""
        You are a MySQL expert. Convert this question to SQL for a QAD ERP database:
        
        Question: {user_query}
        
        Available tables: si_mstr, pt_mstr, loc_mstr, in_mstr, ld_det, po_mstr, pod_det
        
        Return only the SQL query wrapped in ```sql ... ``` tags.
        """
        
        log_debug("Sending request to Groq...")
        completion = st.session_state.groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": simple_prompt}],
            temperature=0,
            max_tokens=500
        )
        
        llm_response = completion.choices[0].message.content.strip()
        log_debug(f"Groq response received: {llm_response[:100]}...")
        
        # Extract SQL
        if "```sql" not in llm_response:
            log_debug("No SQL block found in response")
            return "Could not generate SQL query", None, None
        
        try:
            sql_query = llm_response.split("```sql")[1].split("```")[0].strip()
            log_debug(f"Extracted SQL: {sql_query}")
        except Exception as e:
            log_debug(f"SQL extraction error: {e}")
            return "Failed to extract SQL query", None, None
        
        if not sql_query:
            log_debug("Empty SQL query extracted")
            return "Empty SQL query generated", None, None
        
        # Execute query
        log_debug("Executing extracted SQL query...")
        data, error = execute_query_debug(sql_query)
        
        if error:
            log_debug(f"Query execution failed: {error}")
            return f"Database error: {error}\n\nSQL: {sql_query}", None, sql_query
        
        log_debug("Query executed successfully, generating summary...")
        
        # Simple summary
        if not data:
            summary = "Query executed but returned no results."
        else:
            summary = f"Query returned {len(data)} records successfully."
        
        log_debug("Query generation and execution complete")
        return summary, data, sql_query
        
    except Exception as e:
        error_msg = f"Fatal error in query generation: {str(e)}"
        log_debug(error_msg)
        log_debug(f"Full traceback: {traceback.format_exc()}")
        return error_msg, None, None

def main():
    st.set_page_config(
        page_title="Debug AI Assistant", 
        layout="wide",
        page_icon="🐛"
    )
    
    initialize_session_state()
    
    st.title("🐛 Debug AI Assistant")
    st.markdown("**Debug version to find app crashes**")
    
    # Debug panel
    with st.expander("🔍 Debug Information", expanded=True):
        st.subheader("Debug Log")
        for debug_msg in st.session_state.debug_info[-10:]:  # Show last 10 messages
            st.text(debug_msg)
        
        if st.button("Clear Debug Log"):
            st.session_state.debug_info = []
            st.rerun()
    
    # Initialize components
    log_debug("Initializing components...")
    
    groq_client = load_groq_client()
    if groq_client:
        st.session_state.groq_client = groq_client
        st.success("✅ Groq API Connected")
    else:
        st.error("❌ Groq API Failed")
        st.stop()
    
    if test_database_connection():
        st.success("✅ Database Connected")
    else:
        st.error("❌ Database Failed")
        st.stop()
    
    st.success("🚀 App Ready - Try a simple query")
    
    # Simple chat interface
    st.subheader("💬 Chat Interface")
    
    # Display messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            
            if "sql_query" in message and message["sql_query"]:
                with st.expander("Generated SQL"):
                    st.code(message["sql_query"], language="sql")
            
            if "data" in message and message["data"]:
                with st.expander(f"Results ({len(message['data'])} records)"):
                    df = pd.DataFrame(message["data"])
                    st.dataframe(df.head(10))  # Only show first 10 rows
    
    # Chat input
    if prompt := st.chat_input("Try a simple query like: 'show me 5 records from any table'"):
        log_debug(f"User input received: '{prompt}'")
        
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Generate response with extensive error handling
        with st.chat_message("assistant"):
            try:
                log_debug("Starting response generation...")
                
                with st.spinner("Processing your query..."):
                    summary, data, sql_query = generate_and_execute_query_debug(prompt)
                
                log_debug("Response generation complete")
                
                st.markdown(summary)
                
                # Add to history
                st.session_state.messages.append({
                    "role": "assistant", 
                    "content": summary,
                    "sql_query": sql_query,
                    "data": data
                })
                
                log_debug("Message added to history")
                
            except Exception as e:
                error_msg = f"CRITICAL ERROR: {str(e)}"
                log_debug(error_msg)
                log_debug(f"Full traceback: {traceback.format_exc()}")
                
                st.error(error_msg)
                st.code(traceback.format_exc())

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"FATAL APP ERROR: {e}")
        print(f"TRACEBACK: {traceback.format_exc()}")
        raise