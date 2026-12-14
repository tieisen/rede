import os, requests
from typing import Literal
from datetime import date
from dotenv import load_dotenv
from src.rede.models import Json, Parcela, ParcelaResumo, PagamentoOc
from src.rede.services.rede.autenticacao import AutenticacaoService
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class VendasService(AutenticacaoService):

    def __init__(self):
        """
            Inicializa o serviço com os padrões de AutenticacaoService (ambiente 'prd', pacote 'vendas').
        """

        super().__init__()
        self.token:str | None = None
        self.dados_vendas_parceladas:list[Parcela] = []

    def validarAmbienteVendas(self,ambiente: Literal['trn', 'prd']=None) -> str:
        """
            Retorna a URL base da API de extrato (merchant-statement) para o ambiente.

            Parametros:
                ambiente?: 'trn' | 'prd'. Se não informado, usa self.ambiente

            Retorno: URL_ST ou URL_SP do .env

            Gera ValueError se o ambiente não for informado ou for inválido.
        """

        ambientes_validos:list[str] = ['trn','prd']
        url:str | None = None
        if not ambiente:
            ambiente = self.ambiente
            if not ambiente:
                raise ValueError("Ambiente não informado")
            
        if ambiente not in ambientes_validos:
            raise ValueError(f"Ambiente inválido. Escolha entre {ambientes_validos}")
        match ambiente:
            case 'trn':
                url = os.getenv('URL_ST')
            case 'prd':
                url = os.getenv('URL_SP')
            case _:
                raise ValueError(f"Ambiente inválido:\n>>{ambiente}")
        if not url:
            raise ValueError(f"URL da API de vendas não configurada para o ambiente {ambiente}")
        return url

    def montarHeader(self) -> dict[str, str]:
        """
            Header das consultas à API de vendas, com o token atual.
        """

        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

    @AutenticacaoService.accessToken
    def consultarVendasParceladas(self,companyNumber:int,startDate:date,endDate:date,nsu:int | None=None,ambiente:Literal['trn', 'prd'] | None=None) -> list[Parcela]:

        """
            Consulta a API do Itaú para buscar vendas parceladas
            
            Parametros:
                companyNumber: int
                startDate: date que vira string
                endDate: date que vira string
                nsu?: int
            
            Response: 
                content.installments[]:
                    merchantId, centralMerchantId   str     PV do estabelecimento / central
                    cardNumber                      str     mascarado: 999999******9999
                    authorizationCode               str     código de autorização
                    brand / brandCode               str/int VISA, MASTERCARD / 1, 2...
                    saleAmount                      float   valor total da venda
                    installmentNumber               int     nº desta parcela
                    installmentQuantity             int     total de parcelas
                    expirationDate                  str     AAAA-MM-DD (vencimento da parcela)
                    status                          str     visto: "SCHEDULLED" (agendada)
                    mdrFee / mdrAmount              float   taxa MDR (%) / valor da taxa
                    feeTotal                        float   total de taxas
                    flex / flexFee / flexAmount     bool/float  antecipação (Flex)
                    amountInfo:
                        amount, netAmount                       bruto / líquido da parcela
                        discountAmount                          desconto (taxa)
                        originalAmount, originalNetAmount,
                        originalDiscountAmount, valueChange     valores originais e se houve ajuste

            Retorno: parcelas encontradas (também guardadas em self.dados_vendas_parceladas);
                     [] se a consulta não retornar dados (HTTP 204)
        """

        url:str = self.validarAmbienteVendas(ambiente=ambiente)
        if nsu:
            url+=f"/v2/payments/installments/{companyNumber}?saleDate={startDate.strftime('%Y-%m-%d')}&nsu={nsu}"
        else:
            url+=f"/v1/sales/installments?parentCompanyNumber={companyNumber}&subsidiaries={companyNumber}&startDate={startDate.strftime('%Y-%m-%d')}&endDate={endDate.strftime('%Y-%m-%d')}"

        try:
            res = requests.get(
                url=url,
                headers=self.montarHeader()
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de vendas parceladas: {e}")

        match res.status_code:
            case 200:
                parcelas = res.json().get("content",{}).get("installments",[])
                self.dados_vendas_parceladas = [Parcela.deJson(parcela) for parcela in parcelas]
            case 204:
                self.dados_vendas_parceladas = []
            case _:
                raise ConnectionError(f"Erro {res.status_code} na consulta de vendas parceladas: {res.text}")
        return self.dados_vendas_parceladas
    
    @AutenticacaoService.accessToken
    def consultarPagamentosOc(self,companyNumber:int,startDate:date,endDate:date,ambiente:Literal['trn', 'prd'] | None=None) -> list[PagamentoOc]:
        
        """
            Consulta pagamentos na API do Itaú por ordem de crédito
            
            Request:
                companyNumber: int
                startDate: date que vira string
                endDate: date que vira string
                nsu?: int
            
            Response: 
                content.paymentsCreditOrders[]:
                    companyNumber        str     PV
                    saleSummaryNumber    int     RV  ← chave do cruzamento com o Sankhya
                    paymentId            str     20 dígitos numéricos
                    creditOrderNumber    int     nº da ordem de crédito (≠ paymentId)
                    paymentDate          str     AAAA-MM-DD
                    type / typeCode      str     visto: "CREDIT" / "CRE"
                    brandCode            int
                    amount               float   bruto
                    discountAmount       float   descontos/taxas
                    netAmount            float   líquido creditado
                cursor.hasNextKey      bool    paginação

            Retorno: pagamentos encontrados; [] se a consulta não retornar dados
        """

        url:str = self.validarAmbienteVendas(ambiente=ambiente)
        url+=f'/v1/payments/credit-orders?parentCompanyNumber={companyNumber}&subsidiaries={companyNumber}&startDate={startDate.strftime('%Y-%m-%d')}&endDate={endDate.strftime('%Y-%m-%d')}'

        try:
            res = requests.get(
                url=url,
                headers=self.montarHeader()
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de pagamentos: {e}")

        if not res.ok:
            raise ConnectionError(f"Erro {res.status_code} na consulta de pagamentos: {res.text}")
        if not res.text:
            return []

        pagamentos = res.json().get("content",{}).get("paymentsCreditOrders") or []
        return [PagamentoOc.deJson(pagamento) for pagamento in pagamentos]

    @AutenticacaoService.accessToken
    def consultarPagamentosId(self,companyNumber:int,paymentId:str,ambiente:Literal['trn', 'prd'] | None=None) -> Json:

        """
            Consulta pagamentos por ID na API Rede
            
            Request:
                companyNumber: int
                paymentId: int
                        
            Response: 
                merchantId, centralMerchantId   str     PV do estabelecimento / central
                cardNumber                      str     mascarado: 999999******9999
                authorizationCode               str     código de autorização
                brand / brandCode               str/int VISA, MASTERCARD / 1, 2...
                saleAmount                      float   valor total da venda
                installmentNumber               int     nº desta parcela
                installmentQuantity             int     total de parcelas
                expirationDate                  str     AAAA-MM-DD (vencimento da parcela)
                status                          str     visto: "SCHEDULLED" (agendada)
                mdrFee / mdrAmount              float   taxa MDR (%) / valor da taxa
                feeTotal                        float   total de taxas
                flex / flexFee / flexAmount     bool/float  antecipação (Flex)
                amountInfo:
                    amount, netAmount                       bruto / líquido da parcela
                    discountAmount                          desconto (taxa)
                    originalAmount, originalNetAmount,
                    originalDiscountAmount, valueChange     valores originais e se houve ajuste

            Retorno: JSON da API Rede, sem conversão (o formato da resposta não foi confirmado);
                     {"message": ...} se a consulta não retornar dados
        """

        url:str = self.validarAmbienteVendas(ambiente=ambiente)
        url+=f'/v1/payments/{companyNumber}/{paymentId}'

        try:
            res = requests.get(
                url=url,
                headers=self.montarHeader()
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de pagamentos por ID: {e}")

        if not res.ok:
            raise ConnectionError(f"Erro {res.status_code} na consulta de pagamentos por ID: {res.text}")
        if not res.text:
            return { "message": f"A consulta não retornou dados. ID Pagamento: {paymentId}" }
        return res.json()
    
    def formatarPayloadConsultaVendasParceladas(self,parcelas:list[Parcela] | None=None) -> list[ParcelaResumo]:
        """
            Simplifica as parcelas retornadas por consultarVendasParceladas.

            Parametros:
                parcelas?: parcelas a simplificar. Se não informado, usa as parcelas da
                           última consulta (self.dados_vendas_parceladas)

            Retorno:
                amount, brand, expirationDate (DD/MM/AAAA), installmentNumber,
                mdrAmount, mdrFee, netAmount de cada parcela
        """

        if parcelas is None:
            parcelas = self.dados_vendas_parceladas
        return [ParcelaResumo.deParcela(parcela) for parcela in parcelas]
