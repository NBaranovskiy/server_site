def calculate_stats(values):
    return {
        "sum": sum(values),
        "max": max(values) if values else 0,
        "count": len([v for v in values if v > 0])
    }