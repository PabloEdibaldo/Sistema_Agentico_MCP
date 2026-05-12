"""
Servidor MCP (Model Context Protocol) principal
Implementa el protocolo de comunicación y registra los tools disponibles
"""

import json
import logging
from typing import Dict, Any, List, Optional, Callable
from enum import Enum
from dataclasses import dataclass, asdict
from abc import ABC, abstractmethod

from .config import server_config, db_config
from .database import db_manager
from .context_manager import context_manager
from .tools import DATABASE_TOOLS

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MessageType(Enum):
    """Tipos de mensajes en el protocolo MCP"""
    INITIALIZE = "initialize"
    TOOL_LIST = "tools/list"
    TOOL_CALL = "tools/call"
    RESOURCE_LIST = "resources/list"
    RESOURCE_READ = "resources/read"
    ERROR = "error"
    RESPONSE = "response"


@dataclass
class Tool:
    """Definición de un tool en el protocolo MCP"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    is_write_tool: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convierte a diccionario para serialización"""
        return asdict(self)


@dataclass
class Resource:
    """Definición de un recurso en el protocolo MCP"""
    name: str
    uri: str
    description: str
    mime_type: str = "application/json"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MCPServer:
    """
    Servidor MCP que implementa el protocolo Model Context Protocol
    Gestiona la comunicación con los LLMs (Anthropic/OpenAI)
    """
    
    def __init__(self):
        self.tools: Dict[str, Tool] = {}
        self.resources: Dict[str, Resource] = {}
        self.tool_implementations: Dict[str, Callable] = {}
        self.agents: Dict[str, Dict[str, Any]] = {}
        self.message_history: List[Dict[str, Any]] = []
        
        logger.info("✓ Servidor MCP inicializado")
        self._register_tools()
        self._register_resources()
    
    def _register_tools(self):
        """Registra todos los tools disponibles"""
        
        # Tool: read_data
        self.register_tool(
            name="read_data",
            description="Lee datos de una tabla con filtros opcionales",
            input_schema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Nombre de la tabla a leer"
                    },
                    "columns": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Columnas a seleccionar (opcional)"
                    },
                    "where_clause": {
                        "type": "string",
                        "description": "Cláusula WHERE para filtrar (opcional)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Máximo número de filas (default: 100)"
                    }
                },
                "required": ["table_name"]
            },
            implementation=DATABASE_TOOLS["read_data"],
            is_write_tool=False
        )
        
        # Tool: write_data
        self.register_tool(
            name="write_data",
            description="Inserta o actualiza datos en una tabla",
            input_schema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Nombre de la tabla"
                    },
                    "operation": {
                        "type": "string",
                        "enum": ["INSERT", "UPDATE"],
                        "description": "Tipo de operación"
                    },
                    "data": {
                        "type": "object",
                        "description": "Datos a insertar/actualizar {columna: valor}"
                    },
                    "where_clause": {
                        "type": "string",
                        "description": "WHERE clause (requerida para UPDATE)"
                    }
                },
                "required": ["table_name", "operation", "data"]
            },
            implementation=DATABASE_TOOLS["write_data"],
            is_write_tool=True
        )
        
        # Tool: get_table_info
        self.register_tool(
            name="get_table_info",
            description="Obtiene el esquema completo de una tabla",
            input_schema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Nombre de la tabla"
                    }
                },
                "required": ["table_name"]
            },
            implementation=DATABASE_TOOLS["get_table_info"],
            is_write_tool=False
        )
        
        # Tool: list_tables
        self.register_tool(
            name="list_tables",
            description="Lista todas las tablas disponibles en la base de datos",
            input_schema={
                "type": "object",
                "properties": {}
            },
            implementation=DATABASE_TOOLS["list_tables"],
            is_write_tool=False
        )
        
        # Tool: get_optimized_context
        self.register_tool(
            name="get_optimized_context",
            description="Obtiene contexto optimizado para un agente (Arquitectura A2A)",
            input_schema={
                "type": "object",
                "properties": {
                    "agent_id": {
                        "type": "string",
                        "description": "ID del agente"
                    },
                    "task_description": {
                        "type": "string",
                        "description": "Descripción de la tarea del agente"
                    },
                    "preferred_tables": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Tablas que el agente necesita (opcional)"
                    }
                },
                "required": ["agent_id", "task_description"]
            },
            implementation=DATABASE_TOOLS["get_optimized_context"],
            is_write_tool=False
        )
        
        logger.info(f"✓ {len(self.tools)} tools registrados")
    
    def _register_resources(self):
        """Registra recursos disponibles"""
        
        self.register_resource(
            name="database_schema",
            uri="db://schema/all",
            description="Esquema completo de la base de datos"
        )
        
        self.register_resource(
            name="agent_registry",
            uri="agent://registry",
            description="Registro de agentes conectados"
        )
        
        logger.info(f"✓ {len(self.resources)} recursos registrados")
    
    def register_tool(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        implementation: Callable,
        is_write_tool: bool = False
    ):
        """
        Registra un nuevo tool en el servidor
        
        Args:
            name: Nombre del tool
            description: Descripción para el LLM
            input_schema: JSON Schema de los parámetros
            implementation: Función que implementa el tool
            is_write_tool: Si modifica datos (requiere cuidado extra)
        """
        tool = Tool(
            name=name,
            description=description,
            input_schema=input_schema,
            is_write_tool=is_write_tool
        )
        
        self.tools[name] = tool
        self.tool_implementations[name] = implementation
        
        logger.info(f"✓ Tool registrado: {name} (write={is_write_tool})")
    
    def register_resource(
        self,
        name: str,
        uri: str,
        description: str
    ):
        """Registra un recurso disponible"""
        resource = Resource(
            name=name,
            uri=uri,
            description=description
        )
        self.resources[name] = resource
    
    def handle_initialize(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Maneja mensaje de inicialización del cliente MCP
        
        Retorna información sobre el servidor y capabilities
        """
        response = {
            "jsonrpc": "2.0",
            "result": {
                "protocolVersion": "1.0",
                "serverInfo": {
                    "name": "MCP PostgreSQL Agent Server",
                    "version": "1.0.0",
                    "description": "Servidor MCP para conectar LLMs con PostgreSQL"
                },
                "capabilities": {
                    "tools": {
                        "listChanged": False
                    },
                    "resources": {
                        "listChanged": False
                    },
                    "prompts": {
                        "listChanged": False
                    }
                },
                "serverConfig": {
                    "maxContextTokens": server_config.max_context_tokens,
                    "queryTimeout": server_config.query_timeout_seconds,
                    "enableQueryLogging": server_config.enable_query_logging
                }
            }
        }
        
        logger.info("✓ Servidor inicializado por cliente")
        return response
    
    def handle_tools_list(self) -> Dict[str, Any]:
        """
        Maneja solicitud de lista de tools
        Retorna todos los tools disponibles
        """
        tools_list = [tool.to_dict() for tool in self.tools.values()]
        
        response = {
            "jsonrpc": "2.0",
            "result": {
                "tools": tools_list
            }
        }
        
        logger.info(f"✓ Lista de {len(tools_list)} tools enviada")
        return response
    
    def handle_tool_call(
        self,
        tool_name: str,
        params: Dict[str, Any],
        agent_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Maneja invocación de un tool
        
        Args:
            tool_name: Nombre del tool a ejecutar
            params: Parámetros para el tool
            agent_id: ID del agente que invoca (para auditoría)
        
        Returns:
            Resultado de la invocación
        """
        try:
            # Validar que el tool existe
            if tool_name not in self.tools:
                return self._error_response(
                    f"Tool no encontrado: {tool_name}",
                    -32601
                )
            
            # Obtener la implementación
            implementation = self.tool_implementations.get(tool_name)
            if not implementation:
                return self._error_response(
                    f"Implementación no encontrada: {tool_name}",
                    -32603
                )
            
            # Validar parámetros contra el schema
            is_valid, validation_msg = self._validate_params(
                tool_name,
                params
            )
            if not is_valid:
                return self._error_response(
                    f"Parámetros inválidos: {validation_msg}",
                    -32602
                )
            
            # Ejecutar el tool
            logger.info(
                f"Ejecutando tool: {tool_name} "
                f"(agent={agent_id}, params={list(params.keys())})"
            )
            
            result = implementation(**params)
            
            # Registrar resultado
            self._log_tool_execution(
                tool_name=tool_name,
                params=params,
                result=result,
                agent_id=agent_id,
                success=result.get("success", True)
            )
            
            return {
                "jsonrpc": "2.0",
                "result": result
            }
        
        except Exception as e:
            logger.error(f"Error ejecutando tool {tool_name}: {e}")
            return self._error_response(f"Error: {str(e)}", -32603)
    
    def handle_resources_list(self) -> Dict[str, Any]:
        """Maneja solicitud de lista de recursos"""
        resources_list = [res.to_dict() for res in self.resources.values()]
        
        response = {
            "jsonrpc": "2.0",
            "result": {
                "resources": resources_list
            }
        }
        
        return response
    
    def handle_resource_read(self, uri: str) -> Dict[str, Any]:
        """Maneja lectura de un recurso"""
        if uri == "db://schema/all":
            try:
                tables = db_manager.list_all_tables()
                schemas = {
                    table: db_manager.get_table_schema(table)
                    for table in tables
                }
                
                return {
                    "jsonrpc": "2.0",
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(schemas, indent=2)
                            }
                        ]
                    }
                }
            except Exception as e:
                return self._error_response(f"Error leyendo schema: {e}", -32603)
        
        elif uri == "agent://registry":
            return {
                "jsonrpc": "2.0",
                "result": {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": json.dumps(self.agents, indent=2)
                        }
                    ]
                }
            }
        
        else:
            return self._error_response(f"Recurso no encontrado: {uri}", -32601)
    
    def register_agent(
        self,
        agent_id: str,
        agent_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Registra un agente en el servidor
        Utilizado en arquitectura A2A
        
        Args:
            agent_id: ID único del agente
            agent_config: Configuración del agente
        """
        self.agents[agent_id] = {
            "id": agent_id,
            "config": agent_config,
            "registered_at": str(__import__('datetime').datetime.now()),
            "message_count": 0,
            "tool_calls_count": 0
        }
        
        logger.info(f"✓ Agente registrado: {agent_id}")
        
        return {
            "success": True,
            "agent_id": agent_id,
            "message": f"Agente {agent_id} registrado exitosamente"
        }
    
    def _validate_params(
        self,
        tool_name: str,
        params: Dict[str, Any]
    ) -> tuple:
        """Valida parámetros contra el schema del tool"""
        if tool_name not in self.tools:
            return False, "Tool no encontrado"
        
        tool = self.tools[tool_name]
        schema = tool.input_schema
        required_fields = schema.get("required", [])
        
        for field in required_fields:
            if field not in params:
                return False, f"Campo requerido faltante: {field}"
        
        return True, "Parámetros válidos"
    
    def _error_response(self, message: str, code: int) -> Dict[str, Any]:
        """Genera una respuesta de error JSON-RPC"""
        return {
            "jsonrpc": "2.0",
            "error": {
                "code": code,
                "message": message
            }
        }
    
    def _log_tool_execution(
        self,
        tool_name: str,
        params: Dict[str, Any],
        result: Dict[str, Any],
        agent_id: Optional[str],
        success: bool
    ):
        """Registra la ejecución de un tool para auditoría"""
        if server_config.enable_query_logging:
            log_entry = {
                "timestamp": str(__import__('datetime').datetime.now()),
                "tool_name": tool_name,
                "agent_id": agent_id,
                "success": success,
                "params_keys": list(params.keys()),
                "result_summary": {
                    k: v for k, v in result.items()
                    if k not in ["data"]  # No loguear datos sensibles
                }
            }
            
            self.message_history.append(log_entry)
            
            if success:
                logger.info(f"✓ Tool ejecutado exitosamente: {tool_name}")
            else:
                logger.warning(f"⚠ Tool ejecutado con error: {tool_name}")
    
    def get_server_status(self) -> Dict[str, Any]:
        """Retorna estado actual del servidor"""
        return {
            "status": "running",
            "version": "1.0.0",
            "database": {
                "host": db_config.host,
                "database": db_config.database,
                "pool_size": db_config.pool_size
            },
            "tools_count": len(self.tools),
            "agents_count": len(self.agents),
            "message_history_size": len(self.message_history),
            "context_manager": {
                "cached_schemas": len(context_manager.cached_schemas),
                "usage_frequency": len(context_manager.table_usage_frequency)
            }
        }
    
    def shutdown(self):
        """Limpia recursos y cierra el servidor"""
        logger.info("Cerrando servidor MCP...")
        db_manager.close()
        context_manager.clear_cache()
        logger.info("✓ Servidor cerrado")


# Instancia global del servidor
mcp_server = MCPServer()
