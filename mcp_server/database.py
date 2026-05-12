"""
Gestor de conexiones a PostgreSQL con pool de conexiones
"""

import psycopg2
from psycopg2 import pool, sql
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
import logging

from .config import db_config

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Gestor centralizado de conexiones a PostgreSQL"""
    
    def __init__(self):
        """Inicializa el pool de conexiones"""
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=db_config.pool_size,
                host=db_config.host,
                port=db_config.port,
                user=db_config.user,
                password=db_config.password,
                database=db_config.database,
                connect_timeout=5
            )
            logger.info(f"✓ Pool de conexiones creado: {db_config.pool_size} conexiones")
        except Exception as e:
            logger.error(f"✗ Error al crear pool de conexiones: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """
        Context manager para obtener una conexión del pool
        
        Usage:
            with db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM usuarios")
        """
        conn = None
        try:
            conn = self.connection_pool.getconn()
            yield conn
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error en transacción: {e}")
            raise
        finally:
            if conn:
                self.connection_pool.putconn(conn)
    
    def close(self):
        """Cierra todos las conexiones del pool"""
        if self.connection_pool:
            self.connection_pool.closeall()
            logger.info("✓ Pool de conexiones cerrado")
    
    def execute_query(
        self,
        query: str,
        params: Optional[tuple] = None,
        fetch_one: bool = False
    ) -> Optional[Any]:
        """
        Ejecuta una consulta SQL
        
        Args:
            query: Consulta SQL
            params: Parámetros para la consulta (previene inyecciones)
            fetch_one: Si True, retorna una fila; si False, retorna todas
        
        Returns:
            Resultado de la consulta
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(query, params or ())
                    
                    if fetch_one:
                        return cursor.fetchone()
                    else:
                        return cursor.fetchall()
        except Exception as e:
            logger.error(f"Error ejecutando query: {e}")
            raise
    
    def execute_update(
        self,
        query: str,
        params: Optional[tuple] = None
    ) -> int:
        """
        Ejecuta una consulta de actualización (INSERT, UPDATE, DELETE)
        
        Returns:
            Número de filas afectadas
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(query, params or ())
                    rows_affected = cursor.rowcount
                    logger.info(f"Filas afectadas: {rows_affected}")
                    return rows_affected
        except Exception as e:
            logger.error(f"Error ejecutando update: {e}")
            raise
    
    def get_table_schema(self, table_name: str) -> Dict[str, Any]:
        """
        Obtiene el esquema de una tabla específica
        
        Returns:
            Dict con información de columnas y tipos
        """
        query = """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = %s
            ORDER BY ordinal_position;
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(query, (table_name,))
                    columns = cursor.fetchall()
                    
                    if not columns:
                        logger.warning(f"Tabla no encontrada: {table_name}")
                        return {}
                    
                    schema = {
                        col[0]: {
                            "type": col[1],
                            "nullable": col[2] == 'YES'
                        }
                        for col in columns
                    }
                    return schema
        except Exception as e:
            logger.error(f"Error obteniendo esquema de {table_name}: {e}")
            raise
    
    def list_all_tables(self) -> List[str]:
        """Lista todas las tablas disponibles en la base de datos"""
        query = """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(query)
                    tables = [row[0] for row in cursor.fetchall()]
                    return tables
        except Exception as e:
            logger.error(f"Error listando tablas: {e}")
            raise


# Instancia global
db_manager = DatabaseManager()
