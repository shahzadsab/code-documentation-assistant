import os
from pathlib import Path
import ast
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import glob

@dataclass
class CodeElement:
    name: str
    type: str  # 'function', 'class', 'module', 'method'
    start_line: int
    end_line: int
    source: str
    file_path: Path
    docstring: Optional[str] = None
    parameters: List[Dict] = None
    return_type: Optional[str] = None
    parent: Optional[str] = None

class CodeParser:
    def __init__(self, language: str = 'python', exclude_patterns: List[str] = None):
        self.language = language.lower()
        self.exclude_patterns = exclude_patterns or []
        
        # Language-specific settings
        self.extensions = {
            'python': ['.py'],
            'javascript': ['.js', '.jsx'],
            'typescript': ['.ts', '.tsx'],
            'java': ['.java'],
            'csharp': ['.cs'],
            'go': ['.go']
        }.get(language, ['.py'])
        
        self.comment_patterns = {
            'python': r'("""[\s\S]*?""")|(\'\'\'[\s\S]*?\'\'\')',
            'javascript': r'/\*\*[\s\S]*?\*/',
            'typescript': r'/\*\*[\s\S]*?\*/',
            'java': r'/\*\*[\s\S]*?\*/',
            'csharp': r'/\*\*[\s\S]*?\*/',
            'go': r'/\*\*[\s\S]*?\*/'
        }.get(language, r'("""[\s\S]*?""")|(\'\'\'[\s\S]*?\'\'\')')
    
    def find_code_files(self, root_dir: Path) -> List[Path]:
        """Find all code files in the directory, respecting exclude patterns"""
        all_files = []
        for ext in self.extensions:
            pattern = f"**/*{ext}"
            for file_path in glob.glob(str(root_dir / pattern), recursive=True):
                file_path = Path(file_path)
                if not self._is_excluded(file_path):
                    all_files.append(file_path)
        return all_files
    
    def _is_excluded(self, file_path: Path) -> bool:
        """Check if file should be excluded based on patterns"""
        rel_path = str(file_path.relative_to(file_path.parent))
        for pattern in self.exclude_patterns:
            if glob.fnmatch.fnmatch(rel_path, pattern):
                return True
        return False
    
    def parse_file(self, file_path: Path) -> List[CodeElement]:
        """Parse a code file and extract elements with docstrings"""
        elements = []
        content = file_path.read_text()
        
        if self.language == 'python':
            elements = self._parse_python(content, file_path)
        else:
            # For other languages, could use regex or language-specific parsers
            elements = self._parse_generic(content, file_path)
        
        return elements
    
    def _parse_python(self, content: str, file_path: Path) -> List[CodeElement]:
        """Parse Python file using AST"""
        try:
            tree = ast.parse(content)
            module_docstring = ast.get_docstring(tree)
            
            # Add module as first element if it has docstring
            elements = []
            if module_docstring:
                elements.append(CodeElement(
                    name=file_path.stem,
                    type='module',
                    start_line=1,
                    end_line=1,
                    source=content.split('\n')[0],
                    file_path=file_path,
                    docstring=module_docstring
                ))
            
            # Walk through the AST to find functions and classes
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    docstring = ast.get_docstring(node)
                    parameters = self._extract_python_parameters(node)
                    return_type = self._extract_python_return_type(node)
                    
                    elements.append(CodeElement(
                        name=node.name,
                        type='function' if not hasattr(node, 'parent') or not isinstance(node.parent, ast.ClassDef) else 'method',
                        start_line=node.lineno,
                        end_line=node.end_lineno or node.lineno,
                        source='\n'.join(content.split('\n')[node.lineno-1:node.end_lineno]),
                        file_path=file_path,
                        docstring=docstring,
                        parameters=parameters,
                        return_type=return_type,
                        parent=node.parent.name if hasattr(node, 'parent') and isinstance(node.parent, ast.ClassDef) else None
                    ))
                
                elif isinstance(node, ast.ClassDef):
                    docstring = ast.get_docstring(node)
                    elements.append(CodeElement(
                        name=node.name,
                        type='class',
                        start_line=node.lineno,
                        end_line=node.end_lineno or node.lineno,
                        source='\n'.join(content.split('\n')[node.lineno-1:node.end_lineno]),
                        file_path=file_path,
                        docstring=docstring
                    ))
                    
                    # Set parent for methods
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            item.parent = node
            
            return elements
        except SyntaxError:
            # Fallback to regex parsing for invalid syntax
            return self._parse_generic(content, file_path)
    
    def _extract_python_parameters(self, node: ast.FunctionDef) -> List[Dict]:
        """Extract parameter information from Python function node"""
        params = []
        for arg in node.args.args:
            if arg.arg != 'self' and arg.arg != 'cls':  # Skip self/cls
                params.append({
                    'name': arg.arg,
                    'type': self._get_annotation(arg)
                })
        return params
    
    def _extract_python_return_type(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract return type from Python function node"""
        if node.returns:
            return self._get_annotation(node.returns)
        return None
    
    def _get_annotation(self, node) -> Optional[str]:
        """Get string representation of type annotation"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_annotation(node.value)}.{node.attr}"
        elif isinstance(node, ast.Subscript):
            value = self._get_annotation(node.value)
            slice_ = self._get_annotation(node.slice)
            return f"{value}[{slice_}]"
        elif hasattr(ast, 'Constant') and isinstance(node, ast.Constant):  # Python 3.8+
            return repr(node.value)
        return None
    
    def _parse_generic(self, content: str, file_path: Path) -> List[CodeElement]:
        """Generic regex-based parsing for other languages"""
        elements = []
        # This is a simplified approach - in reality you'd want language-specific parsers
        # or use a library like tree-sitter for better accuracy
        
        # Find top-level function declarations
        func_pattern = r'(?:function|def)\s+(\w+)\s*\(([^)]*)\)'
        for match in re.finditer(func_pattern, content):
            name = match.group(1)
            start_line = content[:match.start()].count('\n') + 1
            
            # Find docstring if it exists
            docstring = None
            doc_match = re.search(self.comment_patterns, content[:match.start()])
            if doc_match:
                docstring = doc_match.group(0).strip('/* \n')
            
            elements.append(CodeElement(
                name=name,
                type='function',
                start_line=start_line,
                end_line=start_line,  # Simplified
                source=match.group(0),
                file_path=file_path,
                docstring=docstring
            ))
        
        return elements
    
    def extract_docstrings(self, file_path: Path) -> Dict:
        """Extract existing docstrings from a file"""
        content = file_path.read_text()
        elements = self.parse_file(file_path)
        
        return {
            'file': str(file_path),
            'elements': [{
                'name': elem.name,
                'type': elem.type,
                'docstring': elem.docstring,
                'line': elem.start_line
            } for elem in elements if elem.docstring]
        }