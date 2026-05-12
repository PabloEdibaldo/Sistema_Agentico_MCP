# Sistema MCP PostgreSQL - Arquitectura Completa

## 📋 Tabla de Contenidos
1. [Overview del Sistema](#overview-del-sistema)
2. [Arquitectura MCP](#arquitectura-mcp)
3. [Flujo de Datos](#flujo-de-datos)
4. [Context Management](#context-management)
5. [Validación de SQL](#validación-de-sql)
6. [Arquitectura A2A](#arquitectura-a2a)
7. [Escalabilidad](#escalabilidad)

---

## Overview del Sistema

Este sistema implementa el **Model Context Protocol (MCP)** para conectar un LLM (Claude, GPT-4, etc.) directamente con una base de datos PostgreSQL. El objetivo principal es permitir que un agente ejecute operaciones de lectura y escritura de forma segura, inteligente y escalable.

### Características Principales

✅ **Protocolo MCP 1.0** completo  
✅ **Pool de conexiones** a PostgreSQL  
✅ **Validación de SQL** multi-capa contra inyecciones  
✅ **Context Management** inteligente para optimizar tokens  
✅ **Arquitectura A2A** para múltiples agentes  
✅ **Auditoría y Logging** completos  
✅ **Manejo de errores** robusto  

---

## Arquitectura MCP

### Estructura del Protocolo

```
Cliente (LLM) ──┐
                ├─→ [Servidor MCP] ──→ [PostgreSQL]
CLI/Bot ────────┘                └─→ [Context Manager]
                                 └─→ [Validator]

PROTOCOLO JSON-RPC 2.0
```

### Componentes Principales

#### 1. **MCPServer** (`server.py`)
Implementa el protocolo MCP y gestiona la comunicación.

**Responsabilidades:**
- Recibir mensajes de clientes
- Registrar y ejecutar tools
- Validar parámetros
- Retornar respuestas JSON-RPC

**Métodos clave:**
```python
handle_initialize()           # Inicialización del protocolo
handle_tools_list()          # Listar tools disponibles
handle_tool_call()           # Ejecutar un tool
handle_resources_list()      # Listar recursos
handle_resource_read()       # Leer recurso
```

#### 2. **DatabaseManager** (`database.py`)
Gestiona el pool de conexiones y ejecución de queries.

**Features:**
- `SimpleConnectionPool` de psycopg2
- Context managers para transacciones
- Métodos seguros para SELECT/INSERT/UPDATE
- Introspección de esquemas

```python
db_manager.get_connection()      # Context manager
db_manager.execute_query()       # SELECT
db_manager.execute_update()      # INSERT/UPDATE
db_manager.get_table_schema()    # Introspección
```

#### 3. **SQLValidator** (`tools/query_validator.py`)
Valida consultas SQL antes de ejecutarlas.

**Capas de Seguridad:**
1. Detección de palabras clave peligrosas
2. Búsqueda de patrones de inyección
3. Parsing con `sqlparse`
4. Validación de tabla permitida

```python
sql_validator.validate_read_query()   # Para SELECT
sql_validator.validate_write_query()  # Para INSERT/UPDATE
```

#### 4. **ContextManager** (`context_manager.py`)
Optimiza la ventana de contexto para el LLM.

**Estrategias:**
- Inferencia de tablas relevantes
- Caché de esquemas
- Control de tokens
- Optimización por agente

```python
context_manager.get_relevant_schemas()
context_manager.optimize_for_agent()
context_manager.estimate_tokens()
```

---

## Flujo de Datos

### Flujo 1: Lectura de Datos

```
LLM Query
   ↓
Servidor MCP recibe: {tool: "read_data", params: {...}}
   ↓
MCPServer.handle_tool_call()
   ↓
SQLValidator.validate_read_query()
   ↓ (Si válido)
DatabaseManager.execute_query()
   ↓
PostgreSQL
   ↓
Resultado → LLM
```

### Flujo 2: Escritura de Datos

```
LLM Action
   ↓
Servidor MCP recibe: {tool: "write_data", params: {...}}
   ↓
MCPServer.handle_tool_call()
   ↓
SQLValidator.validate_write_query()
   ↓ (Si válido)
DatabaseManager.execute_update()
   ↓
PostgreSQL (TRANSACTION)
   ↓
Commit/Rollback
   ↓
Resultado → LLM
```

### Flujo 3: Context Optimization (A2A)

```
Agente A
   ↓
Solicita: {tool: "get_optimized_context", agent_id: "agent-1"}
   ↓
ContextManager.get_relevant_schemas(task_description)
   ↓
Infiere tablas relevantes
   ↓
Caché → Obtiene esquemas
   ↓
Estima tokens utilizados
   ↓
Retorna solo esquemas relevantes → Agente A
   
[Paralelo] Agente B recibe su propio contexto optimizado
```

---

## Context Management

### Problema Resuelto

Los LLMs tienen una ventana de contexto limitada (4K, 8K, 100K, etc.). Enviar esquemas de **todas** las tablas satura rápidamente este contexto.

**Solución: Context Manager Inteligente**

### Algoritmo de Optimización

```python
1. INPUT: task_description = "Consultar usuarios por edad"

2. INFERENCIA:
   - Buscar palabras clave en la descripción
   - Identificar tabla "usuarios"
   - Encontrar tablas relacionadas

3. CONTROL DE TOKENS:
   - Cada schema ≈ 500 tokens (estimación)
   - max_context = 8000 tokens
   - max_schemas = 8000 / 500 = ~16 tablas

4. PRIORIZACIÓN:
   - Usar frecuencia de acceso histórica
   - Favorecer tablas pequeñas (menos tokens)
   - Ordenar por relevancia

5. OUTPUT: Dict[tabla_name, schema]
```

### Ejemplo Práctico

```python
# Escenario: Agente necesita procesar datos de usuarios

from mcp_server.context_manager import context_manager

# ✗ ANTES (Sin optimización)
all_schemas = db_manager.list_all_tables()  # 50 tablas
# Envía esquemas de todas 50 tablas → ~25,000 tokens → ¡SATURADO!

# ✓ DESPUÉS (Con optimización)
task_desc = "Obtener usuarios activos en el último mes"
optimized = context_manager.get_relevant_schemas(task_desc)
# Retorna solo: usuarios, logs, métricas → ~1,500 tokens → ¡EFICIENTE!
```

### Token Estimation

```
Formula:
  tokens_estimados = (len(schema_string) / 4)
  
Promedio por tabla:
  - Tabla pequeña (2-5 cols): ~100 tokens
  - Tabla mediana (5-15 cols): ~300 tokens
  - Tabla grande (15+ cols): ~800+ tokens
  
Ejemplo:
  tokens_disponibles = 8000
  tokens_overhead = 1000 (instrucciones del agent)
  tokens_para_schemas = 7000
  max_tablas = 7000 / 500 ≈ 14 tablas
```

### Caché y Frecuencia

```python
class ContextManager:
    cached_schemas: Dict[str, Dict]              # Caché de esquemas
    table_usage_frequency: Dict[str, int]        # Contador de accesos
    
    # Las tablas más frecuentes se priorizan en futuras llamadas
    # Esto mejora el rendimiento iterativo del agente
```

---

## Validación de SQL

### Amenazas Prevenidas

#### 1. **SQL Injection Clásica**

```sql
-- ✗ VULNERABILIDAD
SELECT * FROM usuarios WHERE id = '1 OR 1=1'

-- ✓ PREVENIDA por:
sql_validator._check_injection_patterns("1 OR 1=1")
# Detecta patrón: ('1'\s*=\s*'1) → RECHAZADO
```

#### 2. **UNION-based Injection**

```sql
-- ✗ VULNERABILIDAD
SELECT * FROM usuarios UNION SELECT * FROM admin_users

-- ✓ PREVENIDA por:
sql_validator._check_injection_patterns("UNION")
# Detecta patrón: (UNION.*SELECT) → RECHAZADO
```

#### 3. **Comentarios SQL**

```sql
-- ✗ VULNERABILIDAD
SELECT * FROM usuarios -- DROP TABLE logs;

-- ✓ PREVENIDA por:
sql_validator.validate_read_query("SELECT * FROM...")
# Detecta patrón: (--\s*) → RECHAZADO
```

#### 4. **Procedimientos de Sistema**

```sql
-- ✗ VULNERABILIDAD
EXEC xp_cmdshell 'whoami';

-- ✓ PREVENIDA por:
sql_validator.DANGEROUS_KEYWORDS = {'xp_', 'sp_', 'EXEC', ...}
```

### Capas de Validación

```
CAPA 1: Validación de Patrones
├─ Detectar comentarios SQL
├─ Detectar caracteres especiales
└─ Detectar patrones de inyección conocidos

CAPA 2: Análisis de Palabras Clave
├─ Solo permitir SELECT para lectura
├─ Solo permitir INSERT/UPDATE para escritura
├─ Bloquear DROP, TRUNCATE, ALTER, etc.
└─ Bloquear procedimientos de sistema

CAPA 3: Parsing con sqlparse
├─ Parsear la estructura SQL
├─ Validar sintaxis correcta
└─ Extraer tabla destino

CAPA 4: Validación de Tabla Permitida
├─ Verificar que la tabla existe
├─ Verificar que está en la lista blanca
└─ Verificar permisos del usuario

SALIDA: (True, "Válido") o (False, "Razón del rechazo")
```

### Ejemplo de Validación

```python
# ✓ Válido
is_valid, msg = sql_validator.validate_read_query(
    "SELECT name, email FROM usuarios WHERE id = %s"
)
# (True, "Consulta válida")

# ✗ Inválido (comentario SQL)
is_valid, msg = sql_validator.validate_read_query(
    "SELECT * FROM usuarios -- DROP TABLE logs;"
)
# (False, "Patrón de inyección detectado: --\s*")

# ✗ Inválido (palabra clave peligrosa)
is_valid, msg = sql_validator.validate_read_query(
    "DROP TABLE usuarios;"
)
# (False, "Palabra clave peligrosa detectada: DROP")
```

---

## Arquitectura A2A

### ¿Qué es A2A?

**Agent-to-Agent (A2A)** es una arquitectura donde múltiples agentes especializados trabajan en coordinación, cada uno recibiendo contexto optimizado para su rol específico.

### Diseño A2A del Sistema

```
┌─────────────────────────────────────────────────────────┐
│                   ORQUESTADOR A2A                        │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │  Analytics   │  │  Validator   │  │  Reporter    │   │
│  │   Agent      │  │   Agent      │  │   Agent      │   │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘   │
│         │                 │                  │            │
│  ┌──────v─────────────────v──────────────────v──────┐   │
│  │         MCP Server (Servidor Central)             │   │
│  └──────────────────────────────────────────────────┘   │
│         ↓                                                 │
│  ┌──────────────────────────────────────────────────┐   │
│  │      Context Manager (Optimización)              │   │
│  │    - Cache de esquemas                           │   │
│  │    - Estimación de tokens                        │   │
│  │    - Inferencia de relevancia                    │   │
│  └──────────────────────────────────────────────────┘   │
│         ↓                                                 │
│  ┌──────────────────────────────────────────────────┐   │
│  │      Pool de Conexiones PostgreSQL               │   │
│  │    - Soporte para múltiples conexiones           │   │
│  │    - Transacciones aisladas                      │   │
│  └──────────────────────────────────────────────────┘   │
│         ↓                                                 │
│         PostgreSQL Database                              │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

### Ventajas de la Arquitectura A2A

| Aspecto | Beneficio |
|--------|-----------|
| **Especialización** | Cada agente enfocado en una tarea |
| **Escalabilidad** | Agregar agentes sin reescribir |
| **Eficiencia** | Contexto optimizado por rol |
| **Paralelización** | Múltiples agentes concurrentes |
| **Mantenibilidad** | Cambios locales, sin impacto global |

### Ejemplo de Coordinación A2A

```python
# 4 agentes especializados
agent_analytics = Agent(
    id="analytics-agent",
    role="Analista",
    preferred_tables=["usuarios", "transacciones", "métricas"]
)

agent_validator = Agent(
    id="validator-agent",
    role="Validador",
    preferred_tables=["usuarios", "logs"]
)

agent_reporter = Agent(
    id="reporter-agent",
    role="Reportero",
    preferred_tables=["reportes", "usuarios"]
)

# Cada agente recibe su propio contexto optimizado
for agent in [agent_analytics, agent_validator, agent_reporter]:
    result = mcp_server.handle_tool_call(
        tool_name="get_optimized_context",
        params={
            "agent_id": agent.id,
            "task_description": f"Procesar datos para {agent.role}",
            "preferred_tables": agent.preferred_tables
        }
    )
    # agent_analytics recibe ~1500 tokens
    # agent_validator recibe ~800 tokens
    # agent_reporter recibe ~1000 tokens
    # TOTAL: ~3300 tokens (vs ~25000 sin optimización)
```

### Comunicación Inter-Agente

```
┌────────────────────┐
│  Agente A          │
│ (Data Extractor)   │
└─────────┬──────────┘
          │ read_data(usuarios)
          ↓
    ┌─────────────────┐
    │   MCP Server    │
    │                 │
    │ - Registra A    │
    │ - Ejecuta tool  │
    │ - Almacena log  │
    └─────────────────┘
          ↓ Resultado + Log
┌────────────────────┐
│  Agente B          │
│ (Data Processor)   │  ← Puede acceder a logs de A via get_resource
└─────────────────────┘
```

---

## Escalabilidad

### Estrategias de Escalado

#### 1. **Horizontal: Múltiples Servidores MCP**

```
┌─────────────────────────────────────────┐
│           Load Balancer (nginx)          │
├─────────────────────────────────────────┤
│                                           │
│  MCP-1 ←→ DB-1 (usuarios, transacciones) │
│  MCP-2 ←→ DB-2 (logs, métricas)         │
│  MCP-3 ←→ DB-3 (reportes)               │
│                                           │
│  Shared: Redis Cache de esquemas        │
│                                           │
└─────────────────────────────────────────┘

// Pros: Verdadera paralelización
// Cons: Complejidad de sincronización
```

#### 2. **Vertical: Optimización de Recursos**

```python
# Pool de conexiones más grande
db_config = DatabaseConfig(
    pool_size=20,      # Aumentar de 5
    max_overflow=50,   # Permitir overflow temporal
)

# Caché distribuida (Redis)
class DistributedContextManager:
    def __init__(self):
        self.redis = redis.Redis()
        self.cache_ttl = 3600  # 1 hora
    
    def cache_schema(self, table: str, schema: Dict):
        self.redis.setex(
            f"schema:{table}",
            self.cache_ttl,
            json.dumps(schema)
        )
```

#### 3. **Temporal: Asincronía**

```python
# Usar asyncio para operaciones no-bloqueantes
async def handle_parallel_agents():
    tasks = [
        asyncio.create_task(agent_a.process()),
        asyncio.create_task(agent_b.process()),
        asyncio.create_task(agent_c.process()),
    ]
    results = await asyncio.gather(*tasks)
    return results
```

### Límites Observados

| Componente | Límite | Acción |
|-----------|--------|--------|
| Pool de conexiones | 20-50 | Aumentar `pool_size` |
| Caché de esquemas | 1GB | Usar Redis distribuido |
| Mensajes/minuto | 1000 | Load balancer + más MCP |
| Tokens/contexto | 8000 | Usar `context_manager` |

### Recomendaciones para Producción

```python
# 1. Usar connection pooling de nivel empresa
connection_string = "postgresql://..."
engine = sqlalchemy.create_engine(
    connection_string,
    poolclass=QueuePool,
    pool_size=30,
    max_overflow=60,
    pool_recycle=3600,
    pool_pre_ping=True
)

# 2. Implementar caché distribuida
from redis import Redis
redis_cache = Redis(host='redis-cluster', db=0)

# 3. Logging distribuido
import logging
from pythonjsonlogger import jsonlogger
handler = logging.StreamHandler()
formatter = jsonlogger.JsonFormatter()
handler.setFormatter(formatter)
logger.addHandler(handler)  # Compatible con ELK/Datadog

# 4. Monitoreo
from prometheus_client import Counter, Histogram
tool_calls = Counter('mcp_tool_calls_total', 'Total tool calls')
tool_duration = Histogram('mcp_tool_duration_seconds', 'Tool duration')

# 5. Circuit breaker para DB
from circuitbreaker import circuit
@circuit(failure_threshold=5, recovery_timeout=60)
def db_execute_query(*args, **kwargs):
    return db_manager.execute_query(*args, **kwargs)
```

---

## Resumen

Este sistema MCP implementa:

✅ **Protocolo MCP 1.0** completo y escalable  
✅ **Context Management** inteligente para maximizar eficiencia  
✅ **Validación de SQL** multi-capa contra inyecciones  
✅ **Arquitectura A2A** para coordinación de múltiples agentes  
✅ **Diseño listo para producción** con pooling, caché y logging  

El resultado es un **sistema robusto, seguro y escalable** para conectar LLMs con bases de datos complejas.
