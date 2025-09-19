import re
from typing import List, Dict, Optional
from .code_parser import CodeElement

class DocumentationConsistencyChecker:
    def __init__(self, style_guide: str = 'google', vector_store=None):
        self.style_guide = style_guide
        self.vector_store = vector_store
        self.style_rules = self._load_style_rules()
    
    def _load_style_rules(self) -> Dict:
        """Load style-specific consistency rules"""
        style_rules = {
            'google': {
                'summary_line': r'^[A-Z][^.]*\.$',
                'param_format': r'^\s*Args:\s*$',
                'returns_format': r'^\s*Returns:\s*$',
                'raises_format': r'^\s*Raise[s]:\s*$',
                'indentation': 4,
            },
            'numpy': {
                'summary_line': r'^[A-Z][^.]*\.$',
                'param_format': r'^\s*Parameters\s*$',
                'returns_format': r'^\s*Returns\s*$',
                'raises_format': r'^\s*Raises\s*$',
                'indentation': 4,
            },
            'sphinx': {
                'summary_line': r'^[A-Z][^.]*\.$',
                'param_format': r'^\s*:param \w+:',
                'returns_format': r'^\s*:return: ',
                'raises_format': r'^\s*:raises \w+:',
                'indentation': 0,
            }
        }
    
        # Return requested style or default to google
        return style_rules.get(self.style_guide, style_rules['google'])
    
    def needs_improvement(self, element: CodeElement) -> bool:
        """Check if documentation needs improvement"""
        if not element.docstring:
            return True
            
        # Check basic quality
        if len(element.docstring) < 20:
            return True
            
        # Check for placeholder content
        placeholders = ['TODO', 'FIXME', 'placeholder', 'description', 'add description']
        if any(p in element.docstring.lower() for p in placeholders):
            return True
            
        # Check style consistency
        issues = self.check_consistency(element)
        return len(issues) > 0
    
    def check_consistency(self, element: CodeElement) -> List[str]:
        """Check documentation for style consistency issues"""
        if not element.docstring:
            return ["No docstring provided"]
            
        issues = []
        
        # Split into lines for analysis
        lines = element.docstring.split('\n')
        
        # Check summary line
        if lines:
            summary = lines[0].strip()
            if not re.match(self.style_rules['summary_line'], summary):
                issues.append("Summary line should start with capital letter and end with period")
        
        # Check parameter documentation
        param_issues = self._check_parameter_consistency(element, lines)
        issues.extend(param_issues)
        
        # Check return documentation
        return_issues = self._check_return_consistency(element, lines)
        issues.extend(return_issues)
        
        # Check for consistency with similar elements
        consistency_issues = self._check_cross_element_consistency(element)
        issues.extend(consistency_issues)
        
        return issues
    
    def _check_parameter_consistency(self, element: CodeElement, lines: List[str]) -> List[str]:
        """Check if parameters are properly documented"""
        issues = []
        
        # Skip if not a function/method
        if element.type not in ['function', 'method']:
            return issues
            
        # Check if parameters section exists
        param_section_found = False
        for line in lines:
            if re.match(self.style_rules['param_format'], line):
                param_section_found = True
                break
                
        if not param_section_found and element.parameters:
            issues.append(f"Missing parameters documentation for {len(element.parameters)} parameters")
        
        # Check if all parameters are documented
        documented_params = self._extract_documented_parameters(lines)
        for param in element.parameters:
            if param['name'] not in documented_params:
                issues.append(f"Parameter '{param['name']}' is not documented")
        
        return issues
    
    def _extract_documented_parameters(self, lines: List[str]) -> List[str]:
        """Extract parameter names from documentation"""
        params = []
        in_param_section = False
        
        for line in lines:
            # Detect start of parameter section based on style
            if re.match(self.style_rules['param_format'], line):
                in_param_section = True
                continue
                
            # Detect end of parameter section
            if in_param_section and (line.strip() == '' or re.match(r'^\s*\w+:', line)):
                break
                
            # Extract parameter names
            if in_param_section:
                # Google style: "    param_name: description"
                match = re.search(r'^\s*(\w+)\s*:', line)
                if match:
                    params.append(match.group(1))
                
                # Sphinx style: ":param param_name: description"
                match = re.search(r':param\s+(\w+):', line)
                if match:
                    params.append(match.group(1))
        
        return params
    
    def _check_return_consistency(self, element: CodeElement, lines: List[str]) -> List[str]:
        """Check if return value is properly documented"""
        issues = []
        
        # Skip if not a function/method
        if element.type not in ['function', 'method']:
            return issues
            
        # Check if return section exists
        return_section_found = False
        for line in lines:
            if re.match(self.style_rules['returns_format'], line):
                return_section_found = True
                break
                
        # For functions that should return something
        if element.return_type and element.return_type != 'None' and not return_section_found:
            issues.append("Missing return value documentation")
        
        return issues
    
    def _check_cross_element_consistency(self, element: CodeElement) -> List[str]:
        """Check consistency with similar elements in the codebase"""
        if not self.vector_store:
            return []
            
        issues = []
        similar_elements = self.vector_store.search_similar(
           f"Documentation for {element.type} {element.name}", 
            k=3
        )
        
        # Compare style with similar elements
        for similar_elem, _ in similar_elements:
            if similar_elem.docstring and element.docstring:
                style_diff = self._compare_docstring_styles(element.docstring, similar_elem.docstring)
                if style_diff:
                    issues.append(f"Inconsistent with {similar_elem.type} {similar_elem.name}: {style_diff}")
        
        return issues
    
    def _compare_docstring_styles(self, doc1: str, doc2: str) -> Optional[str]:
        """Compare two docstrings for style consistency"""
        # Simple check for style differences
        if ('Args:' in doc1) != ('Args:' in doc2):
            return "Different parameter section format"
        if ('Returns:' in doc1) != ('Returns:' in doc2):
            return "Different returns section format"
        
        # Check for similar structure
        lines1 = [l.strip() for l in doc1.split('\n') if l.strip()]
        lines2 = [l.strip() for l in doc2.split('\n') if l.strip()]
        
        if len(lines1) < 3 and len(lines2) > 5:
            return "Documentation length inconsistency"
            
        return None