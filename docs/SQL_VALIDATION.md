# SQL Validation - Seguridad y Validación

## 🔒 Introducción

La validación de SQL es crítica en sistemas que permiten que LLMs ejecuten consultas directamente. Una única consulta malformada o inyectada puede:

- Exponer datos sensibles
- Modificar/eliminar registros
- Llevar abajo la base de datos
- Violar compliance (GDPR, SOC2, etc.)

Este documento describe las 4 capas de validación implementadas en el sistema MCP.

## Amenazas de Seguridad

### 1. SQL Injection Clásica

```sql
-- Entrada vulnerable
Usuario input: "'; DROP TABLE usuarios; --"

-- Query construida ingenuamente
SELECT * FROM usuarios WHERE id = ''; DROP TABLE usuarios; --'

-- RESULTADO: Tabla eliminada 💥
```

### 2. UNION-based Injection

```sql
-- Entrada maliciosa
Usuario input: "1 UNION SELECT password FROM admin_users"

-- Query result
SELECT id, nombre FROM usuarios WHERE id = 1 
UNION SELECT password FROM admin_users

-- RESULTADO: Credenciales expuestas 😱
```

### 3. Time-based Blind Injection

```sql
-- Entrada maliciosa
Usuario input: "1; WAITFOR DELAY '00:00:05' --"

-- Atacante puede:
-- - Inferir datos mediante timing
-- - Causar DoS
```

### 4. Procedimientos de Sistema

```sql
-- SQL Server
EXEC xp_cmdshell 'whoami';           -- Ejecutar comandos

-- PostgreSQL
CREATE FUNCTION shell(cmd text) RETURNS void;
-- Acceso al sistema operativo
```

---

## Capas de Validación

### Capa 1: Detección de Patrones

Detecta expresiones regulares comunes en ataques:

```python
DANGEROUS_PATTERNS = [
    r"('\s*OR\s*'1'\s*=\s*'1)",      # OR '1'='1
    r"(;.*DROP)",                     # ; DROP
    r"(\*\s*FROM)",                   # * FROM
    r"(--\s*)",                       # SQL comments
    r"(/\*.*\*/)",                    # /* */ comments
    r"(xp_|sp_)",                     # System procedures
    r"(EXEC|EXECUTE)",                # EXEC keyword
    r"(UNION.*SELECT)",               # UNION injection
]
```

**Ejemplo:**

```python
validator._check_injection_patterns("SELECT * FROM users OR '1'='1'")
# Encuentra: r"('\s*OR\s*'1'\s*=\s*'1)"
# Retorna: False (RECHAZADO)
```

### Capa 2: Análisis de Palabras Clave

Valida que solo se usen palabras clave permitidas:

```python
ALLOWED_SELECT_KEYWORDS = {
    'SELECT', 'FROM', 'WHERE', 'AND', 'OR',
    'JOIN', 'LEFT', 'INNER', 'OUTER', 'ON',
    'ORDER BY', 'GROUP BY', 'LIMIT', 'OFFSET'
}

DANGEROUS_KEYWORDS = {
    'DROP', 'TRUNCATE', 'DELETE FROM', 'ALTER',
    'CREATE', 'EXEC', 'EXECUTE'
}
```

**Ejemplo:**

```python
validator.validate_read_query("SELECT * FROM users DROP TABLE logs;")
# Detecta: DROP (palabra clave peligrosa)
# Retorna: (False, "Palabra clave peligrosa detectada: DROP")
```

### Capa 3: Parsing con sqlparse

Valida estructura SQL sintácticamente:

```python
import sqlparse

query = "SELECT * FROM users WHERE id = 1"
parsed = sqlparse.parse(query)

# Estructura validada:
# - Type: SELECT ✓
# - FROM: users ✓
# - WHERE válido ✓
```

**Casos manejados:**

```python
# ✓ Válido: SELECT simple
"SELECT id, name FROM users"

# ✓ Válido: SELECT con WHERE
"SELECT * FROM users WHERE age > 18"

# ✓ Válido: SELECT con JOIN
"SELECT u.*, t.amount FROM users u JOIN transactions t ON u.id = t.user_id"

# ✗ Inválido: Sintaxis incorrecta
"SELECT * FORM users"  # FORM vs FROM

# ✗ Inválido: Estructura malformada
"SELECT * FROM WHERE id = 1"  # Falta tabla
```

### Capa 4: Validación de Tabla Permitida

Verifica que la tabla existe y está permitida:

```python
def validate_write_query(query, allowed_tables):
    # Extraer tabla destino
    table_name = _extract_table_name(query)
    
    # Validar que existe
    if table_name not in allowed_tables:
        return (False, f"Tabla no permitida: {table_name}")
    
    return (True, "Válido")
```

**Configuración:**

```python
# En config.py
ALLOWED_TABLES_PREFIX = "public."  # Solo tablas públicas

# En validador
allowed_tables = db_manager.list_all_tables()
# Retorna: ['usuarios', 'transacciones', 'logs', ...]
# NO incluye: ['_internal', 'admin', 'pg_*']
```

---

## Flujo de Validación Completo

### Para SELECT (Read Query)

```
Query recibida: "SELECT * FROM users WHERE id = 1"
                     ↓
    [Capa 1] Detectar patrones peligrosos
    ├─ ¿Contiene "OR '1'='1"? NO
    ├─ ¿Contiene "; DROP"? NO
    └─ ¿Contiene xp_ o sp_? NO
    ✓ PASA
                     ↓
    [Capa 2] Validar palabras clave
    ├─ First keyword: SELECT ✓ (permitido)
    ├─ Contiene DROP? NO ✓
    ├─ Contiene TRUNCATE? NO ✓
    └─ Contiene EXEC? NO ✓
    ✓ PASA
                     ↓
    [Capa 3] Parsing SQL
    ├─ Parseable? SÍ ✓
    ├─ Estructura válida? SÍ ✓
    └─ Sintaxis correcta? SÍ ✓
    ✓ PASA
                     ↓
    [Capa 4] Validación de tabla (si SELECT FROM)
    ├─ Tabla: "users"
    ├─ Existe? SÍ ✓
    └─ Permitida? SÍ ✓
    ✓ PASA
                     ↓
    ✅ EJECUTAR QUERY
```

### Para INSERT/UPDATE (Write Query)

```
Query recibida: "INSERT INTO users (name, email) VALUES ('John', 'john@ex.com')"
                     ↓
    [Capa 1] Detectar patrones peligrosos
    ✓ PASA (sin patrones detectados)
                     ↓
    [Capa 2] Validar palabras clave
    ├─ First keyword: INSERT ✓ (permitido para writes)
    ├─ Contiene DROP? NO ✓
    └─ Contiene EXEC? NO ✓
    ✓ PASA
                     ↓
    [Capa 3] Parsing SQL
    ├─ Parseable? SÍ ✓
    ├─ Estructura INSERT válida? SÍ ✓
    └─ Sintaxis correcta? SÍ ✓
    ✓ PASA
                     ↓
    [Capa 4] Validación de tabla
    ├─ Tabla: "users"
    ├─ Existe? SÍ ✓
    ├─ Permitida para escritura? SÍ ✓
    └─ Usuario tiene permiso? SÍ ✓
    ✓ PASA
                     ↓
    ✅ EJECUTAR QUERY
```

---

## Casos de Prueba

### Suite de Pruebas

```python
# tests/test_validators.py

def test_read_query_valid():
    """Validar SELECT legítimo"""
    is_valid, msg = sql_validator.validate_read_query(
        "SELECT id, name FROM users WHERE age > 18"
    )
    assert is_valid == True
    assert "válida" in msg.lower()

def test_read_query_injection_or():
    """Rechazar inyección OR"""
    is_valid, msg = sql_validator.validate_read_query(
        "SELECT * FROM users WHERE id = 1 OR '1'='1'"
    )
    assert is_valid == False
    assert "inyección" in msg.lower()

def test_read_query_injection_drop():
    """Rechazar combinación SELECT con DROP"""
    is_valid, msg = sql_validator.validate_read_query(
        "SELECT * FROM users; DROP TABLE logs;"
    )
    assert is_valid == False

def test_read_query_dangerous_keyword():
    """Rechazar palabras clave peligrosas"""
    dangerous_queries = [
        "DROP TABLE users",
        "TRUNCATE TABLE logs",
        "ALTER TABLE users ADD COLUMN admin",
        "EXEC sp_executesql",
    ]
    
    for query in dangerous_queries:
        is_valid, msg = sql_validator.validate_read_query(query)
        assert is_valid == False

def test_write_query_valid():
    """Validar INSERT legítimo"""
    is_valid, msg = sql_validator.validate_write_query(
        "INSERT INTO users (name, email) VALUES (%s, %s)",
        allowed_tables=["users"]
    )
    assert is_valid == True

def test_write_query_invalid_table():
    """Rechazar INSERT en tabla no permitida"""
    is_valid, msg = sql_validator.validate_write_query(
        "INSERT INTO admin_users (name) VALUES (%s)",
        allowed_tables=["users", "logs"]
    )
    assert is_valid == False
    assert "no permitida" in msg.lower()

def test_parametrized_queries():
    """Validar queries parametrizadas (seguras)"""
    query = "SELECT * FROM users WHERE id = %s"
    is_valid, msg = sql_validator.validate_read_query(query)
    assert is_valid == True
    
    # Ejecutar con parámetro
    result = db_manager.execute_query(query, (1,))
    # Los parámetros son escapados automáticamente
```

---

## Mejores Prácticas

### ✅ DO: Usar Parametrized Queries

```python
# SEGURO: Los parámetros se escapan automáticamente
query = "SELECT * FROM users WHERE id = %s AND email = %s"
result = db_manager.execute_query(query, (1, "john@example.com"))

# Internamente:
# - psycopg2 escapa los parámetros
# - Imposible inyección SQL
```

### ✅ DO: Validar Entrada en Múltiples Niveles

```python
def read_data(table_name, where_clause=None):
    # Nivel 1: Tipo de dato
    if not isinstance(table_name, str):
        return error("Tipo inválido")
    
    # Nivel 2: Validación de patrón
    if not sql_validator._check_injection_patterns(where_clause):
        return error("Patrón sospechoso")
    
    # Nivel 3: Validación de tabla
    if table_name not in allowed_tables:
        return error("Tabla no permitida")
    
    # SEGURO para ejecutar
    query = f"SELECT * FROM {table_name}"
    if where_clause:
        query += f" WHERE {where_clause}"
    
    return db_manager.execute_query(query)
```

### ❌ DON'T: Concatenar Strings

```python
# ✗ PELIGROSO: Nunca hacer esto
table = "users"
id = "1; DROP TABLE users;"
query = f"SELECT * FROM {table} WHERE id = {id}"
# Resultado: "SELECT * FROM users WHERE id = 1; DROP TABLE users;"
# 💥 CATASTROFE

# ✓ CORRECTO: Usar parámetros
query = "SELECT * FROM users WHERE id = %s"
result = db_manager.execute_query(query, (id,))
```

### ❌ DON'T: Confiar solo en un nivel de validación

```python
# ✗ INSUFICIENTE: Solo validar patrones
if "DROP" not in query.upper():
    execute_query(query)

# Vulnerabilidades:
# - Case sensitivity: "drop" vs "DROP"
# - Encoded: "DR%4OP" (URL encoding)
# - Comments: "DR-- DROP"

# ✓ COMPLETO: Múltiples niveles
is_valid, msg = sql_validator.validate_read_query(query)
if is_valid:
    execute_query(query)
```

---

## Evasión de Validadores Comunes

### Ataque: Bypass de comentarios

```sql
-- Intento: Usar comentarios para ocultar código
SELECT * FROM users WHERE id = 1 -- este es un comentario
DROP TABLE logs;

-- Defensa en Capa 1:
regex: r"(--\s*)"  → DETECTADO ✓
```

### Ataque: Encoded characters

```sql
-- Intento: URL encoding
SELECT * FROM users WHERE id = 1%3b%44%52%4f%50 (DROP en hex)

-- Defensa en Capa 3:
sqlparse decodifica y valida estructura
```

### Ataque: Stacked queries

```sql
-- Intento: Múltiples queries
SELECT * FROM users; DELETE FROM logs; --

-- Defensa en Capa 1 y 2:
regex: r"(;.*DROP|DELETE|ALTER)" → DETECTADO ✓
```

---

## Configuración y Tuning

### Nivel de Validación

```python
class SQLValidator:
    STRICT = {
        "patterns_check": True,
        "keyword_check": True,
        "parse_check": True,
        "table_check": True
    }
    
    MODERATE = {
        "patterns_check": True,
        "keyword_check": True,
        "parse_check": True,
        "table_check": False  # Confiar en lista permitida
    }
    
    LENIENT = {
        "patterns_check": True,
        "keyword_check": False,
        "parse_check": False,
        "table_check": False
    }

# Uso
validator = SQLValidator(level="STRICT")  # Para producción
```

### Lista Blanca de Tablas

```python
# config.py
ALLOWED_READ_TABLES = [
    "usuarios", "transacciones", "logs", "métricas"
]

ALLOWED_WRITE_TABLES = [
    "usuarios", "transacciones"  # SOLO estas para escritura
]

# Aplicación
is_valid = table_name in ALLOWED_WRITE_TABLES
```

### Palabras Clave Personalizadas

```python
# Para dominios específicos
DOMAIN_SPECIFIC_KEYWORDS = {
    "medical": {
        "SAFE": ['HIPAA_COMPLIANT', 'ENCRYPTED'],
        "DANGEROUS": ['DECRYPT', 'RAW_DATA']
    },
    "finance": {
        "SAFE": ['AUDIT_TRAIL', 'CHECKSUMMED'],
        "DANGEROUS": ['MODIFY_LEDGER', 'UNDO']
    }
}
```

---

## Monitoreo

```python
class ValidatorMetrics:
    def __init__(self):
        self.validation_attempts = 0
        self.validation_rejections = 0
        self.rejection_reasons = {}  # {reason: count}
    
    def record_validation(self, is_valid, reason=""):
        self.validation_attempts += 1
        if not is_valid:
            self.validation_rejections += 1
            self.rejection_reasons[reason] = \
                self.rejection_reasons.get(reason, 0) + 1
    
    def get_report(self):
        rejection_rate = (
            self.validation_rejections / self.validation_attempts * 100
            if self.validation_attempts > 0 else 0
        )
        
        return {
            "total_attempts": self.validation_attempts,
            "total_rejections": self.validation_rejections,
            "rejection_rate": f"{rejection_rate:.1f}%",
            "top_rejection_reasons": sorted(
                self.rejection_reasons.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
        }

# Uso
validator_metrics = ValidatorMetrics()

# Después de cada validación
is_valid, msg = validator.validate_read_query(query)
validator_metrics.record_validation(is_valid, msg)

# Reporte diario
print(validator_metrics.get_report())
```

---

## Conclusión

La validación SQL en 4 capas proporciona defensa en profundidad:

| Capa | Detecta | Ejemplos |
|------|---------|----------|
| 1: Patrones | Inyecciones obvias | `OR '1'='1`, `; DROP` |
| 2: Keywords | Operaciones peligrosas | `TRUNCATE`, `DROP`, `EXEC` |
| 3: Parsing | Sintaxis malformada | Estructuras inválidas |
| 4: Tabla | Acceso no autorizado | Tablas no permitidas |

**Resultado:** Sistema robusto y seguro para permitir que LLMs ejecuten SQL.
