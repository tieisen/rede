from typing import Any
from src.rede.models import Json, RegistroDataset
from src.rede.utils.log import set_logger
logger = set_logger(__name__)

URL_GATEWAY:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr'

def formatarRetorno(res:Json) -> list[dict[str, Any]]:
    """
        Converte a resposta da API Sankhya em linhas com as chaves (nomes das colunas) em minúsculo.

        Aceita retornos de DbExplorerSP.executeQuery, CRUDServiceProvider.loadView
        e CRUDServiceProvider.loadRecords.

        Parametros:
            res: JSON da resposta

        Retorno: uma linha por registro; [] se não houver registros ou em caso de erro
    """

    corpo:Json = res.get('responseBody', {})

    try:
        # RETORNO DE CONSULTA PELO DBEXPLORER
        if res.get('serviceName') == 'DbExplorerSP.executeQuery':
            colunas = [coluna['name'].lower() for coluna in corpo['fieldsMetadata']]
            return [dict(zip(colunas, linha)) for linha in corpo['rows']]

        # RETORNO DE CONSULTA DE VIEW
        if res.get('serviceName') == 'CRUDServiceProvider.loadView':
            if not corpo.get('records'):
                return []
            registros = corpo['records']['record']
            if isinstance(registros, dict):
                registros = [registros]
            return [{chave.lower(): valor['$'] for chave, valor in registro.items()} for registro in registros]

        # RETORNO DE CONSULTA DE ENTIDADES (loadRecords)
        entidades:Json = corpo['entities']
        if entidades['total'] == '0':
            return []

        colunas = entidades['metadata']['fields']['field']
        if isinstance(colunas, dict):
            colunas = [colunas]

        # Com 1 registro o Sankhya devolve entity como objeto; com vários, como lista
        linhas = entidades['entity']
        if isinstance(linhas, dict):
            linhas = [linhas]

        return [
            {
                coluna['name'].lower(): (linha.get(f'f{i}') or {}).get('$')
                for i, coluna in enumerate(colunas)
            }
            for linha in linhas
        ]
    except Exception as e:
        logger.error("Erro ao formatar dados da resposta. %s", e)
        return []

def possuiMaisPaginas(res:Json) -> bool:
    """
        Indica se a consulta loadRecords tem mais páginas a buscar.
        O Sankhya devolve hasMoreResult como texto ("true"/"false").

        Parametros:
            res: JSON da resposta

        Retorno: True se houver próxima página
    """

    valor = res.get('responseBody', {}).get('entities', {}).get('hasMoreResult', False)
    return str(valor).lower() == 'true'

def montarPayloadSave(entidade:str, campos:list[str], registros:list[RegistroDataset]) -> Json:
    """
        Monta o payload do DatasetSP.save.

        Parametros:
            entidade: nome da entidade (ex.: AD_REDEPAGAMENTO)
            campos: lista fields; define a posição usada em values
            registros: registros a gravar
    """

    return {
        "serviceName": "DatasetSP.save",
        "requestBody": {
            "entityName": entidade,
            "standAlone": False,
            "fields": campos,
            "records": [registro.paraJson(campos) for registro in registros]
        }
    }
