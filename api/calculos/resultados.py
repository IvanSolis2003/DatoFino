def acierto(mercado, pronostico, linea, marcador):
    if marcador is None:
        return None
    local, visita = (int(goles) for goles in marcador.split("-"))
    if mercado == "ganador":
        real = "local" if local > visita else "visita" if visita > local else "empate"
        return pronostico == real
    if mercado == "ambos_marcan":
        return pronostico == ("si" if local and visita else "no")
    if mercado == "total_goles" and linea is not None and linea % 0.5 == 0 and local + visita != linea:
        return pronostico == ("mas" if local + visita > linea else "menos")
    return None
