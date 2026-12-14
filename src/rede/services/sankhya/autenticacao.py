import os, requests
from typing import Callable, TypeVar
from functools import wraps
from datetime import datetime, timedelta
from dotenv import load_dotenv
from src.rede.models import TokenSankhya, TokenSalvo
from src.rede.utils.log import set_logger
from src.rede.services.token import TokenService
from src.rede.database.database import get_session
logger = set_logger(__name__)
load_dotenv()

Retorno = TypeVar('Retorno')

class AutenticacaoService:

    def __init__(self):
        """
            Lê as configurações de autenticação do Sankhya no .env: URL_AUTH_SNK, XTOKEN e APP_ID.

            Gera Exception se nenhuma delas estiver configurada.
        """

        self.sistema:str = 'sankhya'
        self.url:str | None = os.getenv('URL_AUTH_SNK')
        self.x_token:str | None = os.getenv('XTOKEN')
        self.app_id:str | None = os.getenv('APP_ID')
        self.token:str | None = None

        if not any([self.url, self.x_token, self.app_id]):
            logger.critical("Variáveis de ambiente não configuradas corretamente para SANKHYA.")
            raise Exception("Variáveis de ambiente não configuradas corretamente para SANKHYA.")

    def salvarToken(self, dadosToken:TokenSankhya) -> bool:
        """
            Salva o token do Sankhya no banco, com expiração 60s antes de dhExpiracaoToken.

            Parametros:
                dadosToken: retorno de logar

            Retorno: True se salvou
        """

        status:bool = False
        expire_date_ajustado:datetime = dadosToken.dhExpiracaoToken - timedelta(seconds=60)

        with get_session() as session:
            token_servicedb = TokenService(db=session)
            try:
                token_servicedb.salvarToken(
                    sistema=self.sistema,
                    accessToken=dadosToken.token,
                    expiresAt=expire_date_ajustado
                )
                status = True
            except Exception as e:
                logger.error(f"Erro ao salvar o token no banco de dados: {e}")
        return status

    def carregarToken(self) -> TokenSalvo | None:
        """
            Carrega o token do Sankhya salvo no banco.

            Retorno: token salvo ou None se não existir
        """

        with get_session() as session:
            token_servicedb = TokenService(db=session)
            try:
                token_db = token_servicedb.obterToken(sistema=self.sistema)
                if token_db:
                    return TokenSalvo(
                        sistema=token_db.sistema,
                        access_token=token_db.access_token,
                        expires_at=token_db.expires_at
                    )
                logger.warning("Token não encontrado no banco de dados.")
            except Exception as e:
                logger.error(f"Erro ao buscar o token no banco de dados: {e}")
        return None

    def logar(self) -> TokenSankhya | None:
        """
            Solicita um novo token na API Sankhya (URL_AUTH_SNK/APP_ID com header xToken).

            Retorno: token ou None em caso de erro
        """

        header:dict[str, str] = {
            'xToken': self.x_token
        }

        url:str = self.url+f"/{self.app_id}"

        try:
            res = requests.post(
                url=url,
                headers=header
            )

            if not res.ok:
                raise Exception(f"Erro {res.status_code} ao autenticar: {res.text}")

            return TokenSankhya.deJson(res.json())
        except Exception as e:
            logger.error(str(e))
            return None

    def validarToken(self) -> bool:
        """
            Carrega o token salvo no banco e verifica se ainda é válido.
            Preenche self.token com o token encontrado.

            Retorno: True se o token existe e não expirou
        """

        self.token = ''
        agora:datetime = datetime.now().replace(microsecond=0)
        dados_token:TokenSalvo | None = self.carregarToken()

        if not dados_token:
            logger.error("Dados do token não encontrado")
            return False

        self.token = dados_token.access_token

        if (not self.token) or (not dados_token.expires_at):
            logger.error("Token não encontrado")
            return False

        return dados_token.expires_at.replace(microsecond=0) > agora

    def atualizarToken(self) -> bool:
        """
            Gera um novo token na API Sankhya e salva no banco.

            Retorno: True se salvou
        """

        dados_token:TokenSankhya | None = self.logar()
        if not dados_token:
            return False
        self.token = dados_token.token
        return self.salvarToken(dados_token)

    def autenticar(self) -> str | None:
        """
            Retorna um token válido: usa o salvo no banco ou gera um novo se expirou.

            Retorno: token
        """

        if not self.validarToken():
            self.atualizarToken()
        return self.token

    def accessToken(func:Callable[..., Retorno]) -> Callable[..., Retorno]:
        """
        Executa rotina de autenticacao
            :param func: função que recebe o decorador
        """
        @wraps(func)
        def wrapper(self, *args, **kwargs) -> Retorno:
            try:
                token = AutenticacaoService().autenticar()
                self.token = token
                if not self.token:
                    raise ValueError("Não foi possível autenticar.")
                return func(self, *args, **kwargs)
            finally:
                self.token = None
        return wrapper
