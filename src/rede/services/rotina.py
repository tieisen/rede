from datetime import date
from src.rede.services.rede import VendasService
from src.rede.services.sankhya import PagamentoService
from src.rede.models import PagamentoOc, Parcela, ParcelaResumo, RegistroPagamento, RetornoRegistro, RetornoRotina
from dotenv import load_dotenv
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class RotinaService():

    def __init__(self):
        """
            Instancia os serviços de pagamento do Sankhya e de vendas da Rede.
        """

        self.snk_pgto:PagamentoService = PagamentoService()
        self.rede_venda:VendasService = VendasService()

    def registrarDadosPagamento(self,companyNumber:int,dataVendas:date,nsu:int) -> RetornoRegistro:
        """
            Consulta na API Rede as parcelas de uma venda e devolve os dados formatados.

            Não grava no Sankhya: as parcelas são devolvidas em 'dados' para quem chamou.

            Parametros:
                companyNumber: PV da empresa
                dataVendas: data da venda
                nsu: NSU da venda

            Retorno:
                RetornoRegistro (sucesso, mensagem, dados)
                dados: amount, brand, expirationDate, installmentNumber, mdrAmount, mdrFee, netAmount
        """

        parcelas:list[Parcela] = []
        payload_pgto:list[ParcelaResumo] = []
        retorno:RetornoRegistro = RetornoRegistro()

        logger.info(f"Registrando dados de pagamento para companyNumber={companyNumber}, dataVendas={dataVendas}, nsu={nsu}")
        try:
            logger.info("- Consultando dados de pagamento na API Rede...")
            parcelas = self.rede_venda.consultarVendasParceladas(companyNumber=companyNumber,startDate=dataVendas,endDate=dataVendas,nsu=nsu)
            if not parcelas:
                raise Exception(f"A consulta não retornou dados. NSU: {nsu}. Data: {dataVendas.strftime('%d/%m/%Y')}")

            logger.info("- Formatando payload de retorno...")
            payload_pgto = self.rede_venda.formatarPayloadConsultaVendasParceladas(parcelas)
            if not payload_pgto:
                raise Exception("Falha ao formatar payload de registro.")
            retorno.dados = payload_pgto
            retorno.sucesso = True

        except Exception as e:
            msg = f"Erro ao registrar dados de pagamento: {str(e)}"
            retorno.mensagem = msg
            logger.error(msg)
            logger.info("parcelas: %s", parcelas)
            logger.info("payload_pgto: %s", payload_pgto)

        return retorno

    def atualizarDadosPagamento(self,companyNumber:int,startDate:date,endDate:date) -> RetornoRotina:
        """
            Busca pagamentos na conta da empresa (companyNumber) no período (startDate, endDate)
            e grava data e ID do pagamento nas linhas correspondentes da AD_REDEPAGAMENTO.

            Executada pelo scheduler diariamente.

            Retorno: RetornoRotina. Com sucesso e mensagem preenchida, não havia pagamentos no período.
        """

        dados_pagamento:list[PagamentoOc] = []
        lista_salesumnum:list[int] = []
        dados_financeiro:list[RegistroPagamento] = []
        retorno:RetornoRotina = RetornoRotina()

        try:
            logger.info("- Buscando dados de pagamento na API Rede...")
            dados_pagamento = self.rede_venda.consultarPagamentosOc(companyNumber=companyNumber,
                                                                    startDate=startDate,
                                                                    endDate=endDate)
            if not dados_pagamento:
                return RetornoRotina(sucesso=True, mensagem=f"Nenhum pagamento encontrado para o período especificado ({startDate.strftime('%d/%m/%Y')}-{endDate.strftime('%d/%m/%Y')}).")

            # Busca dados financeiros na API Sankhya com base nos saleSummaryNumber dos pagamentos encontrados
            lista_salesumnum = [pagamento.saleSummaryNumber for pagamento in dados_pagamento]

            logger.info(f"Buscando dados financeiros para os seguintes saleSummaryNumber: {', '.join(map(str, lista_salesumnum))}")

            dados_financeiro = self.snk_pgto.buscar(lista_saleSummaryNumber=lista_salesumnum)
            if not dados_financeiro:
                raise Exception("Algumas transações financeiras não foram encontradas no Sankhya. SalesSummaryNumber(s): "+', '.join(map(str, lista_salesumnum)))

            # Formata payload de atualização para a API Sankhya com base nos dados de pagamento e financeiro encontrados
            if not self.snk_pgto.formatarPayloadPagamento(dadosPagamento=dados_pagamento, dadosFinanceiro=dados_financeiro):
                raise Exception("Falha ao formatar payload financeiro.")

            retorno.sucesso = self.snk_pgto.atualizar()
            if not retorno.sucesso:
                raise Exception("Falha ao atualizar dados financeiro.")
        except Exception as e:
            msg = f"Erro ao atualizar dados financeiro: {str(e)}"
            retorno.mensagem = msg
            logger.error(msg)
            logger.info("dados_pagamento: %s", dados_pagamento)
            logger.info("dados_financeiro: %s", dados_financeiro)
            logger.info("payload: %s", self.snk_pgto.payload_pagamento)

        return retorno
