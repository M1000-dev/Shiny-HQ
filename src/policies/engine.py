def enforce(plan, *, web='unspecified', max_words=0):
    """Los valores provienen del usuario/cliente de confianza, no del modelo."""
    if web not in ('allowed','forbidden','unspecified') or type(max_words) is not int or max_words<0:
        raise ValueError('Contrato externo inválido')
    if plan['web_policy'] != web or plan['max_words'] != max_words:
        raise ValueError('Plan contradice contrato de requisitos')
    return plan

def can_use(tool, permissions, *, web='unspecified'):
    if tool=='web': return permissions.get('web') is True and web=='allowed'
    # Ninguna otra herramienta habilitada en esta versión.
    return False
