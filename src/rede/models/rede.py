from dataclasses import dataclass
from datetime import date, datetime, timedelta
from src.rede.models.conversao import Json, paraDataRede, paraFloat, paraInt, formatarDataSankhya

@dataclass
class AmbienteAuth:
    """
        Header Authorization (Basic) e URL de autenticação de um pacote/ambiente da Rede.
    """

    authorization: str
    url: str

@dataclass
class TokenRede:
    """
        Retorno da autenticação OAuth2 (client_credentials) da Rede.
        request_time e expire_time são calculados a partir de expires_in.
    """

    access_token: str
    expires_in: int
    token_type: str | None = None
    scope: str | None = None
    request_time: datetime | None = None
    expire_time: datetime | None = None

    @classmethod
    def deJson(cls, dados:Json) -> "TokenRede":
        """
            Monta o token a partir da resposta da API e calcula a expiração.
        """

        request_time = datetime.now().replace(microsecond=0)
        expires_in = int(dados['expires_in'])
        return cls(
            access_token=dados['access_token'],
            expires_in=expires_in,
            token_type=dados.get('token_type'),
            scope=dados.get('scope'),
            request_time=request_time,
            expire_time=request_time + timedelta(seconds=expires_in)
        )

@dataclass
class InfoValor:
    """
        amountInfo de uma parcela.
    """

    amount: float | None = None
    netAmount: float | None = None
    discountAmount: float | None = None
    originalAmount: float | None = None
    originalNetAmount: float | None = None
    originalDiscountAmount: float | None = None
    valueChange: bool | None = None

    @classmethod
    def deJson(cls, dados:Json | None) -> "InfoValor":
        """
            Monta a partir do amountInfo da API.
        """

        dados = dados or {}
        return cls(
            amount=paraFloat(dados.get('amount')),
            netAmount=paraFloat(dados.get('netAmount')),
            discountAmount=paraFloat(dados.get('discountAmount')),
            originalAmount=paraFloat(dados.get('originalAmount')),
            originalNetAmount=paraFloat(dados.get('originalNetAmount')),
            originalDiscountAmount=paraFloat(dados.get('originalDiscountAmount')),
            valueChange=dados.get('valueChange')
        )

@dataclass
class Parcela:
    """
        Parcela de venda (content.installments[] de consultarVendasParceladas).
    """

    installmentNumber: int
    expirationDate: date
    amountInfo: InfoValor
    merchantId: str | None = None
    centralMerchantId: str | None = None
    cardNumber: str | None = None
    authorizationCode: str | None = None
    brand: str | None = None
    brandCode: int | None = None
    saleAmount: float | None = None
    installmentQuantity: int | None = None
    status: str | None = None
    mdrFee: float | None = None
    mdrAmount: float | None = None
    feeTotal: float | None = None
    flex: bool | None = None
    flexFee: float | None = None
    flexAmount: float | None = None

    @classmethod
    def deJson(cls, dados:Json) -> "Parcela":
        """
            Monta a partir de um item de content.installments.
        """

        return cls(
            installmentNumber=int(dados['installmentNumber']),
            expirationDate=paraDataRede(dados['expirationDate']),
            amountInfo=InfoValor.deJson(dados.get('amountInfo')),
            merchantId=dados.get('merchantId'),
            centralMerchantId=dados.get('centralMerchantId'),
            cardNumber=dados.get('cardNumber'),
            authorizationCode=dados.get('authorizationCode'),
            brand=dados.get('brand'),
            brandCode=paraInt(dados.get('brandCode')),
            saleAmount=paraFloat(dados.get('saleAmount')),
            installmentQuantity=paraInt(dados.get('installmentQuantity')),
            status=dados.get('status'),
            mdrFee=paraFloat(dados.get('mdrFee')),
            mdrAmount=paraFloat(dados.get('mdrAmount')),
            feeTotal=paraFloat(dados.get('feeTotal')),
            flex=dados.get('flex'),
            flexFee=paraFloat(dados.get('flexFee')),
            flexAmount=paraFloat(dados.get('flexAmount'))
        )

@dataclass
class ParcelaResumo:
    """
        Parcela simplificada devolvida pela rotina de registro à tela Pagamentos REDE.
        expirationDate fica em texto DD/MM/AAAA, formato esperado pelo Sankhya.
    """

    amount: float | None
    brand: str | None
    expirationDate: str | None
    installmentNumber: int
    mdrAmount: float | None
    mdrFee: float | None
    netAmount: float | None

    @classmethod
    def deParcela(cls, parcela:Parcela) -> "ParcelaResumo":
        """
            Simplifica uma Parcela.
        """

        return cls(
            amount=parcela.amountInfo.amount,
            brand=parcela.brand,
            expirationDate=formatarDataSankhya(parcela.expirationDate),
            installmentNumber=parcela.installmentNumber,
            mdrAmount=parcela.mdrAmount,
            mdrFee=parcela.mdrFee,
            netAmount=parcela.amountInfo.netAmount
        )

@dataclass
class PagamentoOc:
    """
        Pagamento por ordem de crédito (content.paymentsCreditOrders[] de consultarPagamentosOc).
        saleSummaryNumber + paymentDate são a chave do cruzamento com o Sankhya.
    """

    saleSummaryNumber: int
    paymentDate: date
    paymentId: str
    companyNumber: str | None = None
    creditOrderNumber: int | None = None
    type: str | None = None
    typeCode: str | None = None
    brandCode: int | None = None
    amount: float | None = None
    discountAmount: float | None = None
    netAmount: float | None = None

    @classmethod
    def deJson(cls, dados:Json) -> "PagamentoOc":
        """
            Monta a partir de um item de content.paymentsCreditOrders.
        """

        return cls(
            saleSummaryNumber=int(dados['saleSummaryNumber']),
            paymentDate=paraDataRede(dados['paymentDate']),
            paymentId=str(dados['paymentId']),
            companyNumber=dados.get('companyNumber'),
            creditOrderNumber=paraInt(dados.get('creditOrderNumber')),
            type=dados.get('type'),
            typeCode=dados.get('typeCode'),
            brandCode=paraInt(dados.get('brandCode')),
            amount=paraFloat(dados.get('amount')),
            discountAmount=paraFloat(dados.get('discountAmount')),
            netAmount=paraFloat(dados.get('netAmount'))
        )
