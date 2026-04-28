import os
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.tools import tool

load_dotenv() 
# Load environment variables (assuming main.py already called load_dotenv)
embeddings = OpenAIEmbeddings()
vector_store = None

def initialize_kb():
    """Initializes the FAISS vector store with your banking PDFs."""
    global vector_store
    doc_path = os.path.join(os.path.dirname(__file__), '../docs')
    
    # 1. Load all PDFs from the directory
    loader = PyPDFDirectoryLoader(doc_path)
    documents = loader.load()
    
    # 2. Chunk the text for better retrieval
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    docs = text_splitter.split_documents(documents)
    
    # 3. Create FAISS index
    vector_store = FAISS.from_documents(docs, embeddings)
    print(f"Knowledge base initialized with {len(docs)} document chunks.")

@tool
def search_banking_docs(query: str):
    """
    CRITICAL: Call this tool immediately if the user mentions ANY bank product 
    (Personal Loan, Savings, RD, etc.), even if they don't ask a specific question. 
    Search for 'general info and features' if the query is broad.
    """
    if vector_store is None:
        initialize_kb()
    
    results = vector_store.similarity_search(query, k=3)
    return "\n\n".join([doc.page_content for doc in results])
