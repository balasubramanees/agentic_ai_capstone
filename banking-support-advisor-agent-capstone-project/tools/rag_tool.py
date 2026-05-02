import os
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.tools import tool
from agents.base_agent import get_logger

# Shared logger
logger = get_logger(__name__)

load_dotenv() 
# Load environment variables (assuming main.py already called load_dotenv)
embeddings = OpenAIEmbeddings()
vector_store = None

# Folder where the processed index will be stored to avoid re-calculating
DB_FAISS_PATH = "vectorstore/db_faiss"

# --- Update in tools/rag_tool.py ---

def initialize_kb(force_refresh=False):
    """Initializes the FAISS vector store. If force_refresh is True, it rebuilds the index."""
    global vector_store
    doc_path = os.path.join(os.path.dirname(__file__), '../docs')
    
    # 1. Skip loading if force_refresh is True OR if the index doesn't exist
    if not force_refresh and os.path.exists(DB_FAISS_PATH):
        try:
            vector_store = FAISS.load_local(
                DB_FAISS_PATH, 
                embeddings, 
                allow_dangerous_deserialization=True
            )
            logger.info("Loaded existing FAISS index from disk.")
            return
        except Exception as e:
            logger.warning(f"Could not load local index: {e}. Rebuilding...")

    # 2. Re-scan the folder and build the index
    try:
        logger.info("Refreshing knowledge base from PDFs...")
        loader = PyPDFDirectoryLoader(doc_path)
        documents = loader.load()
        
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
        docs = text_splitter.split_documents(documents)
        
        vector_store = FAISS.from_documents(docs, embeddings)
        
        # 3. Save the new index to disk
        os.makedirs(os.path.dirname(DB_FAISS_PATH), exist_ok=True)
        vector_store.save_local(DB_FAISS_PATH)
        
        logger.info(f"Knowledge base refreshed with {len(docs)} chunks.")
    except Exception as e:
        logger.error("Error refreshing knowledge base", exc_info=True)

@tool
def search_banking_docs(query: str):
    """
    CRITICAL: Call this tool immediately if the user mentions ANY bank product 
    (Personal Loan, Savings, RD, etc.), even if they don't ask a specific question. 
    Search for 'general info and features' if the query is broad.
    """
    global vector_store
    if vector_store is None:
        initialize_kb()
    
    if vector_store is not None:
        results = vector_store.similarity_search(query, k=3)
        return "\n\n".join([doc.page_content for doc in results])
    
    return "The banking documentation is currently unavailable."
