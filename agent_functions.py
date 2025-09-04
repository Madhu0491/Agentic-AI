import requests
import json
import openai
from bs4 import BeautifulSoup
import time
from datetime import datetime
import asyncio
import aiohttp

class AgentFunctions:
    def __init__(self, model_type, api_key=None, model_config=None):
        self.model_type = model_type
        self.api_key = api_key
        self.model_config = json.loads(model_config) if isinstance(model_config, str) else model_config or {}
        
        if model_type == 'openai' and api_key:
            openai.api_key = api_key
            
        # Define simple conversational patterns
        self.simple_patterns = {
            'greetings': ['hi', 'hello', 'hey', 'good morning', 'good afternoon', 'good evening', 'good day'],
            'wellbeing': ['how are you', 'how are you doing', 'how do you feel', 'how is your day', 'whats up', 'what\'s up'],
            'gratitude': ['thank you', 'thanks', 'appreciate', 'grateful'],
            'goodbye': ['bye', 'goodbye', 'see you later', 'farewell', 'take care'],
            'introduction': ['what is your name', 'who are you', 'introduce yourself', 'what do you do'],
            'capabilities': ['what can you do', 'what are your capabilities', 'what functions do you have', 'what are your functions']
        }
    
    def is_simple_conversational_input(self, user_input):
        """Check if the user input is a simple conversational query"""
        input_lower = user_input.lower().strip()
        
        # Check for exact matches first (higher priority)
        for category, patterns in self.simple_patterns.items():
            for pattern in patterns:
                if input_lower == pattern:
                    return True, category
        
        # Check for partial matches but be more restrictive
        for category, patterns in self.simple_patterns.items():
            for pattern in patterns:
                # Only match if the pattern is the main part of the input
                # and the input is short enough to likely be conversational
                if pattern in input_lower and len(input_lower.split()) <= 5:
                    # Additional validation to avoid false positives
                    if category in ['capabilities', 'introduction'] and len(input_lower.split()) > 4:
                        continue  # Skip if it's too long for a simple question
                    # Make sure it's not part of a larger sentence with task-specific words
                    task_words = ['create', 'generate', 'write', 'make', 'build', 'develop', 'implement', 
                                'analyze', 'parse', 'process', 'calculate', 'compute', 'summarize',
                                'explain', 'describe', 'tell me about', 'show me', 'find']
                    if any(task_word in input_lower for task_word in task_words):
                        continue  # Skip if it contains task-oriented words
                    return True, category
        
        # Check for very short inputs that are likely conversational
        if len(input_lower.split()) <= 3 and any(word in input_lower for word in ['hi', 'hello', 'hey', 'thanks', 'bye', 'yes', 'no', 'ok', 'okay']):
            return True, 'short_conversational'
        
        return False, None
    
    def generate_simple_response(self, user_input, category, functionality):
        """Generate appropriate response for simple conversational inputs"""
        input_lower = user_input.lower().strip()
        
        # Customize responses based on agent functionality
        agent_type_descriptions = {
            'qa': 'Q&A assistant that can search the web and answer your questions',
            'codebase': 'coding assistant that can generate scripts and help with programming tasks', 
            'summarizer': 'text summarization assistant that can analyze and summarize content'
        }
        
        if category == 'greetings':
            return f"Hello! I'm your {agent_type_descriptions.get(functionality, 'AI')} agent. How can I help you today?"
        
        elif category == 'wellbeing':
            return f"I'm doing great, thank you for asking! I'm ready and excited to help you with your {functionality} tasks. What would you like me to assist you with?"
        
        elif category == 'gratitude':
            return "You're very welcome! I'm always happy to help. Is there anything else you'd like me to assist you with?"
        
        elif category == 'goodbye':
            return "Goodbye! It was great helping you today. Feel free to come back anytime you need assistance!"
        
        elif category == 'introduction':
            return f"I'm your {agent_type_descriptions.get(functionality, 'AI')} agent. I'm here to help you with {functionality} tasks. What would you like to know or work on?"
        
        elif category == 'capabilities':
            capability_descriptions = {
                'qa': "I can search the web for information and provide detailed answers to your questions on any topic.",
                'codebase': "I can generate code and scripts in various programming languages, help with debugging, and create solutions based on your requirements.",
                'summarizer': "I can analyze and summarize long texts, documents, and content into concise, key-point focused summaries."
            }
            return f"{capability_descriptions.get(functionality, 'I can help with various tasks.')} Just tell me what you need help with!"
        
        elif category == 'short_conversational':
            return "I understand! How can I help you today?"
        
        # Fallback for any unhandled simple input
        return f"Hello! I'm your {functionality} assistant. How can I help you today?"
    
    async def execute_task(self, functionality, user_input, task_id, db_manager):
        """Execute a task based on the agent's functionality"""
        db_manager.add_log(task_id, "Task Started", f"Processing {functionality} request: {user_input[:100]}...")
        
        try:
            # First check if this is a simple conversational input
            is_simple, category = self.is_simple_conversational_input(user_input)
            
            if is_simple:
                # Handle simple conversational inputs without complex processing
                db_manager.add_log(task_id, "Simple Response", f"Detected {category} input, providing direct response")
                response = self.generate_simple_response(user_input, category, functionality)
                db_manager.add_log(task_id, "Task Completed", "Simple conversational response generated")
                return response
            
            # For complex inputs, route to appropriate functionality
            if functionality == 'qa':
                response = await self.web_qa(user_input, task_id, db_manager)
            elif functionality == 'codebase':
                response = await self.generate_script(user_input, task_id, db_manager)
            elif functionality == 'summarizer':
                response = await self.summarize_text(user_input, task_id, db_manager)
            else:
                response = "Unknown functionality requested."
            
            db_manager.add_log(task_id, "Task Completed", "Response generated successfully")
            return response
            
        except Exception as e:
            db_manager.add_log(task_id, "Task Failed", f"Error: {str(e)}")
            raise e
    
    async def web_qa(self, query, task_id, db_manager):
        """Perform web search and answer questions with conversational context"""
        db_manager.add_log(task_id, "Q&A Processing", "Analyzing query and determining response approach")
        
        # Check if query needs web search or can be answered from general knowledge
        needs_web_search = self.should_search_web(query)
        
        if needs_web_search:
            db_manager.add_log(task_id, "Web Search", "Query requires web search - starting search")
            
            # Use DuckDuckGo search (no API key required)
            search_results = await self.search_web(query)
            db_manager.add_log(task_id, "Search Results", f"Found {len(search_results)} results")
            
            # Extract content from top results
            content = await self.extract_content(search_results[:3])
            db_manager.add_log(task_id, "Content Extraction", f"Extracted content from {len(content)} sources")
            
            # Generate answer using search context
            answer = await self.generate_answer_with_context(query, content, task_id, db_manager)
        else:
            # Answer from general knowledge without web search
            db_manager.add_log(task_id, "Direct Answer", "Generating answer from general knowledge")
            answer = await self.generate_direct_answer(query, task_id, db_manager)
        
        return answer
    
    async def generate_script(self, requirements, task_id, db_manager):
        """Generate code/script based on requirements with enhanced functionality"""
        db_manager.add_log(task_id, "Code Generation", "Analyzing requirements for script generation")
        
        # Validate requirements input
        if not requirements or len(requirements.strip()) < 10:
            db_manager.add_log(task_id, "Input Validation", "Requirements too short or empty")
            return "Please provide more detailed requirements for the script you'd like me to generate. For example: 'Create a Python script that reads a CSV file and calculates the average of a specific column.'"
        
        # Detect programming language from requirements
        language = self.detect_language(requirements)
        db_manager.add_log(task_id, "Language Detection", f"Detected language: {language}")
        
        # Analyze complexity and provide guidance if needed
        complexity = self.analyze_code_complexity(requirements)
        db_manager.add_log(task_id, "Complexity Analysis", f"Complexity level: {complexity}")
        
        # Generate script using the configured model with enhanced prompting
        script = await self.generate_enhanced_code(requirements, language, complexity, task_id, db_manager)
        
        return script
    
    async def summarize_text(self, text, task_id, db_manager):
        """Summarize the provided text"""
        db_manager.add_log(task_id, "Text Analysis", f"Analyzing text of length: {len(text)} characters")
        
        # Generate summary using the configured model
        summary = await self.generate_summary(text, task_id, db_manager)
        
        return summary
    
    async def search_web(self, query):
        """Search the web using DuckDuckGo"""
        try:
            # Use DuckDuckGo instant answer API
            url = "https://api.duckduckgo.com/"
            params = {
                'q': query,
                'format': 'json',
                'no_redirect': '1',
                'no_html': '1',
                'skip_disambig': '1'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    data = await response.json()
            
            results = []
            
            # Get abstract if available
            if data.get('Abstract'):
                results.append({
                    'title': data.get('AbstractSource', 'DuckDuckGo'),
                    'snippet': data.get('Abstract'),
                    'url': data.get('AbstractURL', '')
                })
            
            # Get related topics
            for topic in data.get('RelatedTopics', [])[:5]:
                if isinstance(topic, dict) and 'Text' in topic:
                    results.append({
                        'title': topic.get('FirstURL', '').split('/')[-1] if topic.get('FirstURL') else 'Related',
                        'snippet': topic.get('Text', ''),
                        'url': topic.get('FirstURL', '')
                    })
            
            # If no results from DuckDuckGo, create a placeholder
            if not results:
                results.append({
                    'title': 'Web Search Result',
                    'snippet': f'Information related to: {query}',
                    'url': ''
                })
            
            return results
            
        except Exception as e:
            return [{
                'title': 'Search Error',
                'snippet': f'Unable to search web: {str(e)}',
                'url': ''
            }]
    
    async def extract_content(self, search_results):
        """Extract content from search results"""
        content = []
        for result in search_results:
            if result.get('url'):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(result['url'], timeout=10) as response:
                            if response.status == 200:
                                html = await response.text()
                                soup = BeautifulSoup(html, 'html.parser')
                                
                                # Extract text content
                                for script in soup(["script", "style"]):
                                    script.decompose()
                                text = soup.get_text()
                                
                                # Clean up text
                                lines = (line.strip() for line in text.splitlines())
                                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                                text = ' '.join(chunk for chunk in chunks if chunk)
                                
                                content.append({
                                    'title': result['title'],
                                    'content': text[:2000]  # Limit content length
                                })
                except Exception:
                    # If can't extract from URL, use snippet
                    content.append({
                        'title': result['title'],
                        'content': result.get('snippet', '')
                    })
            else:
                content.append({
                    'title': result['title'],
                    'content': result.get('snippet', '')
                })
        
        return content
    
    def should_search_web(self, query):
        """Determine if a query needs web search or can be answered from general knowledge"""
        query_lower = query.lower().strip()
        
        # Queries that typically need current/specific information
        web_search_indicators = [
            'current', 'latest', 'recent', 'news', 'today', 'now', 'update',
            'weather', 'stock', 'price', 'today\'s', 'this week', 'this month', 'this year',
            'what happened', 'breaking news', 'market', 'trending',
            'who is', 'where is', 'when did', 'how much does', 'cost of',
            'opening hours', 'contact', 'phone', 'address', 'location'
        ]
        
        # Check if query contains web search indicators
        for indicator in web_search_indicators:
            if indicator in query_lower:
                return True
        
        # If query is asking about very specific companies, people, or events
        if any(word in query_lower for word in ['company', 'ceo', 'founded', 'headquarters', 'revenue']):
            return True
        
        # Questions that can typically be answered from general knowledge
        general_knowledge_indicators = [
            'what is', 'how to', 'why does', 'how does', 'what are the steps',
            'definition of', 'meaning of', 'difference between', 'examples of',
            'types of', 'benefits of', 'advantages of', 'disadvantages of'
        ]
        
        # If it's a general knowledge question, don't search unless specific indicators present
        for indicator in general_knowledge_indicators:
            if query_lower.startswith(indicator):
                # Still search if it contains specific/current information needs
                return any(web_indicator in query_lower for web_indicator in web_search_indicators)
        
        # Default to web search for complex or specific queries
        return len(query.split()) > 6 or '?' in query
    
    async def generate_answer_with_context(self, query, content, task_id, db_manager):
        """Generate answer using search context"""
        db_manager.add_log(task_id, "Answer Generation", "Generating answer with web search context")
        
        # Prepare context from search results
        context = ""
        for item in content:
            context += f"Source: {item['title']}\n{item['content']}\n\n"
        
        prompt = f"""You are a helpful AI assistant. Answer the user's question based on the provided web search context and your general knowledge.

User Question: {query}

Web Search Context:
{context}

Please provide a comprehensive, conversational answer. If the web search context is helpful, incorporate it into your response. If the context is limited or not relevant, use your general knowledge to provide a helpful answer. Always aim to be conversational, informative, and engaging.

Answer:"""
        
        return await self.call_model(prompt, task_id, db_manager)
    
    async def generate_direct_answer(self, query, task_id, db_manager):
        """Generate answer from general knowledge without web search"""
        db_manager.add_log(task_id, "Direct Answer Generation", "Generating answer from general knowledge")
        
        prompt = f"""You are a helpful AI assistant. Please answer the following question using your general knowledge. Be conversational, informative, and engaging in your response.

Question: {query}

Answer:"""
        
        return await self.call_model(prompt, task_id, db_manager)
    
    def detect_language(self, requirements):
        """Detect programming language from requirements"""
        requirements_lower = requirements.lower()
        
        if any(word in requirements_lower for word in ['python', 'django', 'flask', 'pandas', 'numpy']):
            return 'python'
        elif any(word in requirements_lower for word in ['javascript', 'js', 'node', 'react', 'vue', 'angular']):
            return 'javascript'
        elif any(word in requirements_lower for word in ['java', 'spring', 'maven', 'gradle']):
            return 'java'
        elif any(word in requirements_lower for word in ['c++', 'cpp', 'c#', 'csharp', '.net']):
            return 'cpp'
        elif any(word in requirements_lower for word in ['go', 'golang']):
            return 'go'
        elif any(word in requirements_lower for word in ['rust', 'cargo']):
            return 'rust'
        elif any(word in requirements_lower for word in ['sql', 'database', 'query']):
            return 'sql'
        elif any(word in requirements_lower for word in ['bash', 'shell', 'script']):
            return 'bash'
        else:
            return 'python'  # Default to Python
    
    def analyze_code_complexity(self, requirements):
        """Analyze the complexity of the coding requirements"""
        requirements_lower = requirements.lower()
        
        # Simple indicators
        simple_indicators = ['hello world', 'print', 'basic', 'simple', 'add two numbers', 'calculator']
        # Complex indicators
        complex_indicators = ['api', 'database', 'web scraping', 'machine learning', 'ai', 'neural network', 
                            'multi-threading', 'async', 'framework', 'backend', 'frontend', 'full stack']
        # Medium indicators
        medium_indicators = ['file handling', 'csv', 'json', 'xml', 'parsing', 'class', 'object', 'algorithm']
        
        if any(indicator in requirements_lower for indicator in complex_indicators):
            return 'complex'
        elif any(indicator in requirements_lower for indicator in medium_indicators):
            return 'medium'
        elif any(indicator in requirements_lower for indicator in simple_indicators):
            return 'simple'
        else:
            # Determine by length and keywords
            if len(requirements.split()) > 20:
                return 'complex'
            elif len(requirements.split()) > 10:
                return 'medium'
            else:
                return 'simple'
    
    async def generate_enhanced_code(self, requirements, language, complexity, task_id, db_manager):
        """Generate code with enhanced prompting based on complexity"""
        db_manager.add_log(task_id, "Enhanced Code Generation", f"Generating {complexity} {language} code")
        
        # Base prompt components
        base_prompt = f"""You are an expert {language} programmer. Generate a complete, working script based on the following requirements.

Requirements: {requirements}

Language: {language}
Complexity Level: {complexity}"""
        
        # Customize prompt based on complexity
        if complexity == 'simple':
            specific_instructions = """
Please provide:
1. Clean, simple code that's easy to understand
2. Basic comments explaining key parts
3. Example of how to run the script
4. Any required imports at the top"""
        elif complexity == 'medium':
            specific_instructions = """
Please provide:
1. Well-structured, modular code
2. Comprehensive comments and docstrings
3. Error handling for common scenarios
4. Example usage with sample data
5. All necessary imports and dependencies
6. Brief explanation of the approach"""
        else:  # complex
            specific_instructions = """
Please provide:
1. Professional-grade, well-architected code
2. Comprehensive error handling and validation
3. Detailed comments and documentation
4. Example usage with multiple scenarios
5. All necessary imports and setup instructions
6. Explanation of design choices and architecture
7. Potential improvements or extensions
8. Testing considerations"""
        
        # Language-specific additions
        language_specifics = {
            'python': "\n\nEnsure the code follows PEP 8 standards and uses appropriate Python idioms.",
            'javascript': "\n\nUse modern ES6+ syntax and follow JavaScript best practices.",
            'java': "\n\nFollow Java naming conventions and use appropriate design patterns.",
            'sql': "\n\nWrite efficient queries and include proper indexing suggestions if applicable.",
            'bash': "\n\nInclude proper error checking and make the script robust."
        }
        
        full_prompt = base_prompt + specific_instructions + language_specifics.get(language, "")
        full_prompt += "\n\nGenerate the complete code:"
        
        return await self.call_model(full_prompt, task_id, db_manager)
    
    async def generate_answer(self, query, content, task_id, db_manager):
        """Generate answer using the configured model"""
        db_manager.add_log(task_id, "Answer Generation", "Generating answer using AI model")
        
        # Prepare context from search results
        context = ""
        for item in content:
            context += f"Source: {item['title']}\\n{item['content']}\\n\\n"
        
        prompt = f"""Based on the following information, please answer the question: "{query}"
        
Context:
{context}

Please provide a comprehensive answer based on the available information. If the information is insufficient, please state so and provide what you can based on general knowledge.

Answer:"""
        
        return await self.call_model(prompt, task_id, db_manager)
    
    async def generate_code(self, requirements, language, task_id, db_manager):
        """Generate code using the configured model"""
        db_manager.add_log(task_id, "Code Generation", f"Generating {language} code")
        
        prompt = f"""Generate a {language} script/code based on the following requirements:

Requirements: {requirements}

Please provide:
1. Complete, working code
2. Comments explaining the logic
3. Any necessary imports or dependencies
4. Example usage if applicable

Code:"""
        
        return await self.call_model(prompt, task_id, db_manager)
    
    async def generate_summary(self, text, task_id, db_manager):
        """Generate summary using the configured model"""
        db_manager.add_log(task_id, "Summary Generation", "Generating text summary")
        
        prompt = f"""Please provide a concise summary of the following text:

Text to summarize:
{text}

Summary (aim for 2-3 paragraphs that capture the key points):"""
        
        return await self.call_model(prompt, task_id, db_manager)
    
    async def call_model(self, prompt, task_id, db_manager):
        """Call the configured model with the prompt"""
        db_manager.add_log(task_id, "Model Call", f"Calling {self.model_type} model")
        
        try:
            if self.model_type == 'openai':
                return await self.call_openai(prompt)
            elif self.model_type == 'deepseek':
                return await self.call_deepseek(prompt)
            elif self.model_type == 'local':
                return await self.call_local_model(prompt)
            else:
                return "Model type not supported."
                
        except Exception as e:
            db_manager.add_log(task_id, "Model Error", f"Error calling model: {str(e)}")
            return f"Error generating response: {str(e)}"
    
    async def call_openai(self, prompt):
        """Call OpenAI API"""
        response = await openai.ChatCompletion.acreate(
            model=self.model_config.get('model', 'gpt-3.5-turbo'),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=self.model_config.get('max_tokens', 1000),
            temperature=self.model_config.get('temperature', 0.7)
        )
        return response.choices[0].message.content
    
    async def call_deepseek(self, prompt):
        """Call DeepSeek API"""
        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": self.model_config.get('model', 'deepseek-chat'),
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.model_config.get('max_tokens', 1000),
            "temperature": self.model_config.get('temperature', 0.7)
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=data) as response:
                if response.status == 200:
                    result = await response.json()
                    return result['choices'][0]['message']['content']
                else:
                    return f"DeepSeek API error: {response.status}"
    
    async def call_local_model(self, prompt):
        """Call local Ollama model"""
        try:
            # Get endpoint from model config, default to standard Ollama endpoint
            endpoint = self.model_config.get('endpoint', 'http://localhost:11434/api/generate')
            
            # Get model name from config, default to available model
            model_name = self.model_config.get('model', 'llama3.2:1b')
            
            # Prepare Ollama API request
            payload = {
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": self.model_config.get('max_tokens', 1000),
                    "temperature": self.model_config.get('temperature', 0.7)
                }
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(endpoint, json=payload, timeout=60) as response:
                    if response.status == 200:
                        result = await response.json()
                        return result.get('response', 'No response from model')
                    else:
                        error_text = await response.text()
                        return f"Ollama API error (HTTP {response.status}): {error_text}"
                        
        except asyncio.TimeoutError:
            return "Request timed out. Please check if Ollama is running on localhost:11434"
        except aiohttp.ClientConnectorError:
            return "Cannot connect to Ollama. Please ensure Ollama is running on localhost:11434"
        except Exception as e:
            return f"Error calling local model: {str(e)}"
