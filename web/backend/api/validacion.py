"""Validación del registro anónimo de una consulta (HU_02e, RNF_02).

Solo pasan los campos previstos y con el tipo esperado: nunca coordenadas, direcciones ni IP.
Los textos solo admiten letras, números, guion y guion bajo, así que no cabe una coordenada.
"""

TEXTO = lambda maximo: {"tipo": str, "maximo": maximo}
ENTERO = {"tipo": (int, float), "minimo": 0, "maximo": 10_000_000}
CAMPOS = {
    "periodo_desde": TEXTO(7), "periodo_hasta": TEXTO(7), "franja": TEXTO(20), "nivel": TEXTO(20),
    "distancia_corta_m": ENTERO, "riesgo_corta": ENTERO,
    "distancia_alternativa_m": ENTERO, "riesgo_alternativa": ENTERO,
    "tiempo_calculo_ms": ENTERO, "resultado": TEXTO(40),
}


def validar(datos):
    """Devuelve (entrada, None) si es válida o (None, mensaje de error)."""
    if not isinstance(datos, dict):
        return None, "Se esperaba un objeto JSON."
    desconocidos = set(datos) - set(CAMPOS)
    if desconocidos:
        return None, "Campos no permitidos: " + ", ".join(sorted(desconocidos))
    entrada = {}
    for campo, regla in CAMPOS.items():
        valor = datos.get(campo)
        if valor is None:
            entrada[campo] = None
            continue
        if isinstance(valor, bool) or not isinstance(valor, regla["tipo"]):
            return None, f"El campo {campo} no tiene el tipo esperado."
        if isinstance(valor, str):
            if len(valor) > regla["maximo"] or not all(c.isalnum() or c in "-_" for c in valor):
                return None, f"El campo {campo} no es válido."
        elif not regla["minimo"] <= valor <= regla["maximo"]:
            return None, f"El campo {campo} está fuera de rango."
        entrada[campo] = valor
    if not entrada["resultado"]:
        return None, "Falta el campo resultado."
    return entrada, None
