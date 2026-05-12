# Integración con LLMs - Guía Rápida

## 🤖 Anthropic Claude

### Instalación

```bash
pip install anthropic
```

### Integración Básica

```python
from mcp_server.server import mcp_server
from anthropic import Anthropic

client = Anthropic()

# Obtener lista de tools desde MCP Server
mcp_tools = [
    {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.input_schema
    }
    for tool in mcp_server.tools.values()
]

# Conversación con el agente
messages = [
    {
        "role": "user",
        "content": "¿Cuáles son los 5 usuarios más recientes en la base de datos?"
    }
]

response = client.messages.create(
    model="claude-3-opus-20240229",
    max_tokens=1024,
    tools=mcp_tools,
    messages=messages
)

# Procesar respuesta
print(response.content)

# Si Claude quiere usar un tool, ejecutarlo
for content_block in response.content:
    if content_block.type == "tool_use":
        tool_name = content_block.name
        tool_params = content_block.input
        
        result = mcp_server.handle_tool_call(
            tool_name=tool_name,
            params=tool_params,
            agent_id="claude-agent"
        )
        
        print(f"Tool: {tool_name}")
        print(f"Resultado: {result}")
```

### Ejemplo Completo: Chatbot Analítico

```python
from anthropic import Anthropic
from mcp_server.server import mcp_server

def create_analytics_agent():
    client = Anthropic()
    
    # System prompt para Claude
    system_prompt = """
    Eres un asistente analítico especializado en consultas de base de datos.
    
    Tienes acceso a los siguientes tools:
    - read_data: Para leer información de tablas
    - write_data: Para insertar/actualizar datos
    - get_table_info: Para ver estructura de tablas
    - list_tables: Para ver qué tablas hay disponibles
    
    Siempre que necesites hacer una consulta:
    1. Primero lista las tablas disponibles si no sabes qué hay
    2. Obtén el esquema de la tabla que necesitas
    3. Ejecuta la lectura/escritura necesaria
    4. Analiza los resultados y presenta al usuario
    
    Sé cauteloso con operaciones de escritura - siempre confirma con el usuario.
    """
    
    # Obtener tools del MCP Server
    mcp_tools = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema
        }
        for tool in mcp_server.tools.values()
    ]
    
    conversation_history = []
    
    def agent_loop(user_input):
        # Agregar input del usuario
        conversation_history.append({
            "role": "user",
            "content": user_input
        })
        
        # Obtener respuesta de Claude
        response = client.messages.create(
            model="claude-3-opus-20240229",
            max_tokens=1024,
            system=system_prompt,
            tools=mcp_tools,
            messages=conversation_history
        )
        
        # Procesar respuesta
        final_response = ""
        
        for content_block in response.content:
            if hasattr(content_block, 'text'):
                final_response += content_block.text
            
            elif content_block.type == "tool_use":
                tool_name = content_block.name
                tool_params = content_block.input
                
                print(f"\n🔧 Ejecutando: {tool_name}...")
                
                # Ejecutar tool en MCP Server
                result = mcp_server.handle_tool_call(
                    tool_name=tool_name,
                    params=tool_params,
                    agent_id="claude-analytics"
                )
                
                # Agregar resultado a historial para que Claude lo vea
                conversation_history.append({
                    "role": "user",
                    "content": f"Resultado de {tool_name}: {result}"
                })
        
        # Guardar respuesta de Claude
        conversation_history.append({
            "role": "assistant",
            "content": final_response
        })
        
        return final_response
    
    return agent_loop

# Uso
agent = create_analytics_agent()

print("💬 Asistente Analítico (escribe 'salir' para terminar)")
while True:
    user_input = input("\nUsuario: ")
    if user_input.lower() == 'salir':
        break
    
    response = agent(user_input)
    print(f"\n🤖 Asistente: {response}")
```

---

## 🟡 OpenAI GPT-4

### Instalación

```bash
pip install openai
```

### Integración Básica

```python
from mcp_server.server import mcp_server
from openai import OpenAI

client = OpenAI()

# Convertir tools MCP a formato OpenAI
def mcp_tool_to_openai(mcp_tool):
    return {
        "type": "function",
        "function": {
            "name": mcp_tool.name,
            "description": mcp_tool.description,
            "parameters": mcp_tool.input_schema
        }
    }

openai_tools = [
    mcp_tool_to_openai(tool)
    for tool in mcp_server.tools.values()
]

# Conversación
messages = [
    {
        "role": "user",
        "content": "¿Cuántas transacciones tenemos en total?"
    }
]

response = client.chat.completions.create(
    model="gpt-4",
    tools=openai_tools,
    messages=messages
)

# Procesar respuesta
for choice in response.choices:
    if choice.message.tool_calls:
        for tool_call in choice.message.tool_calls:
            tool_name = tool_call.function.name
            tool_params = tool_call.function.arguments
            
            result = mcp_server.handle_tool_call(
                tool_name=tool_name,
                params=tool_params,
                agent_id="gpt4-agent"
            )
            
            print(f"Resultado: {result}")
```

---

## 🔌 Integración con LangChain

Para flujos más complejos:

```bash
pip install langchain-openai langchain
```

```python
from langchain_openai import ChatOpenAI
from langchain.agents import Tool, initialize_agent, AgentType
from mcp_server.server import mcp_server

# Convertir MCP tools a LangChain Tools
def create_langchain_tools():
    tools = []
    
    for tool_name, implementation in mcp_server.tool_implementations.items():
        langchain_tool = Tool(
            name=tool_name,
            func=lambda **kwargs: mcp_server.handle_tool_call(
                tool_name=tool_name,
                params=kwargs
            ),
            description=mcp_server.tools[tool_name].description
        )
        tools.append(langchain_tool)
    
    return tools

# Crear agente
llm = ChatOpenAI(model="gpt-4")
tools = create_langchain_tools()

agent = initialize_agent(
    tools,
    llm,
    agent=AgentType.OPENAI_FUNCTIONS,
    verbose=True
)

# Ejecutar
result = agent.run("Obtén información de los últimos usuarios registrados")
print(result)
```

---

## 🧠 Integración con LlamaIndex

```bash
pip install llama-index
```

```python
from llama_index.agent import AgentRunner
from mcp_server.server import mcp_server

# Crear tools para LlamaIndex
llama_tools = [
    {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": {
                "type": "object",
                "properties": {
                    prop: {"type": "string"}
                    for prop in tool.input_schema.get("properties", {}).keys()
                }
            }
        }
    }
    for tool in mcp_server.tools.values()
]

# Usar con LlamaIndex
agent = AgentRunner.from_llm(
    llm=llm,
    tools=llama_tools,
    verbose=True
)

response = agent.chat("Analiza los datos de usuarios")
print(response)
```

---

## 📊 Ejemplo: Dashboard de Análisis

Combinar múltiples herramientas para crear un dashboard agentico:

```python
from anthropic import Anthropic
from mcp_server.server import mcp_server

class AnalyticsDashboard:
    def __init__(self):
        self.client = Anthropic()
        self.data_cache = {}
    
    def analyze_metrics(self):
        """Analizar métricas clave"""
        system = """
        Eres un analista de datos. Tu tarea es:
        1. Obtener el número total de usuarios
        2. Obtener el número total de transacciones
        3. Calcular valores promedios y totales
        4. Generar un resumen ejecutivo
        """
        
        response = self.client.messages.create(
            model="claude-3-opus-20240229",
            max_tokens=1024,
            system=system,
            tools=[
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.input_schema
                }
                for tool in mcp_server.tools.values()
            ],
            messages=[
                {
                    "role": "user",
                    "content": "Necesito un análisis completo de la base de datos"
                }
            ]
        )
        
        # Procesar respuesta
        for block in response.content:
            if hasattr(block, 'text'):
                return block.text
    
    def generate_report(self, query):
        """Generar reporte personalizado"""
        response = self.client.messages.create(
            model="claude-3-opus-20240229",
            max_tokens=2048,
            messages=[
                {
                    "role": "user",
                    "content": query
                }
            ]
        )
        
        return response.content[0].text

# Uso
dashboard = AnalyticsDashboard()
metrics = dashboard.analyze_metrics()
print("📊 Análisis de Métricas")
print(metrics)
```

---

## ✨ Best Practices

### 1. **Manejo de Errores**

```python
try:
    result = mcp_server.handle_tool_call(
        tool_name="read_data",
        params={"table_name": "usuarios"}
    )
    
    if not result.get("result", {}).get("success"):
        print(f"Error: {result['result']['message']}")
except Exception as e:
    print(f"Excepción: {e}")
```

### 2. **Contexto Optimizado**

```python
# Siempre usar contexto optimizado para A2A
result = mcp_server.handle_tool_call(
    tool_name="get_optimized_context",
    params={
        "agent_id": agent_id,
        "task_description": "Consultar datos de usuarios",
        "preferred_tables": ["usuarios"]  # ESPECIFICAR
    }
)
```

### 3. **Auditoría y Logging**

```python
# Ver historial de operaciones
status = mcp_server.get_server_status()
print(f"Mensajes procesados: {status['message_history_size']}")

# Habilitar logging
from mcp_server.config import server_config
server_config.enable_query_logging = True
```

### 4. **Transacciones Seguras**

```python
# Para operaciones críticas, siempre validar
result = mcp_server.handle_tool_call(
    tool_name="write_data",
    params={
        "table_name": "usuarios",
        "operation": "UPDATE",
        "data": {"email": "new@example.com"},
        "where_clause": "id = 1"
    }
)

if result.get("result", {}).get("success"):
    print(f"✓ {result['result']['rows_affected']} filas actualizadas")
```

---

## 🔗 Recursos

- [Anthropic Docs](https://docs.anthropic.com/)
- [OpenAI API](https://platform.openai.com/docs/)
- [LangChain](https://python.langchain.com/)
- [MCP Spec](https://modelcontextprotocol.io/)

