# ==============================================================================
# AI Business Query Assistant - Modified for Free Groq API
# ==============================================================================

import os
import streamlit as st
from sqlalchemy import create_engine, text
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import SentenceTransformerEmbeddings
from langchain.prompts import PromptTemplate
import pandas as pd
from datetime import datetime
import logging
from groq import Groq

# --- CONFIGURATION ---
# --- ======================================================================= ---
# --- IMPORTANT: Replace these placeholders with your actual credentials ---
# --- ======================================================================= ---
DB_USER = "root"
DB_PASSWORD = "Sharad@12345"
DB_HOST = "127.0.0.1"
DB_NAME = "qad_db"
DB_URI = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"

# --- FREE GROQ API CONFIGURATION ---
GROQ_API_KEY = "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"  # Get from console.groq.com
GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"  

# --- VECTOR DATABASE CONFIGURATION ---
KNOWLEDGE_BASE_PATH = "./data_dictionary"
VECTOR_STORE_PATH = "./chroma_db"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- LOGGING CONFIGURATION ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==============================================================================
# KNOWLEDGE BASE INGESTION (Same as before)
# ==============================================================================
def ingest_knowledge_base():
    """Reads markdown files and creates embeddings"""
    if os.path.exists(VECTOR_STORE_PATH):
        st.sidebar.success("✅ Knowledge Base is ready.")
        return

    st.sidebar.warning("🧠 Building Knowledge Base... (one-time setup)")
    logger.info("Starting knowledge base ingestion...")

    if not os.path.exists(KNOWLEDGE_BASE_PATH):
        st.sidebar.error(f"❌ Knowledge Base folder `{KNOWLEDGE_BASE_PATH}` not found.")
        st.error(f"Please create the `{KNOWLEDGE_BASE_PATH}` folder and add your database schema documentation as markdown files.")
        st.stop()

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
        st.sidebar.error(f"❌ No valid markdown files found in `{KNOWLEDGE_BASE_PATH}` folder.")
        st.stop()

    try:
        embedding_function = SentenceTransformerEmbeddings(model_name=EMBEDDING_MODEL)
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
        st.stop()

# ==============================================================================
# FREE GROQ LLM SETUP
# ==============================================================================
@st.cache_resource
def get_groq_client():
    """Initialize Groq client with free API"""
    if GROQ_API_KEY == "your_groq_api_key_here":
        st.sidebar.error("❌ Please add your Groq API key")
        st.error("""
        **Groq API Key Required**: 
        
        1. Go to [console.groq.com](https://console.groq.com)
        2. Sign up for FREE account
        3. Get your API key
        4. Replace GROQ_API_KEY in the code
        
        **FREE TIER**: 6,000 requests per day!
        """)
        st.stop()
    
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

@st.cache_resource
def get_db_engine():
    """Initialize database connection"""
    if DB_USER == "your_readonly_user":
        st.sidebar.error("❌ Please update database credentials")
        st.stop()
    
    try:
        engine = create_engine(DB_URI, pool_pre_ping=True, pool_recycle=300)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        st.sidebar.success("✅ Database connection successful.")
        return engine
    except Exception as e:
        st.sidebar.error("❌ Database connection failed.")
        st.error(f"Database connection error: {str(e)}")
        st.stop()

def retrieve_context(query: str, top_k: int = 4):
    """Search vector store for relevant context"""
    try:
        embedding_function = SentenceTransformerEmbeddings(model_name=EMBEDDING_MODEL)
        vector_store = Chroma(persist_directory=VECTOR_STORE_PATH, embedding_function=embedding_function)
        
        retriever = vector_store.as_retriever(search_kwargs={"k": top_k})
        relevant_docs = retriever.get_relevant_documents(query)
        
        if not relevant_docs:
            return "No relevant schema information found."
        
        context = "\n\n---\n\n".join([doc.page_content for doc in relevant_docs])
        logger.info(f"Retrieved {len(relevant_docs)} relevant documents")
        return context
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return "Error retrieving schema information."

# SQL Generation Prompt (same as before)
PROMPT_TEMPLATE = """
You are an expert MySQL developer. Your sole task is to write a single, executable SQL query to answer the user's question.
You MUST ONLY use the table and column names provided in the 'Table Schema & Context' below.

**Rules:**
1. Analyze the user's question carefully
2. Use ONLY the tables and columns from the provided schema
3. Write syntactically correct MySQL queries
4. Include proper JOIN conditions
5. Use appropriate WHERE, ORDER BY, LIMIT clauses
6. If you cannot answer with the provided schema, respond: "I cannot answer this question with the available information."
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

def generate_and_execute_query(user_query: str, groq_client, db_engine):
    """Main RAG pipeline using Groq API"""
    try:
        # 1. Retrieve context
        with st.spinner("🔍 Searching knowledge base..."):
            context = retrieve_context(user_query)
            if "Error" in context or "No relevant" in context:
                return "I couldn't find relevant schema information for your question.", None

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
            return "Sorry, I could not generate a valid SQL query. Please try rephrasing.", None
        
        try:
            sql_query = llm_response.split("```sql")[1].split("```")[0].strip()
            if not sql_query:
                return "The generated SQL query is empty. Please try rephrasing.", None
                
            st.subheader("Generated SQL Query:")
            st.code(sql_query, language="sql")
        except IndexError:
            return "Failed to extract SQL query. Please try again.", None

        # 4. Execute query
        with st.spinner("⚡ Executing query..."):
            try:
                with db_engine.connect() as connection:
                    result = connection.execute(text(sql_query))
                    rows = result.fetchall()
                    columns = result.keys()
                    data = [dict(zip(columns, row)) for row in rows]
                    logger.info(f"Query executed. Retrieved {len(data)} rows.")
            except Exception as db_error:
                return f"Database execution error: {str(db_error)}", None

        # 5. Generate summary using Groq
        with st.spinner("📝 Generating summary..."):
            if not data:
                summary = "The query executed successfully but returned no results."
            else:
                summary_prompt = f"""
                Based on the user's question and the database results, provide a clear, concise summary.
                
                User Question: "{user_query}"
                Number of records: {len(data)}
                Sample Data: {data[:3] if len(data) > 3 else data}
                
                Provide a natural language summary:
                """
                
                summary_completion = groq_client.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=[{"role": "user", "content": summary_prompt}],
                    temperature=0.3,
                    max_tokens=500
                )
                summary = summary_completion.choices[0].message.content

        return summary, data

    except Exception as e:
        error_message = f"An unexpected error occurred: {str(e)}"
        logger.error(error_message)
        return error_message, None

# ==============================================================================
# STREAMLIT UI (Same as before, but using Groq)
# ==============================================================================
def main():
    st.set_page_config(
        page_title="AI Business Query Assistant (FREE)", 
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.title("📈 AI Business Query Assistant")
    st.markdown("**FREE VERSION** - Powered by Groq API")
    st.markdown("""
    Ask questions about your business data in plain English. The AI will:
    1. 🔍 Search the knowledge base for relevant table schemas
    2. 🤖 Generate SQL queries using FREE Groq API
    3. ⚡ Execute against your database
    4. 📝 Provide natural language summaries
    """)

    with st.sidebar:
        st.header("🔧 System Status")
        ingest_knowledge_base()
        groq_client = get_groq_client()
        db_engine = get_db_engine()
        
        st.markdown("---")
        st.subheader("ℹ️ Information")
        st.info(f"""
        **LLM**: Groq API (FREE)
        **Model**: {GROQ_MODEL}
        **Embedding**: {EMBEDDING_MODEL}
        **Daily Limit**: 6,000 requests
        """)

    if db_engine and groq_client:
        col1, col2 = st.columns([3, 1])
        
        with col1:
            user_input = st.text_area(
                "Your Question:", 
                placeholder="e.g., What is the total inventory by location?\nShow me top customers by order value\nWhich items need restocking?",
                height=100
            )
        
        with col2:
            st.markdown("### Quick Examples")
            examples = [
                "Total inventory count",
                "Top 10 customers", 
                "Low stock items",
                "Recent orders summary"
            ]
            
            for i, example in enumerate(examples):
                if st.button(example, key=f"ex_{i}"):
                    user_input = example

        if st.button("🚀 Get Answer", type="primary"):
            if user_input.strip():
                start_time = datetime.now()
                
                final_answer, raw_data = generate_and_execute_query(user_input, groq_client, db_engine)
                
                end_time = datetime.now()
                execution_time = (end_time - start_time).total_seconds()
                
                st.markdown("---")
                st.subheader("📊 Answer")
                
                if "error" in final_answer.lower():
                    st.error(final_answer)
                else:
                    st.success(final_answer)

                if raw_data and len(raw_data) > 0:
                    st.subheader(f"📋 Raw Data ({len(raw_data)} records)")
                    df = pd.DataFrame(raw_data)
                    
                    if len(df) > 100:
                        st.warning(f"Large dataset. Showing first 100 rows.")
                        st.dataframe(df.head(100), use_container_width=True)
                        
                        csv = df.to_csv(index=False)
                        st.download_button(
                            label="📥 Download Full Dataset",
                            data=csv,
                            file_name=f"query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv"
                        )
                    else:
                        st.dataframe(df, use_container_width=True)
                        
                elif raw_data is not None:
                    st.info("Query returned no data.")
                
                st.caption(f"⏱️ Execution time: {execution_time:.2f} seconds")
            else:
                st.warning("Please enter a question.")
    else:
        st.error("Application cannot start. Check sidebar for issues.")

    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666;'>
        <small>AI Business Query Assistant | FREE Groq API | 6,000 queries/day</small>
        </div>
        """, 
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()