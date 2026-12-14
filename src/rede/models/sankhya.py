from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from src.rede.models.conversao import Json, paraDataSankhya, paraFloat, paraInt

@dataclass
class TokenSankhya:
    """
        Retorno da autenticação no gateway Sankhya.
    """

    token: str
    dhExpiracaoToken: datetime

    @classmethod
    def deJson(cls, dados:Json) -> "TokenSankhya":
        """
            Monta a partir da resposta da API (dhExpiracaoToken em AAAA-MM-DDTHH:MM:SS.ffffff).
        """

        return cls(
            token=dados['token'],
            dhExpiracaoToken=datetime.strptime(dados['dhExpiracaoToken'], "%Y-%m-%dT%H:%M:%S.%f")
        )

@dataclass
class Criterio:
    """
        Filtro do CRUDServiceProvider.loadRecords: this.<campo> IN (valores).
    """

    campo: str
    valores: list[int]

    def paraJson(self) -> Json:
        """
            Monta o criteria no formato do Sankhya.
        """

        marcadores = ','.join('?' for _ in self.valores)
        return {
            "expression": {
                "$": f"this.{self.campo} IN ({marcadores})"
            },
            "parameter": [ { "$": str(valor), "type": "I" } for valor in self.valores ]
        }

@dataclass
class RegistroDataset:
    """
        Registro gravado via DatasetSP.save.

        chave: chave primária (ex.: {"ID": 10})
        valores: valor por nome de campo (ex.: {"PAYMENTID": "..."}).
                 Em paraJson o nome vira a posição do campo na lista fields.
    """

    chave: dict[str, Any]
    valores: dict[str, Any] = field(default_factory=dict)

    def paraJson(self, campos:list[str]) -> Json:
        """
            Monta o registro no formato do DatasetSP.save.

            Parametros:
                campos: lista fields enviada no mesmo payload

            Gera ValueError se algum campo não estiver em campos.
        """

        return {
            "pk": { nome: str(valor) for nome, valor in self.chave.items() },
            "values": { str(campos.index(nome)): valor for nome, valor in self.valores.items() }
        }

@dataclass
class RegistroPagamento:
    """
        Linha da AD_REDEPAGAMENTO.
    """

    id: int
    salesumnum: int | None = None
    nsu: int | None = None
    expirationdate: date | None = None
    amount: float | None = None
    bandeira: str | None = None
    mdramount: float | None = None
    mdrfee: float | None = None
    netamount: float | None = None
    paymentdate: date | None = None
    paymentid: str | None = None

    @classmethod
    def deLinha(cls, linha:dict[str, Any]) -> "RegistroPagamento":
        """
            Monta a partir de uma linha de formatarRetorno (chaves em minúsculo).
        """

        return cls(
            id=int(linha['id']),
            salesumnum=paraInt(linha.get('salesumnum')),
            nsu=paraInt(linha.get('nsu')),
            expirationdate=paraDataSankhya(linha.get('expirationdate')),
            amount=paraFloat(linha.get('amount')),
            bandeira=linha.get('bandeira'),
            mdramount=paraFloat(linha.get('mdramount')),
            mdrfee=paraFloat(linha.get('mdrfee')),
            netamount=paraFloat(linha.get('netamount')),
            paymentdate=paraDataSankhya(linha.get('paymentdate')),
            paymentid=linha.get('paymentid')
        )

@dataclass
class LinhaParcela:
    """
        Linha da AD_REDEPAGAMENTO ligada a uma parcela pelo desdobramento
        (usada em PagamentoService.formatarPayloadRegistro).
    """

    idPgto: int
    desdobramento: int

@dataclass
class TituloFinanceiro:
    """
        Título da entidade Financeiro (TGFFIN) com os campos AD_REDE_*.
    """

    nufin: int
    salesumnum: int | None = None
    expirationdate: date | None = None
    installmentnum: int | None = None
    amount: float | None = None
    mdramount: float | None = None
    mdrfee: float | None = None
    netamount: float | None = None
    paymentdate: date | None = None
    paymentid: str | None = None
    processado: str | None = None
    tid: str | None = None

    @classmethod
    def deLinha(cls, linha:dict[str, Any]) -> "TituloFinanceiro":
        """
            Monta a partir de uma linha de formatarRetorno (chaves em minúsculo).
        """

        return cls(
            nufin=int(linha['nufin']),
            salesumnum=paraInt(linha.get('ad_rede_salesumnum')),
            expirationdate=paraDataSankhya(linha.get('ad_rede_expirationdate')),
            installmentnum=paraInt(linha.get('ad_rede_installmentnum')),
            amount=paraFloat(linha.get('ad_rede_amount')),
            mdramount=paraFloat(linha.get('ad_rede_mdramount')),
            mdrfee=paraFloat(linha.get('ad_rede_mdrfee')),
            netamount=paraFloat(linha.get('ad_rede_netamount')),
            paymentdate=paraDataSankhya(linha.get('ad_rede_paymentdate')),
            paymentid=linha.get('ad_rede_paymentid'),
            processado=linha.get('ad_rede_processado'),
            tid=linha.get('ad_rede_tid')
        )
