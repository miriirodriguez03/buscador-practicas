"""Huella de una oferta: identifica la misma oferta aunque venga de fuentes distintas.

Versión inicial (empresa + título + ciudad normalizados). En el paso 2.6 se usará
para fusionar duplicados entre fuentes y se afinará si hace falta.
"""
import hashlib

from app.utils.texto import normalizar


def calcular_huella(empresa: str, titulo: str, ubicacion: str | None) -> str:
    ciudad = (ubicacion or "").split(",")[0]
    clave = "|".join(normalizar(parte) for parte in (empresa, titulo, ciudad))
    return hashlib.sha256(clave.encode("utf-8")).hexdigest()
