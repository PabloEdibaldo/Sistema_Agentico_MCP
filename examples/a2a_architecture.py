"""
Ejemplo de Arquitectura A2A (Agent-to-Agent)
Demuestra cómo múltiples agentes pueden comunicarse y coordinar a través del servidor MCP
"""

import json
from typing import List, Dict, Any
from dataclasses import dataclass
from mcp_server.server import mcp_server


@dataclass
class Agent:
    """Representa un agente en la arquitectura A2A"""
    id: str
    role: str
    preferred_tables: List[str]
    capabilities: List[str]


class MultiAgentOrchestrator:
    """
    Gestor de múltiples agentes que coordinan a través del servidor MCP
    Implementa Arquitectura A2A
    """
    
    def __init__(self):
        self.agents: Dict[str, Agent] = {}
        self.coordination_log: List[Dict[str, Any]] = []
    
    def register_agent(self, agent: Agent):
        """Registra un agente en el orquestador"""
        self.agents[agent.id] = agent
        
        # Registrar en el servidor MCP
        mcp_server.register_agent(
            agent_id=agent.id,
            agent_config={
                "role": agent.role,
                "preferred_tables": agent.preferred_tables,
                "capabilities": agent.capabilities
            }
        )
        
        print(f"✓ Agente registrado: {agent.id} ({agent.role})")
    
    def coordinate_agents(self, task: str):
        """
        Orquesta múltiples agentes para completar una tarea
        Demuestra escalabilidad del sistema MCP
        """
        print(f"\n{'='*60}")
        print(f"COORDINACIÓN A2A: {task}")
        print(f"{'='*60}")
        
        for agent_id, agent in self.agents.items():
            print(f"\n▶ Agente: {agent_id} ({agent.role})")
            
            # Obtener contexto optimizado para este agente
            result = mcp_server.handle_tool_call(
                tool_name="get_optimized_context",
                params={
                    "agent_id": agent_id,
                    "task_description": task,
                    "preferred_tables": agent.preferred_tables
                },
                agent_id=agent_id
            )
            
            context_result = result.get("result", {})
            if context_result.get("success"):
                print(f"  Tokens utilizados: ~{context_result.get('estimated_tokens', 0)}")
                print(f"  Tablas recibidas: {list(context_result.get('schemas', {}).keys())}")
            else:
                print(f"  ✗ Error: {context_result.get('message')}")
            
            # Registrar en log de coordinación
            self.coordination_log.append({
                "agent_id": agent_id,
                "role": agent.role,
                "context_tokens": context_result.get('estimated_tokens', 0),
                "status": "context_received"
            })
    
    def demonstrate_parallelization(self):
        """
        Demuestra cómo el sistema puede manejar múltiples agentes en paralelo
        Cada agente recibe contexto optimizado independientemente
        """
        print(f"\n{'='*60}")
        print("DEMOSTRACIÓN: Paralelización A2A")
        print(f"{'='*60}")
        
        # Simular invocaciones paralelas (en orden secuencial para demostración)
        for agent_id, agent in self.agents.items():
            
            # Cada agente obtiene su propio contexto optimizado
            print(f"\n[Paralelo] Agente {agent_id}:")
            
            result = mcp_server.handle_tool_call(
                tool_name="get_optimized_context",
                params={
                    "agent_id": agent_id,
                    "task_description": "Procesar datos en paralelo",
                    "preferred_tables": agent.preferred_tables
                },
                agent_id=agent_id
            )
            
            # En un sistema real, estas invocaciones serían concurrentes
            # usando asyncio o threading
            context_result = result.get("result", {})
            print(f"  Status: {'✓' if context_result.get('success') else '✗'}")
            print(f"  Tokens: ~{context_result.get('estimated_tokens', 0)}")


def example_a2a_architecture():
    """Ejemplo completo de Arquitectura A2A"""
    
    print("\n" + "="*70)
    print("ARQUITECTURA A2A - AGENTES MÚLTIPLES EN COORDINACIÓN")
    print("="*70)
    
    # Crear orquestador
    orchestrator = MultiAgentOrchestrator()
    
    # Definir agentes especializados
    agents = [
        Agent(
            id="analytics-agent",
            role="Analista de Datos",
            preferred_tables=["usuarios", "transacciones", "métricas"],
            capabilities=["read", "aggregations", "reporting"]
        ),
        Agent(
            id="data-validator-agent",
            role="Validador de Datos",
            preferred_tables=["usuarios", "logs"],
            capabilities=["read", "validation", "audit"]
        ),
        Agent(
            id="reporting-agent",
            role="Generador de Reportes",
            preferred_tables=["reportes", "usuarios"],
            capabilities=["read", "write", "generate"]
        ),
        Agent(
            id="pipeline-agent",
            role="Coordinador de Pipeline",
            preferred_tables=["all"],  # Acceso amplio
            capabilities=["orchestrate", "monitor", "execute"]
        )
    ]
    
    # Registrar agentes
    for agent in agents:
        orchestrator.register_agent(agent)
    
    # Demostración 1: Coordinación de agentes
    orchestrator.coordinate_agents("Procesar datos diarios del sistema")
    
    # Demostración 2: Paralelización
    orchestrator.demonstrate_parallelization()
    
    # Reporte de coordinación
    print(f"\n{'='*60}")
    print("REPORTE DE COORDINACIÓN")
    print(f"{'='*60}")
    print(f"Agentes activos: {len(orchestrator.agents)}")
    print(f"Eventos de coordinación: {len(orchestrator.coordination_log)}")
    
    # Estadísticas de tokens
    total_tokens = sum(
        log.get("context_tokens", 0)
        for log in orchestrator.coordination_log
    )
    print(f"Tokens totales utilizados: ~{total_tokens}")
    print(f"Tokens promedio por agente: ~{total_tokens // len(orchestrator.coordination_log) if orchestrator.coordination_log else 0}")
    
    # Mostrar por agente
    print("\nDesglose por agente:")
    for log in orchestrator.coordination_log:
        print(f"  {log['agent_id']}: {log['context_tokens']} tokens")
    
    return orchestrator


def example_inter_agent_communication():
    """
    Demuestra cómo agentes pueden comunicarse entre sí
    a través del servidor MCP
    """
    
    print(f"\n{'='*70}")
    print("COMUNICACIÓN INTER-AGENTE A2A")
    print(f"{'='*70}")
    
    # Escenario: Un agente obtiene datos y otro los procesa
    
    print("\nEscenario: Pipeline de procesamiento de datos\n")
    
    # Agente 1: Extrae datos
    print("1️⃣  Agente 'data-extractor' extrae datos:")
    result1 = mcp_server.handle_tool_call(
        tool_name="read_data",
        params={
            "table_name": "usuarios",
            "limit": 5
        },
        agent_id="data-extractor"
    )
    
    extracted_count = result1.get("result", {}).get("row_count", 0)
    print(f"   ✓ Datos extraídos: {extracted_count} registros")
    
    # Agente 2: Procesa datos
    print("\n2️⃣  Agente 'data-processor' procesa datos:")
    
    if result1.get("result", {}).get("success"):
        data = result1.get("result", {}).get("data", [])
        print(f"   Procesando {len(data)} registros...")
        print(f"   ✓ Proceso completado")
    
    # Agente 3: Reporta
    print("\n3️⃣  Agente 'reporter' genera reporte:")
    print(f"   ✓ Reporte generado")
    
    print("\n✓ Pipeline A2A completado exitosamente")


if __name__ == "__main__":
    try:
        # Ejecutar ejemplo de arquitectura A2A
        example_a2a_architecture()
        
        # Ejecutar ejemplo de comunicación inter-agente
        example_inter_agent_communication()
        
        print("\n" + "="*70)
        print("✓ Demostración de Arquitectura A2A completada")
        print("="*70)
    
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        mcp_server.shutdown()
