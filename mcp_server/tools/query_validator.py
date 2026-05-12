"""
Validador de consultas SQL para prevenir inyecciones y errores
"""

import re
import sqlparse
from sqlparse.sql import IdentifierList, Identifier, Parenthesis, Token
from typing import Tuple, List
import logging

from ..config import server_config

logger = logging.getLogger(__name__)


class SQLValidator:
    """Validador de consultas SQL con múltiples capas de seguridad"""
    
    # Palabras clave peligrosas no permitidas en consultas
    DANGEROUS_KEYWORDS = {
        'DROP', 'TRUNCATE', 'DELETE FROM', 'ALTER', 'CREATE',
        'EXEC', 'EXECUTE', 'xp_', 'sp_', '--', ';', 'GO'
    }
    
    # Palabras clave permitidas para SELECT
    ALLOWED_SELECT_KEYWORDS = {
        'SELECT', 'FROM', 'WHERE', 'AND', 'OR', 'JOIN', 'LEFT',
        'RIGHT', 'INNER', 'OUTER', 'ON', 'ORDER BY', 'GROUP BY',
        'HAVING', 'LIMIT', 'OFFSET', 'AS', 'DISTINCT', 'COUNT',
        'SUM', 'AVG', 'MAX', 'MIN'
    }
    
    # Palabras clave permitidas para INSERT/UPDATE
    ALLOWED_WRITE_KEYWORDS = {
        'INSERT', 'INTO', 'VALUES', 'UPDATE', 'SET', 'WHERE'
    }
    
    @staticmethod
    def _get_keywords(query: str) -> set:
        """Extrae palabras clave de una consulta"""
        parsed = sqlparse.parse(query)
        if not parsed:
            return set()
        
        keywords = set()
        for token in parsed[0].tokens:
            if token.ttype is None and not token.is_whitespace:
                keywords.add(token.value.upper())
        
        return keywords
    
    @staticmethod
    def _check_injection_patterns(query: str) -> bool:
        """Detecta patrones comunes de inyección SQL"""
        dangerous_patterns = [
            r"('\s*OR\s*'1'\s*=\s*'1)",  # OR '1'='1
            r"(;.*DROP)",                   # ; DROP
            r"(\*\s*FROM)",                 # * FROM (comentarios)
            r"(--\s*)",                     # SQL comments
            r"(/\*.*\*/)",                  # /* */ comments
            r"(xp_|sp_)",                   # System procedures
            r"(EXEC|EXECUTE)",              # EXEC keyword
            r"(UNION.*SELECT)",             # UNION injection
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                logger.warning(f"Patrón de inyección detectado: {pattern}")
                return False
        
        return True
    
    @classmethod
    def validate_read_query(cls, query: str) -> Tuple[bool, str]:
        """
        Valida una consulta de lectura (SELECT)
        
        Returns:
            (es_válida, mensaje)
        """
        if not query or not isinstance(query, str):
            return False, "Consulta vacía o tipo inválido"
        
        query = query.strip()
        
        # Validar inyecciones
        if not cls._check_injection_patterns(query):
            return False, "Consulta contiene patrones de inyección SQL"
        
        # Parsear con sqlparse
        try:
            parsed = sqlparse.parse(query)
            if not parsed:
                return False, "No se pudo parsear la consulta"
            
            statement = parsed[0]
            
            # Verificar que es SELECT
            first_keyword = str(statement.tokens[0]).upper().strip()
            if 'SELECT' not in first_keyword:
                return False, "Solo se permiten consultas SELECT"
            
            # Verificar que no contiene palabras clave peligrosas
            query_upper = query.upper()
            for keyword in cls.DANGEROUS_KEYWORDS:
                if keyword in query_upper:
                    return False, f"Palabra clave peligrosa detectada: {keyword}"
            
            return True, "Consulta válida"
        
        except Exception as e:
            logger.error(f"Error validando consulta: {e}")
            return False, f"Error de validación: {str(e)}"
    
    @classmethod
    def validate_write_query(cls, query: str, allowed_tables: List[str]) -> Tuple[bool, str]:
        """
        Valida una consulta de escritura (INSERT, UPDATE)
        
        Args:
            query: Consulta SQL
            allowed_tables: Lista de tablas permitidas para escribir
        
        Returns:
            (es_válida, mensaje)
        """
        if not query or not isinstance(query, str):
            return False, "Consulta vacía o tipo inválido"
        
        query = query.strip()
        
        # Validar inyecciones
        if not cls._check_injection_patterns(query):
            return False, "Consulta contiene patrones de inyección SQL"
        
        try:
            parsed = sqlparse.parse(query)
            if not parsed:
                return False, "No se pudo parsear la consulta"
            
            statement = parsed[0]
            query_upper = query.upper()
            
            # Verificar tipo de operación
            first_keyword = str(statement.tokens[0]).upper().strip()
            is_insert = 'INSERT' in first_keyword
            is_update = 'UPDATE' in first_keyword
            
            if not (is_insert or is_update):
                return False, "Solo se permiten consultas INSERT o UPDATE"
            
            # Verificar que no contiene palabras clave peligrosas
            for keyword in cls.DANGEROUS_KEYWORDS:
                if keyword in query_upper:
                    return False, f"Palabra clave peligrosa detectada: {keyword}"
            
            # Extraer tabla destino
            table_name = cls._extract_table_name(query, is_insert)
            if not table_name:
                return False, "No se pudo determinar la tabla destino"
            
            # Verificar que la tabla está permitida
            if table_name not in allowed_tables:
                return False, f"Tabla no permitida: {table_name}"
            
            return True, "Consulta válida"
        
        except Exception as e:
            logger.error(f"Error validando consulta de escritura: {e}")
            return False, f"Error de validación: {str(e)}"
    
    @staticmethod
    def _extract_table_name(query: str, is_insert: bool = False) -> str:
        """Extrae el nombre de la tabla de una consulta"""
        try:
            parsed = sqlparse.parse(query)
            if not parsed:
                return ""
            
            tokens = list(parsed[0].flatten())
            
            # Para INSERT, buscar después de INTO
            # Para UPDATE, buscar la palabra siguiente a UPDATE
            for i, token in enumerate(tokens):
                if token.ttype is None and token.value.upper() == 'INTO':
                    # Siguiente token que no sea whitespace
                    for j in range(i + 1, len(tokens)):
                        if not tokens[j].is_whitespace:
                            return tokens[j].value
                
                elif token.ttype is None and token.value.upper() == 'UPDATE':
                    for j in range(i + 1, len(tokens)):
                        if not tokens[j].is_whitespace:
                            return tokens[j].value
            
            return ""
        except Exception as e:
            logger.error(f"Error extrayendo tabla: {e}")
            return ""
    
    @staticmethod
    def sanitize_query(query: str) -> str:
        """
        Sanitiza una consulta removiendo caracteres peligrosos
        NOTA: Usar parametrized queries es preferible
        """
        # Remover comentarios
        query = re.sub(r'--.*$', '', query, flags=re.MULTILINE)
        query = re.sub(r'/\*.*?\*/', '', query, flags=re.DOTALL)
        
        return query.strip()


# Instancia global
sql_validator = SQLValidator()
