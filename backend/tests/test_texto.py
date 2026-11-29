from app.utils.texto import limpiar, lista_sin_repetidos, normalizar


def test_limpiar_quita_espacios_sobrantes():
    assert limpiar("  Visual   Basic \n") == "Visual Basic"


def test_normalizar_ignora_mayusculas_tildes_y_espacios():
    assert normalizar("  Pythón ") == "python"
    assert normalizar("Diseño  CAD") == "diseno cad"
    assert normalizar("ISO 13485") == "iso 13485"


def test_lista_sin_repetidos_conserva_orden_y_primera_forma():
    entrada = ["Madrid", " madrid ", "", "Barcelona", "MÁDRID", "  "]
    assert lista_sin_repetidos(entrada) == ["Madrid", "Barcelona"]
