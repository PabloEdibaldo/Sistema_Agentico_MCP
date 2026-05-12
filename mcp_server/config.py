"""
Configuración del servidor MCP y conexión a PostgreSQL
"""

import os
from dotenv import load_dotenv
from pydantic import BaseSettings

load_dotenv()


class DatabaseConfig(BaseSettings):
    """Configuración de la base de datos"""
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", 5432))
    user: str = os.getenv("DB_USER", "postgres")
    password: str = os.getenv("DB_PASSWORD", "password")
    database: str = os.getenv("DB_NAME", "agent_db")
    pool_size: int = int(os.getenv("DB_POOL_SIZE", 5))
    max_overflow: int = int(os.getenv("DB_MAX_OVERFLOW", 10))


class ServerConfig(BaseSettings):
    """Configuración del servidor MCP"""
    host: str = os.getenv("MCP_HOST", "localhost")
    port: int = int(os.getenv("MCP_PORT", 8000))
    debug: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Context Management
    max_context_tokens: int = int(os.getenv("MAX_CONTEXT_TOKENS", 8000))
    min_context_tokens: int = int(os.getenv("MIN_CONTEXT_TOKENS", 1000))
    
    # SQL Validation
    max_query_complexity: int = int(os.getenv("MAX_QUERY_COMPLEXITY", 5))
    allowed_tables_prefix: str = os.getenv("ALLOWED_TABLES_PREFIX", "public.")
    
    # Security
    enable_query_logging: bool = os.getenv("ENABLE_QUERY_LOGGING", "True").lower() == "true"
    query_timeout_seconds: int = int(os.getenv("QUERY_TIMEOUT", 30))


db_config = DatabaseConfig()
server_config = ServerConfig()
