from classification.lookups import get_rules

def clear_rules_cache(**kwargs):
    get_rules.cache_clear()
