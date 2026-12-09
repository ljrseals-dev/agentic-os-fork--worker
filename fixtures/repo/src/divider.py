def vout(vin, r1, r2):
    """Return the divider output voltage."""
    return vin * r2 / (r1 + r2)
