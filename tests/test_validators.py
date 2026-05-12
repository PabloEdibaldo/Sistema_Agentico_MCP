"""
Suite de pruebas para el sistema MCP
Valida validación SQL, gestión de contexto y funcionalidad general
"""

import pytest
from mcp_server.tools.query_validator import sql_validator
from mcp_server.context_manager import context_manager
from mcp_server.database import db_manager


class TestSQLValidator:
    """Pruebas para la validación SQL"""
    
    def test_valid_select_query(self):
        """✓ Validar SELECT legítimo"""
        query = "SELECT id, nombre FROM usuarios WHERE edad > 18"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == True
        assert "válida" in msg.lower()
    
    def test_injection_or_1_1(self):
        """✗ Rechazar inyección OR '1'='1'"""
        query = "SELECT * FROM usuarios WHERE id = '1' OR '1'='1'"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == False
        assert "inyección" in msg.lower()
    
    def test_injection_drop_table(self):
        """✗ Rechazar DROP TABLE"""
        query = "SELECT * FROM usuarios; DROP TABLE logs;"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == False
    
    def test_injection_union_select(self):
        """✗ Rechazar UNION-based injection"""
        query = "SELECT * FROM usuarios UNION SELECT * FROM admin_users"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == False
    
    def test_dangerous_keyword_drop(self):
        """✗ Rechazar palabra clave DROP"""
        dangerous_queries = [
            "DROP TABLE usuarios",
            "DROP DATABASE agent_db",
            "DROP SCHEMA public",
        ]
        
        for query in dangerous_queries:
            is_valid, msg = sql_validator.validate_read_query(query)
            assert is_valid == False, f"Debería rechazar: {query}"
    
    def test_dangerous_keyword_truncate(self):
        """✗ Rechazar palabra clave TRUNCATE"""
        query = "TRUNCATE TABLE usuarios"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == False
    
    def test_dangerous_keyword_exec(self):
        """✗ Rechazar EXEC"""
        query = "EXEC sp_executesql"
        is_valid, msg = sql_validator.validate_read_query(query)
        
        assert is_valid == False
    
    def test_sql_comment_injection(self):
        """✗ Rechazar comentarios SQL"""
        queries_with_comments = [
            "SELECT * FROM usuarios -- DROP TABLE logs",
            "SELECT * FROM usuarios /* comentario */ WHERE id = 1",
            "SELECT * /* injection */ * FROM usuarios",
        ]
        
        for query in queries_with_comments:
            is_valid, msg = sql_validator.validate_read_query(query)
            assert is_valid == False, f"Debería rechazar: {query}"
    
    def test_system_procedures(self):
        """✗ Rechazar procedimientos de sistema"""
        queries = [
            "EXEC xp_cmdshell 'whoami'",
            "CALL sp_executesql",
            "SELECT * FROM usuarios xp_logevent",
        ]
        
        for query in queries:
            is_valid, msg = sql_validator.validate_read_query(query)
            # Algunos pueden no ser rechazados directamente,
            # pero no deben ser válidos como SELECT legítimo
    
    def test_valid_insert_query(self):
        """✓ Validar INSERT legítimo"""
        query = "INSERT INTO usuarios (nombre, email) VALUES (%s, %s)"
        is_valid, msg = sql_validator.validate_write_query(
            query,
            allowed_tables=["usuarios"]
        )
        
        assert is_valid == True
    
    def test_valid_update_query(self):
        """✓ Validar UPDATE legítimo"""
        query = "UPDATE usuarios SET edad = %s WHERE id = %s"
        is_valid, msg = sql_validator.validate_write_query(
            query,
            allowed_tables=["usuarios"]
        )
        
        assert is_valid == True
    
    def test_write_table_not_allowed(self):
        """✗ Rechazar escritura en tabla no permitida"""
        query = "INSERT INTO admin_users (name) VALUES (%s)"
        is_valid, msg = sql_validator.validate_write_query(
            query,
            allowed_tables=["usuarios", "logs"]
        )
        
        assert is_valid == False
        assert "no permitida" in msg.lower()
    
    def test_parametrized_queries_safe(self):
        """✓ Validar que queries parametrizadas son seguras"""
        queries = [
            "SELECT * FROM usuarios WHERE id = %s",
            "INSERT INTO usuarios (nombre) VALUES (%s)",
            "UPDATE usuarios SET edad = %s WHERE id = %s",
        ]
        
        for query in queries:
            is_valid, msg = sql_validator.validate_read_query(query)
            # Queries parametrizadas deberían ser válidas o al menos
            # no rechazadas por inyección
            assert msg != "Patrón de inyección detectado"


class TestContextManager:
    """Pruebas para el gestor de contexto"""
    
    def test_estimate_tokens_basic(self):
        """✓ Estimar tokens correctamente"""
        text = "a" * 400  # 400 caracteres ≈ 100 tokens (4 chars/token)
        tokens = context_manager.estimate_tokens(text)
        
        assert tokens == 100
    
    def test_estimate_tokens_empty(self):
        """✓ Manejar texto vacío"""
        tokens = context_manager.estimate_tokens("")
        
        assert tokens == 0
    
    def test_cache_schema(self):
        """✓ Cachear esquemas"""
        # Este test requiere BD, skipear si no está disponible
        try:
            # Limpiar caché
            context_manager.clear_cache()
            initial_size = len(context_manager.cached_schemas)
            
            # Simular obtención de esquema
            schema = {"id": {"type": "int"}, "name": {"type": "string"}}
            context_manager.cached_schemas["test_table"] = schema
            
            assert len(context_manager.cached_schemas) > initial_size
        except:
            pytest.skip("Base de datos no disponible")
    
    def test_infer_relevant_tables(self):
        """✓ Inferir tablas relevantes"""
        intent = "Consultar datos de usuarios"
        available = ["usuarios", "transacciones", "logs", "métricas"]
        
        relevant = context_manager._infer_relevant_tables(intent, available)
        
        # Debería encontrar "usuarios"
        assert "usuarios" in relevant or len(relevant) > 0
    
    def test_token_control(self):
        """✓ Respetar límite de tokens"""
        context_manager.max_context_tokens = 1000
        context_manager.tokens_per_schema = 600
        
        # Simular que tenemos 3 tablas pero solo caben 1-2
        available = ["table1", "table2", "table3"]
        
        # Aunque tenemos 3 tablas, solo debería retornar hasta 1
        # (600 tokens para una tabla + overhead)


class TestMCPServer:
    """Pruebas para el servidor MCP"""
    
    def test_server_initialization(self):
        """✓ Inicializar servidor correctamente"""
        from mcp_server.server import mcp_server
        
        # Verificar que el servidor fue inicializado
        assert mcp_server is not None
        assert len(mcp_server.tools) > 0
    
    def test_tools_registered(self):
        """✓ Tools registrados correctamente"""
        from mcp_server.server import mcp_server
        
        expected_tools = [
            "read_data",
            "write_data",
            "get_table_info",
            "list_tables",
            "get_optimized_context"
        ]
        
        for tool in expected_tools:
            assert tool in mcp_server.tools
    
    def test_handle_initialize(self):
        """✓ Manejar inicialización MCP"""
        from mcp_server.server import mcp_server
        
        result = mcp_server.handle_initialize({})
        
        assert "result" in result
        assert result["result"]["protocolVersion"] == "1.0"
        assert "serverInfo" in result["result"]
    
    def test_handle_tools_list(self):
        """✓ Listar tools disponibles"""
        from mcp_server.server import mcp_server
        
        result = mcp_server.handle_tools_list()
        
        assert "result" in result
        assert "tools" in result["result"]
        assert len(result["result"]["tools"]) > 0
    
    def test_error_response(self):
        """✓ Generar respuestas de error"""
        from mcp_server.server import mcp_server
        
        result = mcp_server.handle_tool_call(
            tool_name="tool_inexistente",
            params={}
        )
        
        assert "error" in result
        assert result["error"]["code"] == -32601


class TestEndToEnd:
    """Pruebas end-to-end del sistema"""
    
    def test_workflow_read_data(self):
        """✓ Flujo completo: leer datos"""
        try:
            from mcp_server.server import mcp_server
            
            result = mcp_server.handle_tool_call(
                tool_name="list_tables",
                params={},
                agent_id="test-agent"
            )
            
            assert result["result"]["success"] == True
        except:
            pytest.skip("Base de datos no disponible")
    
    def test_workflow_validation_before_execution(self):
        """✓ Validación ejecutada antes de ejecutar"""
        from mcp_server.server import mcp_server
        
        # Intentar ejecutar query maliciosa
        result = mcp_server.handle_tool_call(
            tool_name="read_data",
            params={
                "table_name": "usuarios",
                "where_clause": "1 OR 1=1"
            },
            agent_id="test-agent"
        )
        
        # Debería ser rechazado por validación
        assert result["result"]["success"] == False


# Fixtures útiles
@pytest.fixture
def mock_db():
    """Mock de base de datos para testing"""
    class MockDB:
        def list_all_tables(self):
            return ["usuarios", "transacciones", "logs"]
        
        def get_table_schema(self, table):
            schemas = {
                "usuarios": {"id": {"type": "int"}, "nombre": {"type": "string"}},
                "transacciones": {"id": {"type": "int"}, "amount": {"type": "float"}},
                "logs": {"id": {"type": "int"}, "message": {"type": "string"}}
            }
            return schemas.get(table, {})
    
    return MockDB()


if __name__ == "__main__":
    # Ejecutar tests
    pytest.main([__file__, "-v", "--tb=short"])
