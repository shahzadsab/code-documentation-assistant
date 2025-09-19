import os
import yaml
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from .code_parser import CodeParser
from .vector_store import VectorStore
from .doc_generator import DocumentationGenerator
from .consistency_checker import DocumentationConsistencyChecker


class DocumentationAssistant:
    def __init__(self, root_dir: str = '.', config_path: str = 'doc_config.yaml'):
        self.root_dir = Path(root_dir).resolve()
        self.config = self._load_config(config_path)
        self.parser = CodeParser(
            language=self.config.get('language', 'python'),
            exclude_patterns=self.config.get('exclude_patterns', [])
        )
        self.vector_store = VectorStore(
            db_path=self.config.get('vector_db_path', 'doc_embeddings.db'),
            model_name=self.config.get('embedding_model', 'all-MiniLM-L6-v2')
        )
        self.generator = DocumentationGenerator(
            llm_provider=self.config.get('llm_provider', 'openai'),
            model=self.config.get('llm_model', 'gpt-4'),
            temperature=self.config.get('temperature', 0.2)
        )
        self.consistency_checker = DocumentationConsistencyChecker(
            style_guide=self.config.get('style_guide', 'google'),
            vector_store=self.vector_store
        )

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML file"""
        default_config = {
            'language': 'python',
            'exclude_patterns': ['**/test_*.py', '**/*_test.py', '**/migrations/**'],
            'vector_db_path': 'doc_embeddings.db',
            'embedding_model': 'all-MiniLM-L6-v2',
            'llm_provider': 'openai',
            'llm_model': 'gpt-4',
            'temperature': 0.2,
            'style_guide': 'google'
        }
        
        config_path = Path(config_path)
        if config_path.exists():
            with open(config_path, 'r') as f:
                user_config = yaml.safe_load(f)
                return {**default_config, **user_config}
        return default_config

    def index_codebase(self) -> Dict[str, int]:
        """Index the codebase for documentation generation"""
        files = self.parser.find_code_files(self.root_dir)
        
        # Parse code and extract elements
        all_elements = []
        for file_path in files:
            elements = self.parser.parse_file(file_path)
            all_elements.extend(elements)
        
        # Index in vector store
        self.vector_store.clear()
        stats = self.vector_store.index_elements(all_elements)
        
        return {
            'files': len(files),
            'elements': len(all_elements),
            'tokens': stats['tokens']
        }

    def generate_docs(self, target: str, output_dir: str = 'docs', force: bool = False) -> Dict:
        """Generate documentation for target code"""
        target_path = self.root_dir / target
        files = self.parser.find_code_files(target_path)
        
        stats = {
            'files': 0,
            'improved': 0,
            'new_docs': 0
        }
        
        for file_path in files:
            # Check if documentation exists and if we should update
            doc_path = Path(output_dir) / self._doc_path_for_file(file_path)
            needs_update = force or not doc_path.exists()
            
            # Parse code
            elements = self.parser.parse_file(file_path)
            
            # Generate documentation
            if elements:
                docs = self.generator.generate_for_elements(
                    elements, 
                    file_path,
                    existing_docs=self._get_existing_docs(file_path) if not needs_update else None
                )
                
                # Save documentation
                self._save_documentation(docs, file_path, output_dir)
                
                # Update stats
                stats['files'] += 1
                if docs.get('improved_count', 0) > 0:
                    stats['improved'] += docs['improved_count']
                if docs.get('new_count', 0) > 0:
                    stats['new_docs'] += docs['new_count']
        
        return stats

    def check_consistency(self, target: str) -> Dict:
        """Check documentation quality and consistency"""
        target_path = self.root_dir / target
        files = self.parser.find_code_files(target_path)
        
        report = {
            'total': 0,
            'complete': 0,
            'missing': 0,
            'needs_improvement': 0,
            'inconsistent': []
        }
        
        for file_path in files:
            elements = self.parser.parse_file(file_path)
            if not elements:
                continue
                
            # Check each element
            for element in elements:
                if not element.docstring:
                    report['missing'] += 1
                elif self.consistency_checker.needs_improvement(element):
                    report['needs_improvement'] += 1
                else:
                    report['complete'] += 1
                
                # Check for inconsistencies
                issues = self.consistency_checker.check_consistency(element)
                if issues:
                    for issue in issues:
                        report['inconsistent'].append({
                            'file': str(file_path),
                            'line': element.start_line,
                            'issue': issue,
                            'element': element.name
                        })
            
            report['total'] += len(elements)
        
        return report

    def _doc_path_for_file(self, file_path: Path) -> Path:
        """Determine documentation path for a code file"""
        rel_path = file_path.relative_to(self.root_dir)
        return Path('api') / rel_path.with_suffix('.md')

    def _get_existing_docs(self, file_path: Path) -> Optional[Dict]:
        """Get existing documentation for a file if available"""
        # Could check for existing docstrings or separate doc files
        return self.parser.extract_docstrings(file_path)

    def _save_documentation(self, docs: Dict, file_path: Path, output_dir: str):
        """Save generated documentation"""
        doc_path = Path(output_dir) / self._doc_path_for_file(file_path)
        doc_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(doc_path, 'w') as f:
            f.write(docs['content'])