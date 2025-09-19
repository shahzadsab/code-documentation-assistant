import os
import sqlite3
import numpy as np
from typing import List, Dict, Tuple
from sentence_transformers import SentenceTransformer
from .code_parser import CodeElement

class VectorStore:
    def __init__(self, db_path: str = 'doc_embeddings.db', model_name: str = 'all-MiniLM-L6-v2'):
        self.db_path = db_path
        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database for vector storage"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS elements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT NOT NULL,
            element_name TEXT NOT NULL,
            element_type TEXT NOT NULL,
            start_line INTEGER NOT NULL,
            source TEXT NOT NULL,
            docstring TEXT
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS embeddings (
            element_id INTEGER PRIMARY KEY,
            vec BLOB NOT NULL,
            FOREIGN KEY(element_id) REFERENCES elements(id)
        )
        ''')
        
        # Create index for faster searches
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_file_path ON elements(file_path)')
        
        conn.commit()
        conn.close()
    
    def clear(self):
        """Clear all data from the vector store"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM embeddings')
        cursor.execute('DELETE FROM elements')
        conn.commit()
        conn.close()
    
    def index_elements(self, elements: List[CodeElement]) -> Dict[str, int]:
        """Index code elements in the vector store"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        total_tokens = 0
        
        for element in elements:
            # Insert element metadata
            cursor.execute('''
            INSERT INTO elements (file_path, element_name, element_type, start_line, source, docstring)
            VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                str(element.file_path.resolve()),
                element.name,
                element.type,
                element.start_line,
                element.source,
                element.docstring
            ))
            element_id = cursor.lastrowid
            
            # Generate and store embedding
            text = self._get_index_text(element)
            embedding = self.model.encode([text])[0]
            total_tokens += len(text.split())
            
            # Convert numpy array to blob
            blob = embedding.tobytes()
            cursor.execute('''
            INSERT INTO embeddings (element_id, vec)
            VALUES (?, ?)
            ''', (element_id, blob))
        
        conn.commit()
        conn.close()
        
        return {
            'elements': len(elements),
            'tokens': total_tokens
        }
    
    def _get_index_text(self, element: CodeElement) -> str:
        """Get text to index for a code element"""
        parts = []
        
        # Add element name and type
        parts.append(f"{element.type}: {element.name}")
        
        # Add parameters for functions/methods
        if element.parameters:
            params = ", ".join([f"{p['name']}:{p['type'] or 'any'}" for p in element.parameters])
            parts.append(f"Parameters: {params}")
        
        # Add return type
        if element.return_type:
            parts.append(f"Returns: {element.return_type}")
        
        # Add existing docstring if available
        if element.docstring:
            parts.append(f"Existing documentation: {element.docstring}")
        
        # Add source code (truncated if too long)
        source = element.source.replace('\n', ' ').strip()
        if len(source) > 200:
            source = source[:200] + "..."
        parts.append(f"Code: {source}")
        
        return "\n".join(parts)
    
    def search_similar(self, query: str, k: int = 5) -> List[Tuple[CodeElement, float]]:
        """Search for similar code elements"""
        # Generate query embedding
        query_vec = self.model.encode([query])[0]
        
        # Connect to DB
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all embeddings
        cursor.execute('SELECT element_id, vec FROM embeddings')
        results = cursor.fetchall()
        
        # Calculate cosine similarity
        similarities = []
        for element_id, vec_blob in results:
            # Convert blob back to numpy array
            vec = np.frombuffer(vec_blob, dtype=np.float32)
            
            # Calculate cosine similarity
            cos_sim = np.dot(query_vec, vec) / (np.linalg.norm(query_vec) * np.linalg.norm(vec))
            similarities.append((element_id, cos_sim))
        
        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Get top k results
        top_k = similarities[:k]
        
        # Fetch element details
        elements = []
        for element_id, similarity in top_k:
            cursor.execute('''
            SELECT file_path, element_name, element_type, start_line, source, docstring
            FROM elements WHERE id = ?
            ''', (element_id,))
            elem_data = cursor.fetchone()
            
            if elem_data:
                elements.append((CodeElement(
                    name=elem_data[1],
                    type=elem_data[2],
                    start_line=elem_data[3],
                    source=elem_data[4],
                    docstring=elem_data[5],
                    file_path=Path(elem_data[0])
                ), similarity))
        
        conn.close()
        return elements