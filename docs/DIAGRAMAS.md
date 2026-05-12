# Diagramas del Sistema MCP PostgreSQL

## 1. Arquitectura General del Sistema

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                     CLIENTES EXTERNOS                         ┃
┃  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        ┃
┃  │  Claude 3.X  │  │   GPT-4      │  │  Other LLM   │        ┃
┃  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘        ┃
┗━━━━━━━━┃━━━━━━━━━━━━━━━━━┃━━━━━━━━━━━━━━━━┃━━━━━━━━━━━━┛
         │                 │                 │
         │  JSON-RPC 2.0   │  JSON-RPC 2.0   │  JSON-RPC 2.0
         │                 │                 │
┏━━━━━━━┃━━━━━━━━━━━━━━━━━┃━━━━━━━━━━━━━━━━┃━━━━━━━━━━━━┓
┃        └─────────────────┴─────────────────┘              ┃
┃                                                             ┃
┃              ┌─────────────────────────────────────┐      ┃
┃              │   MCP SERVER (Port 8000)           │      ┃
┃              │                                     │      ┃
┃              │  ┌────────────────────────────────┐│      ┃
┃              │  │  Tool Registry                 ││      ┃
┃              │  │  - read_data                   ││      ┃
┃              │  │  - write_data                  ││      ┃
┃              │  │  - get_table_info              ││      ┃
┃              │  │  - list_tables                 ││      ┃
┃              │  │  - get_optimized_context       ││      ┃
┃              │  └────────────────────────────────┘│      ┃
┃              │                                     │      ┃
┃              │  ┌────────────────────────────────┐│      ┃
┃              │  │  Componentes Internos         ││      ┃
┃              │  │  ┌──────────────────────────┐ ││      ┃
┃              │  │  │  SQL Validator (4 capas) │ ││      ┃
┃              │  │  └──────────────────────────┘ ││      ┃
┃              │  │  ┌──────────────────────────┐ ││      ┃
┃              │  │  │  Context Manager        │ ││      ┃
┃              │  │  │  (Optimización de tokens)│ ││      ┃
┃              │  │  └──────────────────────────┘ ││      ┃
┃              │  │  ┌──────────────────────────┐ ││      ┃
┃              │  │  │  Message History        │ ││      ┃
┃              │  │  │  (Auditoría)            │ ││      ┃
┃              │  │  └──────────────────────────┘ ││      ┃
┃              │  └────────────────────────────────┘│      ┃
┃              └─────────────────────────────────────┘      ┃
┃                            │                               ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━┃━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                             │ psycopg2
                             │ (Pool de conexiones)
                             │
                    ┌────────▼─────────┐
                    │  PostgreSQL 12+  │
                    │                  │
                    │  ┌──────────────┐│
                    │  │  Tabla 1     ││
                    │  ├──────────────┤│
                    │  │  Tabla 2     ││
                    │  ├──────────────┤│
                    │  │  Tabla N     ││
                    │  └──────────────┘│
                    │                  │
                    └──────────────────┘
```

---

## 2. Flujo de Procesamiento de Solicitud

```
┌──────────────────────────┐
│  1. LLM envia request    │
│  tool: "read_data"       │
│  params: {...}           │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  2. MCP Server recibe request        │
│  ├─ Parse JSON-RPC                  │
│  ├─ Validar protocolo                │
│  └─ Identificar tool                 │
└────────────┬─────────────────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  3. SQL Validator (4 capas)          │
│  ├─ Capa 1: Patrones peligrosos ✓   │
│  ├─ Capa 2: Palabras clave ✓        │
│  ├─ Capa 3: Parsing SQL ✓           │
│  └─ Capa 4: Tabla permitida ✓       │
└────────────┬─────────────────────────┘
             │
      ✓ VÁLIDO
             │
             ▼
┌──────────────────────────────────────┐
│  4. Database Manager                 │
│  ├─ Obtener conexión del pool        │
│  ├─ Ejecutar query                   │
│  ├─ Procesar resultados              │
│  └─ Retornar conexión al pool        │
└────────────┬─────────────────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  5. Context Manager (si aplica)      │
│  ├─ Estimar tokens usados            │
│  ├─ Cachear esquemas                 │
│  └─ Registrar acceso                 │
└────────────┬─────────────────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  6. Logging & Auditoría              │
│  ├─ Registrar operación              │
│  ├─ Almacenar en historial           │
│  └─ Registrar en logs                │
└────────────┬─────────────────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  7. MCP Server responde              │
│  ├─ Formato: JSON-RPC 2.0            │
│  ├─ Status: success/error            │
│  ├─ Datos: resultado de operación    │
│  └─ Metadata: tokens, duración       │
└────────────┬─────────────────────────┘
             │
             ▼
┌──────────────────────────────────────┐
│  8. LLM recibe respuesta             │
│  ├─ Procesa datos                    │
│  ├─ Genera respuesta al usuario      │
│  └─ (Posible siguiente tool call)    │
└──────────────────────────────────────┘
```

---

## 3. SQL Validation Pipeline

```
Query SQL recibida
        │
        ▼
    ┌───────────────────────┐
    │  CAPA 1: Patrones     │
    │  (Regex patterns)     │
    ├───────────────────────┤
    │ Detecta:              │
    │ • OR '1'='1'          │
    │ • ; DROP              │
    │ • -- comentarios      │
    │ • /* */ comentarios   │
    │ • xp_/sp_             │
    │ • UNION SELECT        │
    └───────────┬───────────┘
        PASA    │   FALLA
                │   ► Error: "Inyección detectada"
                ▼
    ┌───────────────────────┐
    │  CAPA 2: Keywords     │
    │  (Palabra clave)      │
    ├───────────────────────┤
    │ Permitidas:           │
    │ SELECT, FROM, WHERE   │
    │ JOIN, ORDER BY, etc   │
    │                       │
    │ Bloqueadas:           │
    │ DROP, TRUNCATE        │
    │ DELETE, ALTER, EXEC   │
    └───────────┬───────────┘
        PASA    │   FALLA
                │   ► Error: "Keyword peligrosa"
                ▼
    ┌───────────────────────┐
    │  CAPA 3: Parsing      │
    │  (sqlparse)           │
    ├───────────────────────┤
    │ • Verificar sintaxis  │
    │ • Validar estructura  │
    │ • Extraer tabla       │
    │ • Verificar integridad│
    └───────────┬───────────┘
        PASA    │   FALLA
                │   ► Error: "Sintaxis inválida"
                ▼
    ┌───────────────────────┐
    │  CAPA 4: Whitelist    │
    │  (Tabla permitida)    │
    ├───────────────────────┤
    │ • ¿Tabla existe?      │
    │ • ¿En whitelist?      │
    │ • ¿Permiso escritura? │
    └───────────┬───────────┘
        PASA    │   FALLA
                │   ► Error: "Tabla no permitida"
                ▼
    ✅ EJECUTAR QUERY
```

---

## 4. Arquitectura A2A (Agent-to-Agent)

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃              ORQUESTADOR A2A                  ┃
┃  ┌─────────────────────────────────────────┐ ┃
┃  │ Gestor de Agentes                       │ ┃
┃  │ • Registro                              │ ┃
┃  │ • Coordinación                          │ ┃
┃  │ • Distribución de contexto              │ ┃
┃  └─────────────────────────────────────────┘ ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                     │
        ┌────────────┼────────────┬───────────┐
        │            │            │           │
        ▼            ▼            ▼           ▼
    ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
    │Agent 1 │  │Agent 2 │  │Agent 3 │  │Agent N │
    │        │  │        │  │        │  │        │
    │Analítico│  │Validator│  │Reporter│  │Custom  │
    └───┬────┘  └───┬────┘  └───┬────┘  └───┬────┘
        │           │            │           │
        │ ┌─────────┼────────────┼───────────┤
        │ │ Cada agente recibe                │
        │ │ contexto OPTIMIZADO               │
        │ │ solo para su rol                  │
        │ └─────────┬────────────┬───────────┤
        │           │            │           │
        ▼           ▼            ▼           ▼
    ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
    │Contexto│  │Contexto│  │Contexto│  │Contexto│
    │        │  │        │  │        │  │        │
    │tablas: │  │tablas: │  │tablas: │  │tablas: │
    │usuarios│  │usuarios│  │reportes│  │custom  │
    │transac │  │logs    │  │usuarios│  │        │
    │métricas│  │        │  │        │  │        │
    │        │  │        │  │        │  │        │
    │~1500tk │  │~800tk  │  │~1000tk │  │custom  │
    └───┬────┘  └───┬────┘  └───┬────┘  └───┬────┘
        │           │            │           │
        └─────────────┬──────────────────────┘
                      │
                      ▼
        ┌─────────────────────────────┐
        │  MCP Server Central         │
        │  • Ejecuta tools            │
        │  • Valida SQL               │
        │  • Gestiona conexiones      │
        │  • Registra operaciones     │
        └─────────────┬───────────────┘
                      │
                      ▼
        ┌─────────────────────────────┐
        │  PostgreSQL Pool            │
        │  (5-50 conexiones)          │
        └─────────────────────────────┘
```

---

## 5. Context Management - Flujo de Optimización

```
Input: Descripción de tarea del agente
    │
    ▼
┌─────────────────────────────────┐
│  ANÁLISIS DE INTENCIÓN          │
│  ├─ Extraer palabras clave      │
│  ├─ Buscar coincidencias        │
│  │  con nombres de tablas       │
│  └─ Identificar contexto        │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│  BÚSQUEDA DE RELACIONES         │
│  ├─ ForeignKey analysis         │
│  ├─ Identificar dependencias    │
│  └─ Incluir tablas relacionadas │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│  HISTORIAL DE ACCESO            │
│  ├─ Tablas más frecuentes       │
│  ├─ Patrones de uso             │
│  └─ Ordenar por relevancia      │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│  CONTROL DE TOKENS              │
│  ├─ Token limit: 8000           │
│  ├─ Overhead: 1000              │
│  ├─ Disponible: 7000            │
│  ├─ Por schema: ~500 tokens     │
│  └─ Max tablas: ~14             │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│  CACHÉ                          │
│  ├─ ¿Schema en caché?           │
│  │  ├─ SÍ: usar caché (rápido)  │
│  │  └─ NO: obtener de BD        │
│  └─ Almacenar en caché          │
└────────────────┬────────────────┘
                 │
                 ▼
┌─────────────────────────────────┐
│  SELECCIÓN FINAL                │
│  ├─ Ordenar por relevancia      │
│  ├─ Respetar límite de tokens   │
│  ├─ Priorizar más frecuentes    │
│  └─ Retornar schemas            │
└────────────────┬────────────────┘
                 │
                 ▼
Output: Dict con esquemas optimizados
    {
        "usuarios": {...},
        "transacciones": {...},
        ...
    }
```

---

## 6. Ciclo de Vida de una Operación

```
INICIO DEL DÍA
    │
    ▼
┌─────────────────────────────┐
│  MCP Server Inicia          │
│  • Pool de conexiones       │
│  • Context Manager          │
│  • Message history vacío    │
│  • Logging configurado      │
└────────────┬────────────────┘
             │
             ▼
    ┌─────────────────────────┐
    │ Aguardando requests     │
    └────────────┬────────────┘
                 │
    ┌────────────┴───────────────┐
    │ Request #1                 │
    ▼                            │
  (Procesar)                     │
    │                            │
    ▼                            │
  (Validar)                      │
    │                            │
    ▼                            │
  (Ejecutar)                     │
    │                            │
    ▼                            │
  (Responder)                    │
    │                            │
    ├─ En historial              │
    ├─ Actualizar caché          │
    └─ Logging                   │
                                 │
            Request #2, #3, ... │
                                 │
                                 ▼
                         (Continuar)
                                 │
                                 ▼
                         Cada X horas
                                 │
                    ┌────────────────────┐
                    │  Mantenimiento      │
                    │  • Limpiar caché    │
                    │  • Rotación logs    │
                    │  • Estadísticas     │
                    └────────────────────┘
                                 │
                    Cuando se cierra servidor
                                 │
                    ┌────────────────────┐
                    │  Shutdown graceful  │
                    │  • Cerrar conexiones│
                    │  • Guardar estado   │
                    │  • Logs finales     │
                    └────────────────────┘
```

---

## 7. Cargas de Trabajo - Rendimiento

```
Escenario 1: Consulta Simple
Time: ~100ms
Query: SELECT * FROM usuarios WHERE id = 1
├─ Validación: 2ms
├─ Ejecución: 80ms
├─ Serialización: 18ms
└─ Status: ✓ Rápido


Escenario 2: Consulta Compleja
Time: ~300ms
Query: SELECT DISTINCT u.*, COUNT(*) FROM usuarios u 
       JOIN transacciones t ON u.id = t.user_id
       GROUP BY u.id ORDER BY COUNT(*) DESC LIMIT 100
├─ Validación: 5ms
├─ Ejecución: 250ms
├─ Serialización: 45ms
└─ Status: ✓ Aceptable


Escenario 3: Múltiples Agentes Paralelos
┌─ Agent 1: ~100ms
├─ Agent 2: ~100ms  ─┐
├─ Agent 3: ~100ms  ─┼─> Total: ~150ms (no secuencial)
└─ Agent 4: ~100ms  ─┘
   Status: ✓ Escalable


Escenario 4: Operación de Escritura
Time: ~200ms
Operation: INSERT INTO usuarios (nombre, email) VALUES (...)
├─ Validación: 3ms
├─ Transacción: 150ms
├─ Commit: 30ms
├─ Serialización: 17ms
└─ Status: ✓ Seguro


Escenario 5: Inyección Bloqueada
Time: ~5ms (¡Rechazado temprano!)
Query: SELECT * FROM users WHERE id = 1 OR '1'='1'
├─ Capa 1 (Patrones): 2ms ► DETECTADO
├─ Resultado: RECHAZADO
└─ Status: ✓ Seguro
```

---

## 8. Stack de Tecnología

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃  LAYER 1: LLM Clients           ┃
┃  • Claude (Anthropic)           ┃
┃  • GPT-4 (OpenAI)               ┃
┃  • Otros LLMs                   ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
             ▲
             │ JSON-RPC
             │
┏━━━━━━━━━━━━┃━━━━━━━━━━━━━━━━━━━━┓
┃            │ Python             ┃
┃  ┌─────────┴──────────────────┐ ┃
┃  │  MCP Server Core           │ ┃
┃  │  • server.py (450+ LOC)    │ ┃
┃  │  • config.py               │ ┃
┃  │  • tools/ package          │ ┃
┃  │  • context_manager.py      │ ┃
┃  └─────────┬──────────────────┘ ┃
┃            │                    ┃
┃  ┌─────────▼──────────────────┐ ┃
┃  │  Dependencias Python       │ ┃
┃  │  • psycopg2 (DB driver)    │ ┃
┃  │  • sqlparse (SQL parser)   │ ┃
┃  │  • pydantic (validation)   │ ┃
┃  │  • anthropic SDK           │ ┃
┃  │  • openai SDK (opcional)   │ ┃
┃  └────────────────────────────┘ ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
             ▲
             │ psycopg2
             │
┏━━━━━━━━━━━━┃━━━━━━━━━━━━━━━━━━━━┓
┃            │ PostgreSQL         ┃
┃            │ • Connection Pool  ┃
┃            │ • Transaction Mgmt  ┃
┃  ┌─────────▼──────────────────┐ ┃
┃  │  Data Layer                │ ┃
┃  │  • Tablas                  │ ┃
┃  │  • Índices                 │ ┃
┃  │  • Triggers (opcional)     │ ┃
┃  └────────────────────────────┘ ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
```

---

**Última actualización:** Mayo 2026  
**Diagramas creados con ASCII art**  
**Para versión visual, ver documentos en /docs/**
