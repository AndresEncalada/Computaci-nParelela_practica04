"""Excepciones propias, para que la interfaz distinga un dato inválido de un fallo interno."""


class ErrorDistribucion(Exception):
    """Base de los errores previstos por la aplicación."""


class ParametrosInvalidos(ErrorDistribucion):
    """Un parámetro de ejecución está fuera de rango o tiene un tipo incorrecto."""


class ConfiguracionInvalida(ErrorDistribucion):
    """El archivo del caso no existe, no es JSON o su contenido no es coherente."""
