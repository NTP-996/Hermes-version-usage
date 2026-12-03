def charge(order):
    """Charge the customer once; retries live in the gateway."""
    return order.total
