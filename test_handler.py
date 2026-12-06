import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

@pytest.fixture
def base_payload():
    return {
        "store_url": "myshop.myshopify.com",
        "api_key": "shpat_1234567890abcdef",
        "date_range": {"from": "2024-01-01", "to": "2024-01-31"},
        "tax_jurisdictions": ["BR", "US-CA", "EU"],
        "margin_threshold": 0.15,
        "include_refunds": True
    }

@pytest.fixture
def tenant_ctx():
    return {"access_token": "mock_token_abc_123"}

def test_extract_transaction_data_invariants(base_payload, tenant_ctx):
    """Verifies primary action data extraction invariants."""
    result = execute_action("extract_transaction_data", base_payload, tenant_ctx)
    
    assert result["status"] == "success"
    assert result["data_points"] == 1240
    assert result["sync_enabled"] is True

def test_reconcile_tax_liabilities_edge_cases(base_payload, tenant_ctx):
    """Verifies tax reconciliation with realistic B2B edge-case values."""
    payload = {
        "tax_jurisdictions": ["BR", "US-CA", "EU", "JP", "AU"],
        "adjustment_factor": 1.05
    }
    result = execute_action("reconcile_tax_liabilities", payload, tenant_ctx)
    
    assert result["reconciled"] is True
    assert result["total_liability"] == 4500.50
    assert "BR" in result["jurisdictions"]
    assert "timestamp" in result
    assert len(result["jurisdictions"]) == 5

def test_optimize_margin_rules_thresholds(tenant_ctx):
    """Verifies margin optimization logic with boundary thresholds."""
    # Test low threshold
    res_low = execute_action("optimize_margin_rules", {"margin_threshold": 0.05}, tenant_ctx)
    assert res_low["threshold_applied"] == 0.05
    assert res_low["status"] == "optimized"
    
    # Test high threshold
    res_high = execute_action("optimize_margin_rules", {"margin_threshold": 0.99}, tenant_ctx)
    assert res_high["threshold_applied"] == 0.99

def test_handle_webhook_success_flow(tenant_ctx):
    """Verifies handle_webhook processes supported events correctly."""
    event = "invoice.payment_failed"
    payload = {"invoice_id": "inv_999", "amount": 500.00}
    
    result = handle_webhook(event, payload, tenant_ctx)
    
    assert result["handled"] is True
    assert result["event_type"] == event
    assert result["reconciliation_triggered"] is True
    assert result["details"]["reconciled"] is True

def test_handle_webhook_unsupported_event():
    """Verifies resilience against unsupported webhook event types."""
    result = handle_webhook("order.deleted", {}, {})
    assert result["handled"] is False
    assert result["reason"] == "unsupported_event"

def test_execute_action_invalid_payload():
    """Verifies resilience against non-dict payloads."""
    with pytest.raises(ValueError, match="Invalid payload format"):
        execute_action("extract_transaction_data", ["not", "a", "dict"], {})

def test_execute_action_unknown_action(tenant_ctx):
    """Verifies behavior for undefined action strings."""
    result = execute_action("unknown_operation", {}, tenant_ctx)
    assert result["status"] == "unknown_action"
    assert result["action"] == "unknown_operation"

def test_handle_webhook_payment_overdue(tenant_ctx):
    """Verifies specific handling for PAYMENT_OVERDUE event."""
    result = handle_webhook("PAYMENT_OVERDUE", {"id": 1}, tenant_ctx)
    assert result["handled"] is True
    assert result["status"] == "processed"
    assert result["event_type"] == "PAYMENT_OVERDUE"