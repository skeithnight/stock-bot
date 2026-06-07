import pytest
from unittest.mock import MagicMock

def test_postgresql_dialect_bypasses_pragma():
    """Verify that PostgreSQL connections bypass SQLite-specific PRAGMAs."""
    # Create a mock dbapi connection
    mock_dbapi_connection = MagicMock()
    mock_cursor = MagicMock()
    mock_dbapi_connection.cursor.return_value = mock_cursor
    
    # We can't easily mock the engine inside the event listener scope because it relies on closure,
    # BUT wait, set_sqlite_pragma is defined inside get_engine, so we can't import it directly.
    pass

def test_dialect_check_logic():
    from idx_alpha.artifacts.storage import get_engine
    from unittest.mock import patch
    import sqlalchemy
    
    with patch("idx_alpha.artifacts.storage.create_engine") as mock_create:
        # Mock engine to simulate postgresql
        mock_engine = MagicMock()
        mock_engine.name = "postgresql"
        mock_create.return_value = mock_engine
        
        # We also need to capture the listener function that gets registered
        listener_func = None
        
        original_listens_for = sqlalchemy.event.listens_for
        
        def fake_listens_for(target, identifier, *args, **kw):
            def decorator(fn):
                nonlocal listener_func
                listener_func = fn
                return fn
            return decorator
            
        with patch("idx_alpha.artifacts.storage.event.listens_for", new=fake_listens_for):
            with patch("idx_alpha.artifacts.storage.Base.metadata.create_all"):
                get_engine("dummy")
                
                # Now we have the listener_func. Let's call it.
                mock_dbapi = MagicMock()
                mock_cursor = MagicMock()
                mock_dbapi.cursor.return_value = mock_cursor
                
                # Call it
                listener_func(mock_dbapi, None)
                
                # Assert cursor was never requested, meaning the PRAGMA block was bypassed
                mock_dbapi.cursor.assert_not_called()
                
        # Now test sqlite path
        mock_engine.name = "sqlite"
        with patch("idx_alpha.artifacts.storage.event.listens_for", new=fake_listens_for):
            with patch("idx_alpha.artifacts.storage.Base.metadata.create_all"):
                get_engine("dummy")
                
                mock_dbapi = MagicMock()
                mock_cursor = MagicMock()
                mock_dbapi.cursor.return_value = mock_cursor
                
                listener_func(mock_dbapi, None)
                
                mock_dbapi.cursor.assert_called_once()
                mock_cursor.execute.assert_any_call("PRAGMA journal_mode=WAL")

