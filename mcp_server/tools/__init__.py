"""
Tools para ejecutar operaciones de lectura y escritura en la base de datos
Se registran en el servidor MCP y pueden ser invocados por el LLM
"""

import logging
from typing import Optional, List, Dict, Any

from ..database import db_manager
from .query_validator import sql_validator
from ..context_manager import context_manager

logger = logging.getLogger(__name__)


class DatabaseTools:
    """Colección de tools disponibles para el agente"""
    
    @staticmethod
    def read_data(
        table_name: str,
        columns: Optional[List[str]] = None,
        where_clause: Optional[str] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        """
        Lee datos de una tabla
        
        Tool de lectura segura que valida la entrada
        
        Args:
            table_name: Nombre de la tabla
            columns: Columnas a seleccionar (None = todas)
            where_clause: Cláusula WHERE adicional
            limit: Máximo de filas a retornar
        
        Returns:
            {
                "success": bool,
                "data": List[Dict] | None,
                "row_count": int,
                "message": str
            }
        """
        try:
            # Validaciones
            if not table_name or not isinstance(table_name, str):
                return {
                    "success": False,
                    "data": None,
                    "row_count": 0,
                    "message": "Nombre de tabla inválido"
                }
            
            # Construir consulta
            cols = ", ".join(columns) if columns else "*"
            query = f"SELECT {cols} FROM {table_name}"
            
            if where_clause:
                # Validar que where_clause no contiene inyecciones
                if not sql_validator._check_injection_patterns(where_clause):
                    return {
                        "success": False,
                        "data": None,
                        "row_count": 0,
                        "message": "WHERE clause contiene patrones sospechosos"
                    }
                query += f" WHERE {where_clause}"
            
            query += f" LIMIT {limit}"
            
            # Validar consulta completa
            is_valid, msg = sql_validator.validate_read_query(query)
            if not is_valid:
                return {
                    "success": False,
                    "data": None,
                    "row_count": 0,
                    "message": f"Consulta inválida: {msg}"
                }
            
            # Ejecutar
            rows = db_manager.execute_query(query)
            
            # Transformar a diccionarios
            if rows:
                # Obtener nombres de columnas
                schema = db_manager.get_table_schema(table_name)
                column_names = list(schema.keys()) if schema else []
                
                if not column_names:
                    # Fallback: usar columnas solicitadas o todas
                    column_names = columns if columns else ["col1", "col2"]
                
                data = [
                    dict(zip(column_names, row))
                    for row in rows
                ]
            else:
                data = []
            
            logger.info(f"✓ Lectura exitosa: {len(data)} filas de {table_name}")
            
            return {
                "success": True,
                "data": data,
                "row_count": len(data),
                "message": f"Se leyeron {len(data)} filas"
            }
        
        except Exception as e:
            logger.error(f"Error en read_data: {e}")
            return {
                "success": False,
                "data": None,
                "row_count": 0,
                "message": f"Error: {str(e)}"
            }
    
    @staticmethod
    def write_data(
        table_name: str,
        operation: str,
        data: Dict[str, Any],
        where_clause: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Escribe datos en una tabla (INSERT o UPDATE)
        
        Tool de escritura segura con validación exhaustiva
        
        Args:
            table_name: Nombre de la tabla
            operation: "INSERT" o "UPDATE"
            data: Diccionario {columna: valor}
            where_clause: Solo para UPDATE
        
        Returns:
            {
                "success": bool,
                "rows_affected": int,
                "message": str
            }
        """
        try:
            operation = operation.upper()
            
            if operation not in ["INSERT", "UPDATE"]:
                return {
                    "success": False,
                    "rows_affected": 0,
                    "message": "Operación debe ser INSERT o UPDATE"
                }
            
            if operation == "INSERT":
                # Construir INSERT
                columns = ", ".join(data.keys())
                placeholders = ", ".join(["%s"] * len(data))
                values = tuple(data.values())
                
                query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
            
            else:  # UPDATE
                if not where_clause:
                    return {
                        "success": False,
                        "rows_affected": 0,
                        "message": "UPDATE requiere WHERE clause"
                    }
                
                # Construir UPDATE
                set_clause = ", ".join([f"{k} = %s" for k in data.keys()])
                values = tuple(data.values()) + (where_clause,)
                query = f"UPDATE {table_name} SET {set_clause} WHERE {where_clause}"
            
            # Validar consulta
            allowed_tables = db_manager.list_all_tables()
            is_valid, msg = sql_validator.validate_write_query(query, allowed_tables)
            if not is_valid:
                return {
                    "success": False,
                    "rows_affected": 0,
                    "message": f"Consulta inválida: {msg}"
                }
            
            # Ejecutar
            rows_affected = db_manager.execute_update(query, values)
            
            logger.info(
                f"✓ Escritura exitosa: {rows_affected} filas "
                f"{operation} en {table_name}"
            )
            
            return {
                "success": True,
                "rows_affected": rows_affected,
                "message": f"Operación exitosa: {rows_affected} filas afectadas"
            }
        
        except Exception as e:
            logger.error(f"Error en write_data: {e}")
            return {
                "success": False,
                "rows_affected": 0,
                "message": f"Error: {str(e)}"
            }
    
    @staticmethod
    def get_table_info(table_name: str) -> Dict[str, Any]:
        """
        Obtiene información del esquema de una tabla
        
        Tool para inspeccionar estructura de tablas
        
        Returns:
            {
                "success": bool,
                "schema": Dict[str, Dict],
                "column_count": int,
                "message": str
            }
        """
        try:
            schema = db_manager.get_table_schema(table_name)
            
            if not schema:
                return {
                    "success": False,
                    "schema": None,
                    "column_count": 0,
                    "message": f"Tabla no encontrada: {table_name}"
                }
            
            logger.info(f"✓ Esquema obtenido para {table_name}")
            
            return {
                "success": True,
                "schema": schema,
                "column_count": len(schema),
                "message": f"Esquema de {table_name} obtenido"
            }
        
        except Exception as e:
            logger.error(f"Error en get_table_info: {e}")
            return {
                "success": False,
                "schema": None,
                "column_count": 0,
                "message": f"Error: {str(e)}"
            }
    
    @staticmethod
    def list_tables() -> Dict[str, Any]:
        """
        Lista todas las tablas disponibles
        
        Tool para descubrimiento de tablas
        """
        try:
            tables = db_manager.list_all_tables()
            
            logger.info(f"✓ {len(tables)} tablas encontradas")
            
            return {
                "success": True,
                "tables": tables,
                "table_count": len(tables),
                "message": f"Se encontraron {len(tables)} tablas"
            }
        
        except Exception as e:
            logger.error(f"Error en list_tables: {e}")
            return {
                "success": False,
                "tables": None,
                "table_count": 0,
                "message": f"Error: {str(e)}"
            }
    
    @staticmethod
    def get_optimized_context(
        agent_id: str,
        task_description: str,
        preferred_tables: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Obtiene contexto optimizado para un agente específico
        
        Esto es crítico para arquitectura A2A: minimiza tokens innecesarios
        
        Args:
            agent_id: Identificador del agente
            task_description: Descripción de la tarea del agente
            preferred_tables: Tablas que el agente preferiblemente necesita
        
        Returns:
            {
                "success": bool,
                "schemas": Dict[str, Dict],
                "estimated_tokens": int,
                "message": str
            }
        """
        try:
            # Usar context_manager para obtener solo lo relevante
            schemas = context_manager.get_relevant_schemas(
                task_description,
                preferred_tables
            )
            
            # Estimar tokens usados
            context_str = str(schemas)
            estimated_tokens = context_manager.estimate_tokens(context_str)
            
            logger.info(
                f"✓ Contexto optimizado para agente {agent_id}: "
                f"{len(schemas)} tablas, ~{estimated_tokens} tokens"
            )
            
            return {
                "success": True,
                "schemas": schemas,
                "estimated_tokens": estimated_tokens,
                "message": f"Contexto optimizado para {agent_id}"
            }
        
        except Exception as e:
            logger.error(f"Error en get_optimized_context: {e}")
            return {
                "success": False,
                "schemas": None,
                "estimated_tokens": 0,
                "message": f"Error: {str(e)}"
            }


# Exponer tools como diccionario para el MCP Server
DATABASE_TOOLS = {
    "read_data": DatabaseTools.read_data,
    "write_data": DatabaseTools.write_data,
    "get_table_info": DatabaseTools.get_table_info,
    "list_tables": DatabaseTools.list_tables,
    "get_optimized_context": DatabaseTools.get_optimized_context,
}
