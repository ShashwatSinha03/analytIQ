"""Result sanitization and formatting helpers for machine learning responses."""

import math
from typing import Any, Dict


def sanitize_dict_values(d: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively sanitize float values in dictionaries to replace NaN/Inf with None."""
    sanitized = {}
    for k, v in d.items():
        if isinstance(v, float):
            if math.isnan(v) or math.isinf(v):
                sanitized[k] = None
            else:
                sanitized[k] = round(v, 4)
        elif isinstance(v, dict):
            sanitized[k] = sanitize_dict_values(v)
        elif isinstance(v, list):
            sanitized[k] = [
                sanitize_dict_values(item) if isinstance(item, dict)
                else (None if isinstance(item, float) and (math.isnan(item) or math.isinf(item)) else item)
                for item in v
            ]
        else:
            sanitized[k] = v
    return sanitized
