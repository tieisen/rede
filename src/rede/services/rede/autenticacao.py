import os, base64, requests
from typing import Callable, Literal, TypeVar
from functools import wraps
from datetime import datetime, timedelta
from dotenv import load_dotenv
from src.rede.models import AmbienteAuth, TokenRede, TokenSalvo
from src.rede.utils.log import set_logger
from src.rede.services.token import TokenService
from src.rede.database.database import get_session
logger = set_logger(__name__)
load_dotenv()

Retorno = TypeVar('Retorno')

class AutenticacaoService:

    def __init__(self,ambiente: Literal['trn', 'prd']='prd',pacote: Literal['pgto', 'vendas']='vendas',auth:str=''):
        """
            Parametros:
                ambiente: 'trn' (sandbox) | 'prd'
                pacote: 'pgto' (link de pagamento) | 'vendas' (extrato)
                auth: client_id:client_secret. BASIC_CLIENT_SP do .env tem prioridade

            Gera Exception se PATH_TOKEN_REDE ou a credencial não estiverem configurados.
        """

        self.sistema:str = 'rede'
        self.ambiente:Literal['trn', 'prd'] = ambiente
        self.pacote:Literal['pgto', 'vendas'] = pacote
        self.auth:str = os.getenv('BASIC_CLIENT_SP',auth)
        self.caminho_arquivo_token:str = os.getenv("PATH_TOKEN_REDE", "")
        self.token:str | None = None

        if not all([self.caminho_arquivo_token, self.auth]):
            logger.critical("Variáveis de ambiente não configuradas corretamente para REDE.")
            raise Exception("Variáveis de ambiente não configuradas corretamente para REDE.")

    def converterBase64(self,texto:str) -> str:
        """
            Converte um texto para base64 (usado no header Basic da autenticação).

            Parametros:
                texto: str

            Retorno: texto em base64 ou '' em caso de erro
        """

        try:
            return base64.b64encode(texto.encode("utf-8")).decode("utf-8")
        except Exception as e:
            logger.error(f"Erro ao converter para base64: {e}")
            return ""

    def validarAmbienteAuth(self) -> AmbienteAuth | None:
        """
            Monta o header Authorization e a URL de autenticação conforme pacote e ambiente.

            Retorno: AmbienteAuth ou None em caso de erro
        """

        urls:dict[tuple[str, str], str] = {
            ('pgto', 'trn'): 'URL_AUTH_PT',
            ('pgto', 'prd'): 'URL_AUTH_PP',
            ('vendas', 'trn'): 'URL_AUTH_ST',
            ('vendas', 'prd'): 'URL_AUTH_SP'
        }

        try:
            if self.ambiente not in ['trn','prd']:
                raise ValueError("Ambiente inválido. Escolha entre ['trn', 'prd']")
            if self.pacote not in ['pgto','vendas']:
                raise ValueError("Pacote inválido. Escolha entre ['pgto', 'vendas']")
            if not self.auth:
                raise ValueError("Parâmetro auth não informado")

            return AmbienteAuth(
                authorization=f"Basic {self.converterBase64(self.auth)}",
                url=os.getenv(urls[(self.pacote, self.ambiente)], '')
            )
        except Exception as e:
            logger.error(f"Erro ao validar ambiente: {e}")
            return None

    def logar(self) -> TokenRede:
        """
            Solicita um novo token na API Rede (OAuth2 client_credentials).

            Retorno: TokenRede, com request_time e expire_time calculados

            Gera ConnectionError se a API retornar erro.
        """

        ambiente:AmbienteAuth | None = self.validarAmbienteAuth()
        if not ambiente:
            raise ValueError("Não foi possível validar o ambiente")

        try:
            res = requests.post(
                url=ambiente.url,
                headers={
                    "Authorization": ambiente.authorization,
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                data={
                    "grant_type":"client_credentials"
                }
            )
        except Exception as e:
            logger.error(f"Erro na requisição do token: {e}")
            raise ConnectionError(f"Erro na requisição do token: {e}")

        if not res.ok:
            raise ConnectionError(f"Erro {res.status_code}: {res.text}")

        return TokenRede.deJson(res.json())

    def salvarToken(self, dadosToken:TokenRede) -> bool:
        """
            Salva o token no banco, com expiração 60s antes de expire_time.

            Parametros:
                dadosToken: retorno de logar

            Retorno: True se salvou
        """

        status:bool = False
        expire_date_ajustado:datetime = dadosToken.expire_time - timedelta(seconds=60)

        with get_session() as session:
            token_servicedb = TokenService(db=session)
            try:
                token_servicedb.salvarToken(
                    sistema=self.sistema,
                    accessToken=dadosToken.access_token,
                    expiresAt=expire_date_ajustado
                )
                status = True
            except Exception as e:
                logger.error(f"Erro ao salvar o token no banco de dados: {e}")
        return status

    def carregarToken(self) -> TokenSalvo | None:
        """
            Carrega o token da Rede salvo no banco.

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
            Gera um novo token na API Rede e salva no banco.

            Retorno: True se salvou
        """

        dados_token:TokenRede = self.logar()
        self.token = dados_token.access_token
        return self.salvarToken(dados_token)

    def autenticar(self) -> str | None:
        """
            Retorna um token válido: usa o salvo no banco ou gera um novo se expirou.

            Retorno: access_token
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
