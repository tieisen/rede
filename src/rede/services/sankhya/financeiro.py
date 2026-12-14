import requests
from dotenv import load_dotenv
from src.rede.models import Criterio, PagamentoOc, Parcela, RegistroDataset, TituloFinanceiro, Json
from src.rede.models.conversao import formatarDataSankhya
from src.rede.services.sankhya.autenticacao import AutenticacaoService
from src.rede.services.sankhya.retorno import URL_GATEWAY, formatarRetorno, montarPayloadSave
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class FinanceiroService(AutenticacaoService):

    ENTIDADE:str = "Financeiro"

    def __init__(self):
        """
            Serviço da entidade Financeiro (TGFFIN).
            self.fields define a ordem dos campos AD_REDE_* usada nos payloads do DatasetSP.save.

            *Não é utilizado*
        """

        super().__init__()
        self.token:str | None = None
        self.fields:list[str] = [
                    "AD_REDE_AMOUNT",
                    "AD_REDE_EXPIRATIONDATE",
                    "AD_REDE_INSTALLMENTNUM",
                    "AD_REDE_MDRAMOUNT",
                    "AD_REDE_MDRFEE",
                    "AD_REDE_NETAMOUNT",
                    "AD_REDE_PAYMENTDATE",
                    "AD_REDE_PAYMENTID",
                    "AD_REDE_PROCESSADO",
                    "AD_REDE_TID",
                    "AD_COMPANYNUMBER"
                ]

    @AutenticacaoService.accessToken
    def buscar(self,saleSummaryNumber:int | None=None,lista:list[int] | None=None) -> list[TituloFinanceiro]:
        """
            Busca títulos na entidade Financeiro (TGFFIN) pelo AD_REDE_SALESUMNUM.

            Parametros:
                saleSummaryNumber?: um RV
                lista?: lista de RVs

            Retorno: títulos encontrados; lista vazia em caso de erro

            *Não é utilizado*
        """

        titulos:list[TituloFinanceiro] = []
        url:str = f'{URL_GATEWAY}?serviceName=CRUDServiceProvider.loadRecords&outputType=json'
        fieldset_list:str = 'AD_REDE_AMOUNT,AD_REDE_EXPIRATIONDATE,AD_REDE_INSTALLMENTNUM,AD_REDE_MDRAMOUNT,AD_REDE_MDRFEE,AD_REDE_NETAMOUNT,AD_REDE_PAYMENTDATE,AD_REDE_PAYMENTID,AD_REDE_PROCESSADO,AD_REDE_TID,AD_REDE_SALESUMNUM,NUFIN'

        try:
            valores = [saleSummaryNumber] if saleSummaryNumber else (lista or [])
            if not valores:
                raise ValueError("Nenhum critério de busca fornecido.")
            criterio = Criterio(campo="AD_REDE_SALESUMNUM", valores=[int(valor) for valor in valores])

            payload:Json = {
                    "serviceName": "CRUDServiceProvider.loadRecords",
                    "requestBody": {
                        "dataSet": {
                            "rootEntity": self.ENTIDADE,
                            "includePresentationFields": "N",
                            "offsetPage": "0",
                            "criteria": criterio.paraJson(),
                            "entity": {
                                "fieldset": {
                                    "list": fieldset_list
                                }
                            }
                        }
                    }
                }

            res = requests.get(
                url=url,
                headers={ "Authorization":f"Bearer {self.token}" },
                json=payload
            )

            if res.ok and res.json().get('status') in ['0','1']:
                titulos = [TituloFinanceiro.deLinha(linha) for linha in formatarRetorno(res.json())]
            else:
                raise Exception(f"{res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Erro ao buscar dados financeiro: {e}")

        return titulos

    @AutenticacaoService.accessToken
    def atualizar(self,payload:list[RegistroDataset]) -> bool:
        """
            Atualiza os campos AD_REDE_* dos títulos na entidade Financeiro via DatasetSP.save.

            Parametros:
                payload: registros com chave NUFIN

            Retorno: True se o Sankhya retornou status '1'

            *Não é utilizado*
        """

        sucesso:bool = False
        url:str = f'{URL_GATEWAY}?serviceName=DatasetSP.save&outputType=json'
        payload_send:Json = montarPayloadSave(self.ENTIDADE, self.fields, payload)

        logger.info(f"Enviando payload de atualização para a API Sankhya: {payload_send}")

        try:
            res = requests.post(
                url=url,
                headers={ "Authorization":f"Bearer {self.token}" },
                json=payload_send
            )
            if res.ok and res.json().get('status') in ['0','1']:
                sucesso = res.json().get('status') == '1'
            else:
                raise Exception(f"{res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Erro ao atualizar dados financeiro: {e}")
            logger.info("payload: %s", payload_send)

        return sucesso

    def formatarPayloadVenda(self,companyNumber:int,dadosRede:list[Parcela],dadosFinanceiro:list[TituloFinanceiro]) -> list[RegistroDataset]:
        """
            Monta o payload de atualização dos títulos com os dados das parcelas da Rede.
            Liga a parcela ao título pela posição nas listas.

            Parametros:
                companyNumber: PV
                dadosRede: parcelas de consultarVendasParceladas
                dadosFinanceiro: títulos do Sankhya

            Retorno: registros para atualizar ou [] em caso de erro

            *Não é utilizado*
        """

        try:
            return [
                RegistroDataset(
                    chave={ "NUFIN": titulo.nufin },
                    valores={
                        "AD_REDE_AMOUNT": parcela.amountInfo.amount,
                        "AD_REDE_EXPIRATIONDATE": formatarDataSankhya(parcela.expirationDate),
                        "AD_REDE_INSTALLMENTNUM": parcela.installmentNumber,
                        "AD_REDE_MDRAMOUNT": parcela.mdrAmount,
                        "AD_REDE_MDRFEE": parcela.mdrFee,
                        "AD_REDE_NETAMOUNT": parcela.amountInfo.netAmount,
                        "AD_COMPANYNUMBER": companyNumber
                    }
                )
                for parcela, titulo in zip(dadosRede, dadosFinanceiro)
            ]
        except Exception as e:
            logger.error(f"Erro ao formatar payload: {e}")
            return []

    def formatarPayloadPagamento(self,dadosPagamento:list[PagamentoOc],dadosFinanceiro:list[TituloFinanceiro]) -> list[RegistroDataset]:
        """
            Monta o payload que grava data e ID do pagamento nos títulos.
            Cruza salesumnum e expirationdate do título com
            saleSummaryNumber e paymentDate da ordem de crédito.

            Parametros:
                dadosPagamento: pagamentos por ordem de crédito da Rede
                dadosFinanceiro: títulos do Sankhya

            Retorno: registros para atualizar ou [] em caso de erro

            *Não é utilizado*
        """

        registros:list[RegistroDataset] = []

        try:
            for pagamento in dadosPagamento:
                titulo = next(
                    (t for t in dadosFinanceiro
                     if t.salesumnum == pagamento.saleSummaryNumber and t.expirationdate == pagamento.paymentDate),
                    None
                )
                if titulo:
                    registros.append(RegistroDataset(
                        chave={ "NUFIN": titulo.nufin },
                        valores={
                            "AD_REDE_PAYMENTDATE": formatarDataSankhya(pagamento.paymentDate),
                            "AD_REDE_PAYMENTID": pagamento.paymentId
                        }
                    ))
            return registros
        except Exception as e:
            logger.error(f"Erro ao formatar payload: {e}")
            return []
