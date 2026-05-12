# Context Management - Guía Detallada

## 📌 Introducción

El **Context Management** es el corazón de la eficiencia en sistemas MCP. Los LLMs tienen ventanas de contexto limitadas (4K-100K tokens), y enviar información innecesaria reduce drásticamente su capacidad de razonamiento.

## Problema: Context Explosion

### Escenario sin optimización

```
Base de datos con 100 tablas
Cada tabla promedio: 500 tokens de esquema
Total de tokens: 100 * 500 = 50,000 tokens

Ventana del LLM: 8,000 tokens disponibles
Datos ya usados: Prompt del usuario (1,000 tokens)
Esquemas recibidos: 50,000 tokens

RESULTADO: 49,000 tokens EXCEDIDOS 😱
```

### Solución: Context Manager

```
Analizar: ¿Qué tablas necesita realmente?
         ├─ Búsqueda de palabras clave
         ├─ Histórico de accesos
         └─ Tablas relacionadas

Retornar: Solo esquemas relevantes
         ├─ Estimación: 3 tablas = 1,500 tokens
         ├─ Disponible: 6,500 tokens
         └─ PERFECTO ✓
```

## Arquitectura del Context Manager

```python
┌────────────────────────────────────────────┐
│        ContextManager                      │
├────────────────────────────────────────────┤
│                                             │
│  cached_schemas: Dict[str, Dict]           │
│  ├─ tabla_usuarios: {id: int, ...}        │
│  ├─ tabla_transacciones: {...}            │
│  └─ tabla_logs: {...}                     │
│                                             │
│  table_usage_frequency: Dict[str, int]     │
│  ├─ usuarios: 45 accesos                   │
│  ├─ transacciones: 32 accesos              │
│  └─ logs: 8 accesos                        │
│                                             │
│  estimate_tokens(text) → int               │
│  get_relevant_schemas() → Dict             │
│  _infer_relevant_tables() → List[str]      │
│  optimize_for_agent() → Dict               │
│                                             │
└────────────────────────────────────────────┘
```

## Algoritmo de Inferencia

### Paso 1: Extracción de palabras clave

```python
task_desc = "Obtener listado de usuarios activos en el último mes"

Palabras encontradas:
├─ usuarios (coincide con tabla "usuarios") ✓
├─ activos (posible columna)
└─ mes (contexto temporal)

Tablas candidatas: ["usuarios"]
```

### Paso 2: Búsqueda de tablas relacionadas

```python
# Considerando relaciones de ForeignKey
usuarios ──[user_id]──> transacciones
usuarios ──[user_id]──> logs

Tablas relacionadas detectadas:
├─ transacciones (si el user necesita "actividad")
└─ logs (si necesita "auditoría")

Tablas candidatas: ["usuarios", "transacciones", "logs"]
```

### Paso 3: Control de Tokens

```python
Límite disponible: 8,000 tokens
Overhead (sistema): 1,000 tokens
Tokens para schemas: 7,000 tokens

Cálculo de costo:
├─ usuarios (15 cols): ~300 tokens
├─ transacciones (20 cols): ~400 tokens
└─ logs (18 cols): ~350 tokens
Total: 1,050 tokens ✓ (4.8% del presupuesto)

Resultado ÓPTIMO: Todas las tablas caben cómodamente
```

### Paso 4: Priorización por frecuencia

```python
Si el presupuesto es limitado:

Frecuencia histórica:
├─ usuarios: 100 accesos (PRIORITARIA)
├─ transacciones: 45 accesos
├─ logs: 10 accesos
└─ reportes: 2 accesos

Orden de inclusión (por relevancia + frecuencia):
1. usuarios (palabra clave + alta frecuencia)
2. transacciones (relación + frecuencia media)
3. logs (relación + baja frecuencia)

Si no hay espacio: Excluir "logs"
```

## Ejemplos Prácticos

### Ejemplo 1: Agente Analítico

```python
# Entrada
task = "Análisis de ingresos por región en Q2"
agent_id = "analytics-001"

# Inferencia
Palabras clave: "ingresos", "región", "Q2"
Tablas detectadas: ingresos, regiones, trimestres
Tablas relacionadas: usuarios, transacciones

# Contexto optimizado
{
    "ingresos": {
        "id": {"type": "int", "nullable": false},
        "cantidad": {"type": "float", "nullable": false},
        "region_id": {"type": "int", "nullable": false},
        "trimestre": {"type": "varchar", "nullable": false}
    },
    "regiones": {
        "id": {"type": "int", "nullable": false},
        "nombre": {"type": "varchar", "nullable": false}
    }
}

# Estadísticas
Tokens utilizados: ~450
Tablas incluidas: 2
Precisión: 95%
```

### Ejemplo 2: Agente de Validación

```python
# Entrada
task = "Validar integridad de datos en tabla usuarios"
agent_id = "validator-001"
preferred_tables = ["usuarios", "logs"]

# Inferencia
Palabras clave: "validar", "integridad", "usuarios"
Tablas detectadas: usuarios
Preferred override: [usuarios, logs]
Tablas relacionadas: auditoría

# Contexto optimizado
{
    "usuarios": { ... },        # Schema completo
    "logs": { ... },            # Schema de auditoría
    "auditoría": { ... }        # Para trazabilidad
}

# Estadísticas
Tokens utilizados: ~650
Tablas incluidas: 3
Precisión: 100%
```

### Ejemplo 3: Agente Generador de Reportes

```python
# Entrada
task = "Generar reporte mensual de actividad"
agent_id = "reporter-001"

# Inferencia
Palabras clave: "reporte", "mensual", "actividad"
Tablas detectadas: reportes, actividad, histórico
Tablas relacionadas: usuarios, transacciones

# Contexto optimizado
{
    "reportes": { ... },        # Definición de reportes
    "actividad": { ... },       # Datos de actividad
    "usuarios": { ... }         # Contexto de usuarios
}

# Estadísticas
Tokens utilizados: ~800
Tablas incluidas: 3
Precisión: 85%
```

## Token Estimation Formula

```
tokens = (caracteres / 4) + (campos * 2) + overhead

Ejemplos reales:

Tabla pequeña (id, nombre):
  Schema: '{"id": {"type": "int"}, "nombre": {"type": "string"}}'
  Length: 52 caracteres
  Tokens: (52 / 4) + (2 * 2) + 10 = 13 + 4 + 10 = ~27 tokens

Tabla mediana (5 campos):
  Tokens estimados: ~150-200 tokens

Tabla grande (20+ campos):
  Tokens estimados: ~500+ tokens

PROMEDIO GENERAL: 350 tokens por tabla
```

## Configuración

### Variables de Entorno

```bash
# .env
MAX_CONTEXT_TOKENS=8000        # Límite máximo del contexto
MIN_CONTEXT_TOKENS=1000        # Espacio mínimo garantizado
MAX_QUERY_COMPLEXITY=5         # Máximo de tablas por consulta
ALLOWED_TABLES_PREFIX=public.  # Prefijo de tablas permitidas
```

### Ajuste Dinámico

```python
# Si la mayoría de consultas usa > 5 tablas
context_manager.max_context_tokens = 12000

# Si el LLM es muy pequeño
context_manager.max_context_tokens = 4000

# Si queremos ser más agresivos con caché
context_manager.tokens_per_schema = 300  # Estimación más baja
```

## Optimizaciones Avanzadas

### 1. Caché Inteligente con TTL

```python
class SmartContextManager(ContextManager):
    def __init__(self):
        super().__init__()
        self.schema_cache_ttl = {}  # {tabla: timestamp}
        self.cache_expiry = 3600    # 1 hora
    
    def get_relevant_schemas(self, query_intent, mentioned_tables):
        # Limpiar caché expirado
        now = time.time()
        expired = [t for t, ts in self.schema_cache_ttl.items()
                  if now - ts > self.cache_expiry]
        for table in expired:
            del self.cached_schemas[table]
        
        return super().get_relevant_schemas(query_intent, mentioned_tables)
```

### 2. Predicción Basada en ML

```python
from sklearn.neighbors import KNeighborsClassifier

class MLContextManager(ContextManager):
    def __init__(self):
        super().__init__()
        self.model = KNeighborsClassifier(n_neighbors=3)
        self.is_trained = False
    
    def predict_relevant_tables(self, task_desc):
        if not self.is_trained:
            return self._infer_relevant_tables(task_desc, [])
        
        # Usar modelo entrenado para predicción más precisa
        features = self._extract_features(task_desc)
        prediction = self.model.predict([features])
        return prediction[0]
```

### 3. Caché Distribuida con Redis

```python
class DistributedContextManager(ContextManager):
    def __init__(self, redis_client):
        super().__init__()
        self.redis = redis_client
    
    def get_relevant_schemas(self, query_intent, mentioned_tables):
        # Buscar en Redis primero (caché distribuida)
        cache_key = f"schemas:{hash(query_intent)}"
        cached = self.redis.get(cache_key)
        
        if cached:
            return json.loads(cached)
        
        # Si no existe, computar y cachear
        schemas = super().get_relevant_schemas(query_intent, mentioned_tables)
        self.redis.setex(cache_key, 3600, json.dumps(schemas))
        
        return schemas
```

## Monitoreo y Métricas

```python
class InstrumentedContextManager(ContextManager):
    def __init__(self):
        super().__init__()
        self.metrics = {
            "calls_total": 0,
            "tokens_used_total": 0,
            "cache_hits": 0,
            "cache_misses": 0
        }
    
    def get_relevant_schemas(self, query_intent, mentioned_tables):
        self.metrics["calls_total"] += 1
        
        start_time = time.time()
        schemas = super().get_relevant_schemas(query_intent, mentioned_tables)
        duration = time.time() - start_time
        
        tokens = self.estimate_tokens(str(schemas))
        self.metrics["tokens_used_total"] += tokens
        
        # Reportar a Prometheus/Datadog
        self.report_metrics(
            duration=duration,
            tokens=tokens,
            table_count=len(schemas)
        )
        
        return schemas
    
    def get_metrics_summary(self):
        return {
            "avg_tokens_per_call": (
                self.metrics["tokens_used_total"] / 
                self.metrics["calls_total"]
            ),
            "hit_rate": (
                self.metrics["cache_hits"] /
                (self.metrics["cache_hits"] + self.metrics["cache_misses"])
            ),
            "total_calls": self.metrics["calls_total"]
        }
```

## Best Practices

✅ **DO:**
- Usar `prefer_tables` cuando sea conocido
- Monitorear `estimate_tokens()` para ajustar límites
- Cachear esquemas de tablas frecuentes
- Limpiar caché regularmente

❌ **DON'T:**
- Enviar esquemas de todas las tablas
- Estimaciones de tokens sin validación
- Ignorar relaciones de ForeignKey
- Cachear indefinidamente sin TTL

## Troubleshooting

| Problema | Causa | Solución |
|----------|-------|----------|
| "Contexto excedido" | Demasiadas tablas | Reducir `max_context_tokens` |
| Esquema no encontrado | Tabla no mencionada explícitamente | Usar `preferred_tables` |
| Falsos positivos | Inferencia débil | Mejorar extracción de palabras clave |
| Caché obsoleto | TTL demasiado largo | Reducir `cache_expiry` |

---

**Conclusión:** El Context Manager es esencial para mantener los agentes operando eficientemente dentro de los límites de contexto del LLM. Con las estrategias descritas, se puede optimizar el 80-90% de las llamadas sin sacrificar precisión.
