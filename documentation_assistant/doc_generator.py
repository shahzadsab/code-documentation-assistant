import os
from typing import List, Dict, Optional, Tuple
from .code_parser import CodeElement
from .vector_store import VectorStore
from openai import OpenAI
import anthropic

class DocumentationGenerator:
    def __init__(self, llm_provider: str = 'openai', model: str = 'gpt-4', temperature: float = 0.2):
        self.llm_provider = llm_provider
        self.model = model
        self.temperature = temperature
        self.style_guides = self._load_style_guides()
    
    def _load_style_guides(self) -> Dict[str, str]:
        """Load documentation style guides"""
        return {
            'google': """Google-style docstrings:
"""
                + "```python\n"
                + "def function_name(param1, param2):\n"
                + "    \"\"\"One line summary.\n\n"
                + "    Extended description.\n\n"
                + "    Args:\n"
                + "        param1: Description of param1.\n"
                + "        param2: Description of param2.\n\n"
                + "    Returns:\n"
                + "        Description of return value.\n"
                + "    Raises:\n"
                + "        ValueError: Description of when a ValueError is raised.\n"
                + "    \"\"\"\n"
                + "    # Function body\n"
                + "```",
            
            'numpy': """Numpy-style docstrings:
"""
                + "```python\n"
                + "def function_name(param1, param2):\n"
                + "    \"\"\"\n"
                + "    One line summary.\n\n"
                + "    Extended description.\n\n"
                + "    Parameters\n"
                + "    ----------\n"
                + "    param1 : type\n"
                + "        Description of param1.\n"
                + "    param2 : type\n"
                + "        Description of param2.\n\n"
                + "    Returns\n"
                + "    -------\n"
                + "    type\n"
                + "        Description of return value.\n\n"
                + "    Raises\n"
                + "    ------\n"
                + "    ValueError\n"
                + "        Description of when a ValueError is raised.\n"
                + "    \"\"\"\n"
                + "    # Function body\n"
                + "```",
            
            'sphinx': """Sphinx-style docstrings:
"""
                + "```python\n"
                + "def function_name(param1, param2):\n"
                + "    \"\"\"One line summary.\n\n"
                + "    Extended description.\n\n"
                + "    :param param1: Description of param1.\n"
                + "    :param param2: Description of param2.\n"
                + "    :return: Description of return value.\n"
                + "    :raises ValueError: Description of when a ValueError is raised.\n"
                + "    \"\"\"\n"
                + "    # Function body\n"
                + "```"
        }
    
    def generate_for_elements(self, elements: List[CodeElement], file_path: str, 
                             existing_docs: Optional[Dict] = None, style_guide: str = 'google') -> Dict:
        """Generate documentation for multiple code elements"""
        results = {
            'content': '',
            'new_count': 0,
            'improved_count': 0,
            'elements': []
        }
        
        style_guide_text = self.style_guides.get(style_guide, self.style_guides['google'])
        
        for element in elements:
            # Skip if it's the module docstring (handled separately)
            if element.type == 'module':
                continue
                
            # Check if we already have documentation
            has_docstring = element.docstring is not None and len(element.docstring.strip()) > 10
            
            # Generate documentation
            if not has_docstring or existing_docs:
                docstring = self._generate_docstring(element, style_guide_text, 
                                                  existing_docs=element.docstring if existing_docs else None)
                
                # Track improvements vs new docs
                if has_docstring:
                    results['improved_count'] += 1
                else:
                    results['new_count'] += 1
                
                # Update element with new docstring
                element.docstring = docstring
                
                # Add to results
                results['elements'].append({
                    'name': element.name,
                    'type': element.type,
                    'line': element.start_line,
                    'docstring': docstring,
                    'improved': has_docstring
                })
        
        # Generate module-level documentation if needed
        module_doc = self._generate_module_doc(elements, file_path, style_guide_text)
        results['content'] = module_doc
        
        return results
    
    def _generate_docstring(self, element: CodeElement, style_guide: str, 
                          existing_docs: Optional[str] = None) -> str:
        """Generate a docstring for a single code element"""
        # Prepare context with similar elements
        context = self._get_similar_elements_context(element)
        
        # Prepare prompt
        prompt = self._build_docstring_prompt(element, style_guide, context, existing_docs)
        
        # Get response from LLM
        response = self._query_llm(prompt)
        
        # Clean and format the response
        return self._clean_docstring(response, element, style_guide)
    
    def _get_similar_elements_context(self, element: CodeElement) -> str:
        """Get context from similar code elements"""
        # In a real implementation, this would query the vector store
        # For this example, we'll just return a placeholder
        return "No similar elements found."  # This would be replaced with actual RAG results
    
    def _build_docstring_prompt(self, element: CodeElement, style_guide: str, 
                               context: str, existing_doc: Optional[str] = None) -> str:
        """Build prompt for docstring generation"""
        prompt = f"""You are an expert developer documentation assistant. Generate a high-quality docstring for the following code element.

# Code Element
Type: {element.type}
Name: {element.name}
File: {element.file_path}
Line: {element.start_line}

# Code Snippet
{element.source}

# Style Guide Requirements
{style_guide}

# Context from Similar Elements
{context}

"""
        
        if existing_doc:
            prompt += f"""
# Existing Documentation (to improve upon)
{existing_doc}

Please improve this documentation while maintaining the same style. Focus on:
- Clarifying the purpose and usage
- Adding missing parameter descriptions
- Improving examples if present
- Ensuring accuracy with the current code
"""
        else:
            prompt += """
Please create a complete and professional docstring that follows the style guide above. Focus on:
- A clear one-line summary
- Detailed description of what the function/class does
- Complete parameter descriptions with types
- Return value description
- Exception information if applicable
- Examples of usage when helpful
"""
        
        prompt += "\nGenerated Docstring:"
        return prompt
    
    def _query_llm(self, prompt: str) -> str:
        """Query the LLM with the given prompt"""
        if self.llm_provider == 'openai':
            return self._query_openai(prompt)
        elif self.llm_provider == 'anthropic':
            return self._query_anthropic(prompt)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.llm_provider}")
    
    def _query_openai(self, prompt: str) -> str:
        """Query OpenAI's API using the new v1 client"""
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        response = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=500
        )
        return response.choices[0].message.content.strip()
    
    def _query_anthropic(self, prompt: str) -> str:
        """Query Anthropic's API"""
        import anthropic
        client = anthropic.Anthropic()
        response = client.completions.create(
            model=self.model,
            prompt=f"{anthropic.HUMAN_PROMPT} {prompt}{anthropic.AI_PROMPT}",
            max_tokens_to_sample=500,
            temperature=self.temperature
        )
        return response.completion.strip()
        # def _query_anthropic(self, prompt: str) -> str:
        # """Query Anthropic's API using the latest client"""
        # client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        
        # response = client.messages.create(
        #     model=self.model,
        #     max_tokens=500,
        #     temperature=self.temperature,
        #     messages=[{"role": "user", "content": prompt}]
        # )
        # return response.content[0].text.strip()
    
    def _clean_docstring(self, docstring: str, element: CodeElement, style_guide: str) -> str:
        """Clean and format the generated docstring"""
        # Remove any extra explanations or markdown formatting
        docstring = docstring.replace('```python', '').replace('```', '').strip()
        
        # Ensure it starts with a capital letter
        if docstring and docstring[0].islower():
            docstring = docstring[0].upper() + docstring[1:]
        
        # Add period at the end if missing
        if docstring and docstring[-1] not in ['.', '!', '?']:
            docstring += '.'
        
        return docstring
    
    def _generate_module_doc(self, elements: List[CodeElement], file_path: str, 
                           style_guide: str) -> str:
        """Generate module-level documentation"""
        # Extract module-level docstring if it exists
        module_doc = next((e.docstring for e in elements if e.type == 'module'), None)
        
        # Prepare prompt
        prompt = f"""You are an expert developer documentation assistant. Generate a high-quality module documentation.

# Module Information
File: {file_path}
Elements: {len([e for e in elements if e.type != 'module'])}

# Style Guide Requirements
{style_guide}

# Code Structure
"""
        
        # Add structure information
        classes = [e for e in elements if e.type == 'class']
        functions = [e for e in elements if e.type in ['function', 'method'] and not e.parent]
        
        if classes:
            prompt += "\n## Classes\n"
            for cls in classes:
                prompt += f"- {cls.name}: {cls.docstring.split('.')[0] if cls.docstring else 'No description'}\n"
        
        if functions:
            prompt += "\n## Functions\n"
            for func in functions:
                prompt += f"- {func.name}: {func.docstring.split('.')[0] if func.docstring else 'No description'}\n"
        
        prompt += "\nPlease generate a comprehensive module documentation that includes:\n"
        prompt += "- A clear one-line summary\n"
        prompt += "- Detailed description of the module's purpose\n"
        prompt += "- Overview of key classes and functions\n"
        prompt += "- Examples of common usage patterns\n"
        prompt += "- Any important notes for developers\n\n"
        prompt += "Generated Documentation:"
        
        # Get response
        response = self._query_llm(prompt)
        
        # Clean response
        return self._clean_module_doc(response)
    
    def _clean_module_doc(self, doc: str) -> str:
        """Clean module documentation"""
        # Remove any extra explanations
        if "Generated Documentation:" in doc:
            doc = doc.split("Generated Documentation:")[1].strip()
        
        return doc