"""Limpieza y normalización de textos."""
import unicodedata


def limpiar(texto: str) -> str:
    """Quita espacios sobrantes: "  Visual   Basic " -> "Visual Basic"."""
    return " ".join(texto.split())


def normalizar(texto: str) -> str:
    """Clave para comparar textos sin importar mayúsculas, tildes ni espacios.

    "  Pythón " -> "python" · "Diseño  CAD" -> "diseno cad"
    """
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return limpiar(sin_tildes).casefold()


def lista_sin_repetidos(textos: list[str]) -> list[str]:
    """Limpia cada texto, quita los vacíos y los repetidos (sin importar mayúsculas ni
    tildes) y conserva el orden y la forma en que se escribió la primera vez."""
    vistos: set[str] = set()
    resultado: list[str] = []
    for texto in textos:
        limpio = limpiar(texto)
        clave = normalizar(limpio)
        if clave and clave not in vistos:
            vistos.add(clave)
            resultado.append(limpio)
    return resultado
