import os, requests
from functools import wraps
from datetime import datetime, timedelta
from dotenv import load_dotenv
from src.rede.utils.log import set_logger
from src.rede.services.token import TokenService
from src.rede.database.database import get_session
logger = set_logger(__name__)
load_dotenv()

class AutenticacaoService:

    def __init__(self):
        """
            Lê as configurações de autenticação do Sankhya no .env: URL_AUTH_SNK, XTOKEN e APP_ID.

            Gera Exception se nenhuma delas estiver configurada.
        """

        self.sistema = 'sankhya'
        self.url = os.getenv('URL_AUTH_SNK')
        self.x_token = os.getenv('XTOKEN')
        self.app_id = os.getenv('APP_ID')

        if not any([self.url, self.x_token, self.app_id]):
            logger.critical("Variáveis de ambiente não configuradas corretamente para SANKHYA.")
            raise Exception("Variáveis de ambiente não configuradas corretamente para SANKHYA.")

    def salvarToken(self, dadosToken: dict) -> bool:        
        """
            Salva o token do Sankhya no banco, com expiração 60s antes de dhExpiracaoToken.

            Parametros:
                dadosToken: retorno de logar (token, dhExpiracaoToken)

            Retorno: True se salvou
        """

        status:bool = False
        token:str = dadosToken.get('token')
        expire_date:datetime = datetime.strptime(dadosToken.get('dhExpiracaoToken',''), "%Y-%m-%dT%H:%M:%S.%f")
        expire_date_ajustado = expire_date - timedelta(seconds=60)
        
        with get_session() as session:
            token_servicedb = TokenService(db=session)
            try:
                token_servicedb.salvarToken(
                    sistema=self.sistema,
                    accessToken=token,
                    expiresAt=expire_date_ajustado
                )
                status = True
            except Exception as e:
                logger.error(f"Erro ao salvar o token no banco de dados: {e}")
            finally:
                session.close()
        return status

    def carregarToken(self) -> dict:
        """
            Carrega o token do Sankhya salvo no banco.

            Retorno: dados do registro Token ou {} se não existir
        """

        token:dict = {}
        with get_session() as session:
            token_servicedb = TokenService(db=session)
            try:
                token_db = token_servicedb.obterToken(sistema=self.sistema)
                if token_db:
                    token = token_db.__dict__
                else:
                    logger.warning("Token não encontrado no banco de dados.")                    
            except Exception as e:
                logger.error(f"Erro ao buscar o token no banco de dados: {e}")
            finally:
                session.close()
        return token

    def logar(self) -> dict:
        """
            Solicita um novo token na API Sankhya (URL_AUTH_SNK/APP_ID com header xToken).

            Retorno: token, dhExpiracaoToken, ... ou '' em caso de erro
        """

        auth:dict=''

        # Header da requisição
        header:dict = {
            'xToken': self.x_token
        }
        
        url:str = self.url+f"/{self.app_id}"

        try:
            res = requests.post(
                url=url,
                headers=header
            )
            
            if not res.ok:
                raise Exception(f"Erro {res.status_code} ao autenticar: {res.get("mensagem")}")
            
            auth = res.json()
                
        except Exception as e:
            logger.error(str(e))
        finally:
            pass

        return auth

    def validarToken(self) -> bool:
        """
            Carrega o token salvo no banco e verifica se ainda é válido.
            Preenche self.token com o token encontrado.

            Retorno: True se o token existe e não expirou
        """

        status:bool = False
        self.token:str = ''
        agora:datetime = datetime.now().replace(microsecond=0)
        expiracao_token:datetime = None        
        dados_token:dict = self.carregarToken()

        if not dados_token:
            logger.error(f"Dados do token não encontrado")
            return status
        
        expiracao_token = dados_token.get('expires_at').replace(microsecond=0) if dados_token.get('expires_at') else None
        self.token = dados_token.get('access_token')        
        
        if (not self.token) or (not expiracao_token):
            logger.error(f"Token não encontrado")
            return status

        if expiracao_token <= agora:
            return status
        
        status = True
        return status
    
    def atualizarToken(self) -> bool:        
        """
            Gera um novo token na API Sankhya e salva no banco.

            Retorno: True se salvou
        """

        status:bool = False
        dados_token:dict = self.logar()
        if dados_token:
            self.token = dados_token.get('token', '')
            status = self.salvarToken(dados_token)            
        return status

    def autenticar(self) -> str:
        """
            Retorna um token válido: usa o salvo no banco ou gera um novo se expirou.

            Retorno: token
        """

        if not self.validarToken():
            self.atualizarToken()
        return self.token

    def accessToken(func):
        """
        Executa rotina de autenticacao
            :param func: função que recebe o decorador
        """        
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            try:        
                token = AutenticacaoService().autenticar()                
                self.token = token
                if not self.token:
                    raise ValueError("Não foi possível autenticar.")
                return func(self, *args, **kwargs)
            finally:
                self.token = None
        return wrapper  