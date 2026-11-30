import os, requests
from typing import Literal
from datetime import date, datetime
from dotenv import load_dotenv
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
        self.token = None        

    def validarAmbienteVendas(self,ambiente: Literal['trn', 'prd']=None) -> str:
        """
            Retorna a URL base da API de extrato (merchant-statement) para o ambiente.

            Parametros:
                ambiente?: 'trn' | 'prd'. Se não informado, usa self.ambiente

            Retorno: URL_ST ou URL_SP do .env

            Gera ValueError se o ambiente não for informado ou for inválido.
        """

        ambientes_validos = ['trn','prd']
        url:str=''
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
                url = ''
                raise ValueError(f"Ambiente inválido:\n>>{ambiente}")           
        return url

    @AutenticacaoService.accessToken
    def consultarVendasParceladas(self,companyNumber:int,startDate:date,endDate:date,nsu:int=None,ambiente:Literal['trn', 'prd']=None) -> dict:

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
        """

        data:dict={}
        url:str=''
        header:dict={}
        res:requests.Response=None

        url=self.validarAmbienteVendas(ambiente=ambiente)
        if nsu:
            url+=f"/v2/payments/installments/{companyNumber}?saleDate={startDate.strftime('%Y-%m-%d')}&nsu={nsu}"
        else:
            url+=f"/v1/sales/installments?parentCompanyNumber={companyNumber}&subsidiaries={companyNumber}&startDate={startDate.strftime('%Y-%m-%d')}&endDate={endDate.strftime('%Y-%m-%d')}"

        header={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

        try:
            res = requests.get(
                url=url,
                headers=header
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de vendas parceladas: {e}")
        finally:
            match res.status_code:
                case 200:
                    data = res.json()
                    self.dados_vendas_parceladas = data.get("content",{}).get("installments",[])
                case 204:
                    data = {
                        "message": f"A consulta não retornou dados. NSU: {nsu}. Data: {startDate.strftime('%d/%m/%Y')}"
                        }
                case _:
                    raise ConnectionError(f"Erro {res.status_code} na consulta de vendas parceladas: {res.text}")
        return data
    
    @AutenticacaoService.accessToken
    def consultarPagamentosOc(self,companyNumber:int,startDate:date,endDate:date,ambiente:Literal['trn', 'prd']=None) -> dict:
        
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
        """
        
        data:dict={}
        url:str=''
        header:dict={}
        res:requests.Response=None    

        url=self.validarAmbienteVendas(ambiente=ambiente)
        url+=f'/v1/payments/credit-orders?parentCompanyNumber={companyNumber}&subsidiaries={companyNumber}&startDate={startDate.strftime('%Y-%m-%d')}&endDate={endDate.strftime('%Y-%m-%d')}'

        header={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

        try:
            res = requests.get(
                url=url,
                headers=header
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de pagamentos: {e}")
        finally:
            if res.ok and res.text:
                data = res.json()
            elif res.ok and not res.text:
                data = {
                    "message": f"A consulta não retornou dados. Período: {startDate.strftime('%d/%m/%Y')} - {endDate.strftime('%d/%m/%Y')}"
                }
            else:
                raise ConnectionError(f"Erro {res.status_code} na consulta de pagamentos: {res.text}")
        
        return data

    @AutenticacaoService.accessToken
    def consultarPagamentosId(self,companyNumber:int,paymentId:str,ambiente:Literal['trn', 'prd']=None) -> dict:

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
        """

        data:dict={}
        url:str=''
        header:dict={}
        res:requests.Response=None

        url=self.validarAmbienteVendas(ambiente=ambiente)
        url+=f'/v1/payments/{companyNumber}/{paymentId}'

        header={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

        try:
            res = requests.get(
                url=url,
                headers=header
            )
        except Exception as e:
            raise ConnectionError(f"Erro na consulta de pagamentos por ID: {e}")
        finally:
            if res.ok and res.text:
                data = res.json()
            elif res.ok and not res.text:
                data = {
                    "message": f"A consulta não retornou dados. ID Pagamento: {paymentId}"
                }
            else:
                raise ConnectionError(f"Erro {res.status_code} na consulta de pagamentos por ID: {res.text}")
        
        return data
    
    def formatarPayloadConsultaVendasParceladas(self,dadosVendas:dict=None) -> list[dict]:
        """
            Simplifica as parcelas retornadas por consultarVendasParceladas.

            Parametros:
                dadosVendas?: retorno da API. Se não informado, usa as parcelas da
                              última consulta (self.dados_vendas_parceladas)

            Retorno:
                list[dict] com amount, brand, expirationDate (DD/MM/AAAA),
                installmentNumber, mdrAmount, mdrFee, netAmount
                [] em caso de erro
        """
        
        vendas:list[dict] = dadosVendas.get("content",{}).get("installments",[]) if dadosVendas else self.dados_vendas_parceladas
        try:            
            return [
                {
                    "amount": item['amountInfo'].get("amount"),
                    "brand": item.get("brand"),
                    "expirationDate": datetime.strptime(item.get("expirationDate"), '%Y-%m-%d').strftime('%d/%m/%Y'),
                    "installmentNumber": item.get("installmentNumber"),
                    "mdrAmount": item.get("mdrAmount"),
                    "mdrFee": item.get("mdrFee"),
                    "netAmount": item['amountInfo'].get("netAmount")
                }
                for i, item in enumerate(vendas)
            ]
        except Exception as e:
            logger.error(f"Erro ao formatar payload de vendas parceladas: {e}")
            return []