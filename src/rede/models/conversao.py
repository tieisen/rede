from datetime import date, datetime
from typing import Any

# JSON bruto recebido ou enviado às APIs externas
Json = dict[str, Any]

def paraInt(valor:Any) -> int | None:
    """
        Converte para int. Retorna None se o valor for vazio.
    """

    if valor is None or valor == '':
        return None
    return int(valor)

def paraFloat(valor:Any) -> float | None:
    """
        Converte para float. Retorna None se o valor for vazio.
    """

    if valor is None or valor == '':
        return None
    return float(valor)

def paraData(valor:Any, formato:str) -> date | None:
    """
        Converte texto em date usando o formato informado.
        Ignora a hora, se houver (ex.: '14/12/2026 00:00:00').
        Retorna None se o valor for vazio.
    """

    if valor is None or valor == '':
        return None
    if isinstance(valor, date):
        return valor
    return datetime.strptime(str(valor)[:10], formato).date()

def paraDataRede(valor:Any) -> date | None:
    """
        Converte data da Rede (AAAA-MM-DD).
    """

    return paraData(valor, '%Y-%m-%d')

def paraDataSankhya(valor:Any) -> date | None:
    """
        Converte data do Sankhya (DD/MM/AAAA).
    """

    return paraData(valor, '%d/%m/%Y')

def formatarDataSankhya(valor:date | None) -> str | None:
    """
        Formata date no padrão do Sankhya (DD/MM/AAAA).
    """

    return valor.strftime('%d/%m/%Y') if valor else None
