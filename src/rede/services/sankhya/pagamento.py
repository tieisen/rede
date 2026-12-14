import requests
from dotenv import load_dotenv
from src.rede.models import Criterio, LinhaParcela, PagamentoOc, Parcela, RegistroDataset, RegistroPagamento, Json
from src.rede.models.conversao import formatarDataSankhya
from src.rede.services.sankhya.autenticacao import AutenticacaoService
from src.rede.services.sankhya.retorno import URL_GATEWAY, formatarRetorno, possuiMaisPaginas, montarPayloadSave
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class PagamentoService(AutenticacaoService):

    ENTIDADE:str = "AD_REDEPAGAMENTO"

    def __init__(self):
        """
            Serviço da tabela AD_REDEPAGAMENTO.
            self.fields define a ordem dos campos usada nos payloads do DatasetSP.save;
            RegistroDataset converte o nome do campo na posição.
        """

        self.token:str | None = None
        super().__init__()
        self.fields:list[str] = [
                    "AMOUNT",
                    "BANDEIRA",
                    "EXPIRATIONDATE",
                    "MDRAMOUNT",
                    "MDRFEE",
                    "NETAMOUNT",
                    "PAYMENTDATE",
                    "PAYMENTID"
                ]
        self.payload_registro:list[RegistroDataset] = []
        self.payload_pagamento:list[RegistroDataset] = []

    def formatarPayloadRegistro(self,dadosRede:list[Parcela],dadosSankhya:list[LinhaParcela]) -> bool:
        """
            Monta o payload que grava os dados das parcelas da Rede nas linhas da AD_REDEPAGAMENTO.
            Liga a parcela à linha pelo número da parcela (installmentNumber = desdobramento).
            Guarda o resultado em self.payload_registro.

            Parametros:
                dadosRede: parcelas de consultarVendasParceladas
                dadosSankhya: linhas com idPgto e desdobramento

            Retorno: True se montou, False em caso de erro

            *Não é utilizado*
        """

        registros:list[RegistroDataset] = []

        try:
            for linha in dadosSankhya:
                parcela = next((p for p in dadosRede if p.installmentNumber == linha.desdobramento), None)
                if parcela:
                    registros.append(RegistroDataset(
                        chave={ "ID": linha.idPgto },
                        valores={
                            "AMOUNT": parcela.amountInfo.amount,
                            "BANDEIRA": parcela.brand,
                            "EXPIRATIONDATE": formatarDataSankhya(parcela.expirationDate),
                            "MDRAMOUNT": parcela.mdrAmount,
                            "MDRFEE": parcela.mdrFee,
                            "NETAMOUNT": parcela.amountInfo.netAmount
                        }
                    ))
            self.payload_registro = registros
            return True
        except Exception as e:
            logger.error(f"Erro ao formatar payload de registro: {e}")
            return False

    def formatarPayloadPagamento(self,dadosPagamento:list[PagamentoOc],dadosFinanceiro:list[RegistroPagamento]) -> bool:
        """
            Monta o payload que grava PAYMENTDATE e PAYMENTID nas linhas da AD_REDEPAGAMENTO.
            Cruza salesumnum e expirationdate da linha com saleSummaryNumber e paymentDate
            da ordem de crédito. Guarda o resultado em self.payload_pagamento.

            Parametros:
                dadosPagamento: pagamentos por ordem de crédito da Rede
                dadosFinanceiro: linhas da AD_REDEPAGAMENTO

            Retorno: True se montou, False em caso de erro
        """

        registros:list[RegistroDataset] = []

        try:
            for linha in dadosFinanceiro:
                pagamento = next(
                    (p for p in dadosPagamento
                     if p.saleSummaryNumber == linha.salesumnum and p.paymentDate == linha.expirationdate),
                    None
                )
                if pagamento:
                    registros.append(RegistroDataset(
                        chave={ "ID": linha.id },
                        valores={
                            "PAYMENTDATE": formatarDataSankhya(pagamento.paymentDate),
                            "PAYMENTID": pagamento.paymentId
                        }
                    ))
            self.payload_pagamento = registros
            return True
        except Exception as e:
            logger.error(f"Erro ao formatar payload de pagamento: {e}")
            return False

    def montarCriterio(
        self,
        saleSummaryNumber:int | None=None,
        nsu:int | None=None,
        lista_saleSummaryNumber:list[int] | None=None,
        lista_nsu:list[int] | None=None) -> Criterio:
        """
            Monta o filtro do loadRecords pelo primeiro critério informado,
            na ordem: saleSummaryNumber, nsu, lista_saleSummaryNumber, lista_nsu.

            Gera ValueError se nenhum critério for informado ou se algum valor não for inteiro.
        """

        if saleSummaryNumber:
            campo, valores = "SALESUMNUM", [saleSummaryNumber]
        elif nsu:
            campo, valores = "NSU", [nsu]
        elif lista_saleSummaryNumber:
            campo, valores = "SALESUMNUM", lista_saleSummaryNumber
        elif lista_nsu:
            campo, valores = "NSU", lista_nsu
        else:
            raise ValueError("Nenhum critério de busca fornecido.")

        return Criterio(campo=campo, valores=[int(valor) for valor in valores])

    def consultarPagina(self, criterio:Criterio, pagina:int) -> Json:
        """
            Consulta uma página da AD_REDEPAGAMENTO via CRUDServiceProvider.loadRecords.
            Deve ser chamado dentro de um método com @AutenticacaoService.accessToken.

            Parametros:
                criterio: retorno de montarCriterio
                pagina: número da página, a partir de 0

            Retorno: JSON da resposta
            Gera Exception se o Sankhya retornar erro.
        """

        url:str = f'{URL_GATEWAY}?serviceName=CRUDServiceProvider.loadRecords&outputType=json'
        payload:Json = {
            "serviceName": "CRUDServiceProvider.loadRecords",
            "requestBody": {
                "dataSet": {
                    "rootEntity": self.ENTIDADE,
                    "includePresentationFields": "N",
                    "offsetPage": str(pagina),
                    "criteria": criterio.paraJson(),
                    "entity": {
                        "fieldset": {
                            "list": "*"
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

        if not res.ok or res.json().get('status') not in ['0','1']:
            raise Exception(f"{res.status_code} - {res.text}")

        return res.json()

    @AutenticacaoService.accessToken
    def buscar(
        self,
        saleSummaryNumber:int | None=None,
        nsu:int | None=None,
        lista_saleSummaryNumber:list[int] | None=None,
        lista_nsu:list[int] | None=None) -> list[RegistroPagamento]:
        """
            Busca no Sankhya as linhas da AD_REDEPAGAMENTO pelo critério informado,
            percorrendo todas as páginas enquanto o Sankhya indicar hasMoreResult.

            Parametros:
                saleSummaryNumber?: número do resumo de vendas
                nsu?: NSU da venda
                lista_saleSummaryNumber?: lista de números de resumo de vendas
                lista_nsu?: lista de NSUs

            Retorno: registros de todas as páginas; lista vazia em caso de erro
            Gera ValueError se nenhum critério for informado.
        """

        criterio:Criterio = self.montarCriterio(saleSummaryNumber, nsu, lista_saleSummaryNumber, lista_nsu)
        registros:list[RegistroPagamento] = []
        pagina:int = 0

        try:
            while True:
                resposta = self.consultarPagina(criterio, pagina)
                linhasPagina = formatarRetorno(resposta)
                registros.extend(RegistroPagamento.deLinha(linha) for linha in linhasPagina)
                if not linhasPagina or not possuiMaisPaginas(resposta):
                    break
                pagina += 1
        except Exception as e:
            logger.error(f"Erro ao buscar dados do pagamento (página {pagina}): {e}")
            return []

        return registros

    def salvar(self, registros:list[RegistroDataset], acao:str) -> bool:
        """
            Grava registros da AD_REDEPAGAMENTO via DatasetSP.save.
            Deve ser chamado dentro de um método com @AutenticacaoService.accessToken.

            Parametros:
                registros: registros a gravar
                acao: descrição usada nos logs (ex.: 'registro', 'atualização')

            Retorno: True se o Sankhya retornou status '1'
        """

        sucesso:bool = False
        url:str = f'{URL_GATEWAY}?serviceName=DatasetSP.save&outputType=json'
        payload_send:Json = montarPayloadSave(self.ENTIDADE, self.fields, registros)

        logger.info(f"Enviando payload de {acao} para a API Sankhya: {payload_send}")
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
            logger.error(f"Erro ao gravar dados do pagamento ({acao}): {e}")
            logger.info("payload: %s", payload_send)

        return sucesso

    @AutenticacaoService.accessToken
    def enviar(self,payload:list[RegistroDataset] | None=None) -> bool:
        """
            Grava as linhas da AD_REDEPAGAMENTO via DatasetSP.save.

            Parametros:
                payload?: registros. Se não informado, usa self.payload_registro

            Retorno: True se o Sankhya retornou status '1'

            *Não é utilizado*
        """

        registros = payload or self.payload_registro
        if not registros:
            return False
        return self.salvar(registros, acao='registro')

    @AutenticacaoService.accessToken
    def atualizar(self,payload:list[RegistroDataset] | None=None) -> bool:
        """
            Atualiza as linhas da AD_REDEPAGAMENTO via DatasetSP.save.

            Parametros:
                payload?: registros. Se não informado, usa self.payload_pagamento

            Retorno: True se o Sankhya retornou status '1'
        """

        registros = payload or self.payload_pagamento
        if not registros:
            return False
        return self.salvar(registros, acao='atualização')
