from dataclasses import dataclass, field
from src.rede.models.rede import ParcelaResumo

@dataclass
class RetornoRotina:
    """
        Retorno padrão das rotinas.
    """

    sucesso: bool = False
    mensagem: str = ""

@dataclass
class RetornoRegistro(RetornoRotina):
    """
        Retorno de RotinaService.registrarDadosPagamento, com as parcelas encontradas.
    """

    dados: list[ParcelaResumo] = field(default_factory=list)

@dataclass
class InfoApi:
    """
        Retorno do health check (/info).
    """

    status: str
    health: str
    version: str
