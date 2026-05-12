"""
Ejemplo básico de uso del servidor MCP
Demuestra cómo conectar un LLM con la base de datos
"""

import sys
import json
from mcp_server.server import mcp_server


def example_basic_usage():
    """Ejemplo básico de invocación de tools"""
    
    print("=" * 60)
    print("EJEMPLO BÁSICO: MCP Server con PostgreSQL")
    print("=" * 60)
    
    # 1. Listar tablas disponibles
    print("\n1️⃣  Listando tablas disponibles:")
    result = mcp_server.handle_tool_call(
        tool_name="list_tables",
        params={}
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 2. Obtener información de una tabla
    print("\n2️⃣  Obteniendo esquema de tabla 'usuarios':")
    result = mcp_server.handle_tool_call(
        tool_name="get_table_info",
        params={"table_name": "usuarios"}
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 3. Leer datos
    print("\n3️⃣  Leyendo datos de tabla:")
    result = mcp_server.handle_tool_call(
        tool_name="read_data",
        params={
            "table_name": "usuarios",
            "limit": 10
        },
        agent_id="agent-demo-1"
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 4. Escribir datos
    print("\n4️⃣  Insertando nuevo usuario:")
    result = mcp_server.handle_tool_call(
        tool_name="write_data",
        params={
            "table_name": "usuarios",
            "operation": "INSERT",
            "data": {
                "nombre": "Juan Pérez",
                "email": "juan@example.com",
                "edad": 30
            }
        },
        agent_id="agent-demo-1"
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 5. Estado del servidor
    print("\n5️⃣  Estado actual del servidor:")
    status = mcp_server.get_server_status()
    print(json.dumps(status, indent=2, ensure_ascii=False))


def example_with_llm_simulation():
    """
    Simula cómo un LLM interactuaría con el servidor MCP
    """
    
    print("\n" + "=" * 60)
    print("EJEMPLO: Simulación de LLM")
    print("=" * 60)
    
    # Simular que el LLM quiere hacer una tarea
    agent_id = "llm-agent-001"
    task_description = "Obtén el contexto necesario para consultar la tabla de usuarios"
    
    print(f"\nAgente: {agent_id}")
    print(f"Tarea: {task_description}")
    
    # 1. LLM obtiene contexto optimizado
    print("\n▶ Paso 1: Obtener contexto optimizado (Arquitectura A2A)")
    result = mcp_server.handle_tool_call(
        tool_name="get_optimized_context",
        params={
            "agent_id": agent_id,
            "task_description": task_description,
            "preferred_tables": ["usuarios"]
        },
        agent_id=agent_id
    )
    print(f"Contexto obtenido:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 2. LLM registra el agente
    print("\n▶ Paso 2: Registrar agente en el servidor")
    agent_config = {
        "model": "claude-3-opus",
        "temperature": 0.7,
        "max_tokens": 2048
    }
    
    mcp_server.register_agent(agent_id, agent_config)
    print(f"✓ Agente {agent_id} registrado")
    
    # 3. LLM ejecuta una lectura
    print("\n▶ Paso 3: Leer datos de usuarios")
    result = mcp_server.handle_tool_call(
        tool_name="read_data",
        params={
            "table_name": "usuarios",
            "limit": 5
        },
        agent_id=agent_id
    )
    
    if result.get("result", {}).get("success"):
        print(f"✓ {result['result']['row_count']} usuarios leídos")
    else:
        print(f"✗ Error: {result['result']['message']}")
    
    # 4. Estado final
    print("\n▶ Paso 4: Estado final del servidor")
    status = mcp_server.get_server_status()
    print(f"Agentes conectados: {status['agents_count']}")
    print(f"Logs en historial: {status['message_history_size']}")


if __name__ == "__main__":
    try:
        # Ejecutar ejemplos
        example_basic_usage()
        example_with_llm_simulation()
        
        print("\n" + "=" * 60)
        print("✓ Ejemplos completados exitosamente")
        print("=" * 60)
    
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        mcp_server.shutdown()
