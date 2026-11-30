import os, requests
from typing import Literal
from functools import wraps
from dotenv import load_dotenv
from src.rede.services.rede.autenticacao import AutenticacaoService
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class LinkPagamentoService(AutenticacaoService):

    def __init__(self):
        """
            Inicializa o serviço com os padrões de AutenticacaoService (ambiente 'prd').
        """

        super().__init__()
        self.token = None

    def validarAmbienteLink(self,ambiente: Literal['trn', 'prd']=None) -> str:
        """
            Retorna a URL base da API de link de pagamento para o ambiente.

            Parametros:
                ambiente?: 'trn' | 'prd'. Se não informado, usa self.ambiente

            Retorno: URL_PT ou URL_PP do .env
        """

        ambientes_validos = ['trn','prd']
        url:str=''
        if not ambiente:
            ambiente = self.ambiente
            if not ambiente:
                raise ValueError("Ambiente não informado")        

        try:
            assert isinstance(ambiente,str)
            assert ambiente in ambientes_validos
            match ambiente:
                case 'trn':
                    url = os.getenv('URL_PT')
                case 'prd':
                    url = os.getenv('URL_PP')
                case _:
                    url = ''
                    raise ValueError(f"Ambiente inválido:\n>>{ambiente}")
        except Exception as e:
            logger.error(f"Erro ao validar ambiente: {e}")
        finally:
            pass
        return url

    @AutenticacaoService.accessToken
    def consultarDetalhesLink(self,paymentLinkId:str,companyNumber:str,ambiente: Literal['trn', 'prd']=None) -> dict:
        """
            Consulta os detalhes de um link de pagamento na API Rede.

            Request:
                paymentLinkId: str
                companyNumber: str (enviado no header Company-number)
                ambiente?: 'trn' | 'prd'

            Response: JSON da API Rede

            *Não é utilizado*
        """

        data:dict={}
        url:str=''
        header:dict={}
        res:requests.Response=None

        url=self.validarAmbienteLink(ambiente=ambiente)
        url+=f'/details/{paymentLinkId}'

        header={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Company-number": str(companyNumber)
        }

        try:
            res=requests.get(
                url=url,
                headers=header
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta do link de pagamento {paymentLinkId}: {e}")
        finally:
            if res.ok:
                data = res.json()
            else:
                raise ConnectionError(f"Erro {res.status_code} na consulta do link de pagamento {paymentLinkId}: {res.text}")
        
        return data

    @AutenticacaoService.accessToken
    def criarLink(self,companyNumber:str,body:dict,ambiente: Literal['trn', 'prd']=None) -> dict:
        """
            Cria um link de pagamento na API Rede.

            Request:
                companyNumber: str (enviado no header Company-number)
                body: payload do link conforme a documentação da Rede
                ambiente?: 'trn' | 'prd'

            Response: JSON da API Rede

            *Não é utilizado*
        """

        data:dict={}
        url:str=''
        header:dict={}
        res:requests.Response=None

        url = self.validarAmbienteLink(ambiente=ambiente)
        url+='/create'            

        header={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Company-number": str(companyNumber)
        }

        try:
            res = requests.post(
                url=url,
                headers=header,
                json=body
            )
        except Exception as e:
            raise ConnectionError(f"Erro na criação do link de pagamento: {e}")
        finally:
            if res.ok:
                data = res.json()
            else:
                raise ConnectionError(f"Erro {res.status_code} na criação do link de pagamento: {res.text}")
        
        return data