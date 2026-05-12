"""
Gestor de contexto para optimizar la ventana de contexto del LLM
Implementa estrategias inteligentes para enviar solo esquemas relevantes
"""

from typing import Dict, List, Optional, Set
import logging
from collections import OrderedDict

from .database import db_manager
from .config import server_config

logger = logging.getLogger(__name__)


class ContextManager:
    """
    Gestiona dinámicamente qué información de esquema se envía al agente
    para optimizar la ventana de contexto
    """
    
    def __init__(self):
        self.cached_schemas: Dict[str, Dict] = {}
        self.table_usage_frequency: Dict[str, int] = OrderedDict()
        self.max_context_tokens = server_config.max_context_tokens
        self.min_context_tokens = server_config.min_context_tokens
        self.tokens_per_schema = 500  # Estimación: cada schema ocupa ~500 tokens
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estima tokens en un texto (aproximación: 1 token ≈ 4 caracteres)
        """
        return len(text) // 4
    
    def get_relevant_schemas(
        self,
        query_intent: str,
        mentioned_tables: Optional[List[str]] = None
    ) -> Dict[str, Dict]:
        """
        Retorna solo los esquemas relevantes basado en la intención de la consulta
        
        Args:
            query_intent: Descripción de lo que el agente necesita hacer
            mentioned_tables: Tablas mencionadas explícitamente (si las hay)
        
        Returns:
            Dict con esquemas relevantes
        """
        try:
            all_tables = db_manager.list_all_tables()
            
            if not all_tables:
                logger.warning("No se encontraron tablas en la base de datos")
                return {}
            
            # Si se mencionan tablas explícitamente, usarlas como base
            if mentioned_tables:
                relevant_tables = [t for t in mentioned_tables if t in all_tables]
            else:
                # Inferir tablas relevantes del intent
                relevant_tables = self._infer_relevant_tables(query_intent, all_tables)
            
            # Obtener esquemas con control de contexto
            schemas = {}
            current_tokens = 0
            
            for table in relevant_tables[:server_config.max_query_complexity]:
                # Validar que tenemos espacio para este esquema
                if current_tokens + self.tokens_per_schema > self.max_context_tokens:
                    logger.warning(
                        f"Límite de contexto alcanzado. "
                        f"Enviando {len(schemas)}/{len(relevant_tables)} esquemas"
                    )
                    break
                
                # Obtener y cachear esquema
                if table not in self.cached_schemas:
                    schema = db_manager.get_table_schema(table)
                    self.cached_schemas[table] = schema
                else:
                    schema = self.cached_schemas[table]
                
                if schema:
                    schemas[table] = schema
                    current_tokens += self.tokens_per_schema
                    
                    # Registrar uso para optimizaciones futuras
                    self.table_usage_frequency[table] = \
                        self.table_usage_frequency.get(table, 0) + 1
            
            logger.info(
                f"Contexto enviado: {current_tokens} tokens, "
                f"{len(schemas)} tablas"
            )
            
            return schemas
        
        except Exception as e:
            logger.error(f"Error obteniendo esquemas relevantes: {e}")
            return {}
    
    def _infer_relevant_tables(self, intent: str, available_tables: List[str]) -> List[str]:
        """
        Usa heurísticas para inferir qué tablas son relevantes del intent
        """
        intent_lower = intent.lower()
        relevant = []
        
        # Estrategia 1: Búsqueda por nombre de tabla
        for table in available_tables:
            if table in intent_lower:
                relevant.append(table)
        
        # Estrategia 2: Si no se encontraron tablas, usar las más frecuentes
        if not relevant:
            sorted_by_freq = sorted(
                self.table_usage_frequency.items(),
                key=lambda x: x[1],
                reverse=True
            )
            relevant = [t for t, _ in sorted_by_freq[:3]]
        
        # Estrategia 3: Si aún no hay coincidencias, retornar primeras N tablas
        if not relevant:
            relevant = available_tables[:3]
        
        return relevant
    
    def get_context_summary(self) -> str:
        """
        Genera un resumen del contexto actual para debug
        """
        summary = "=== Context Manager Summary ===\n"
        summary += f"Cached Schemas: {len(self.cached_schemas)}\n"
        summary += f"Table Usage Frequency:\n"
        
        for table, freq in sorted(
            self.table_usage_frequency.items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]:
            summary += f"  - {table}: {freq} accesos\n"
        
        return summary
    
    def clear_cache(self):
        """Limpia la caché de esquemas"""
        self.cached_schemas.clear()
        logger.info("✓ Caché de esquemas limpiado")
    
    def optimize_for_agent(
        self,
        agent_id: str,
        preferred_tables: Optional[List[str]] = None
    ) -> Dict[str, Dict]:
        """
        Optimiza el contexto para un agente específico
        
        Útil para Arquitectura A2A: cada agente recibe solo lo que necesita
        """
        schemas = {}
        
        if preferred_tables:
            for table in preferred_tables:
                if table not in self.cached_schemas:
                    schema = db_manager.get_table_schema(table)
                    self.cached_schemas[table] = schema
                else:
                    schema = self.cached_schemas[table]
                
                if schema:
                    schemas[table] = schema
        
        logger.info(f"Contexto optimizado para agente {agent_id}: {len(schemas)} tablas")
        return schemas


# Instancia global
context_manager = ContextManager()
