import requests
from datetime import datetime
from dotenv import load_dotenv
from src.rede.services.sankhya.autenticacao import AutenticacaoService
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class FinanceiroService(AutenticacaoService):

    def __init__(self):
        """
            Serviço da entidade Financeiro (TGFFIN).
            self.fields define a ordem dos campos AD_REDE_* usada nos payloads do DatasetSP.save.

            *Não é utilizado*
        """

        super().__init__()
        self.token = None
        self.fields:list = [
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

    def formatarRetorno(self, res:dict) -> list:
        """
            Converte a resposta da API Sankhya em lista de dicionários com as chaves em minúsculo.

            Aceita retornos de DbExplorerSP.executeQuery, CRUDServiceProvider.loadView
            e CRUDServiceProvider.loadRecords.

            Parametros:
                res: JSON da resposta

            Retorno: list[dict]
        """

        # RETORNO DE CONSULTA PELO DBEXPLORER
        if res.get('serviceName') == 'DbExplorerSP.executeQuery':
            field_names = [field['name'].lower() for field in res['responseBody']['fieldsMetadata']]
            result = [dict(zip(field_names, row)) for row in res['responseBody']['rows']]
            return result
        
        # RETORNO DE CONSULTA DE VIEW
        if res.get('serviceName') == 'CRUDServiceProvider.loadView':
            result = []
            if not res['responseBody']['records']:
                return result            
            aux = res['responseBody']['records']['record']
            if isinstance(aux, list):
                for item in res['responseBody']['records']['record']:
                    novo_dict = {str.lower(chave): valor['$'] for chave, valor in item.items()}
                    result.append(novo_dict)
            if isinstance(aux, dict):
                result.append({str.lower(chave): valor['$'] for chave, valor in aux.items()})
            return result

        # RETORNO VAZIO DE CONSULTA DE ENTIDADES
        if res['responseBody']['entities']['total'] == '0':
            return []

        # RETORNO DE CONSULTA DE ENTIDADES
        res_formatted = {}

        # Extrai as colunas
        columns = res['responseBody']['entities']['metadata']['fields']['field']
        if isinstance(columns, dict):
            columns = [columns]

        # Extrai retorno de 1 linha (dicionario)
        if res['responseBody']['entities']['total'] == '1':
            rows = [res['responseBody']['entities']['entity']]
            try:            
                for row in rows:
                    for i, column in enumerate(columns):                        
                        res_formatted[str.lower(column['name'])] = row.get(f'f{i}').get('$',None)
            except Exception as e:
                logger.error("Erro ao formatar dados da resposta. %s",e)
            finally:
                pass
            return [res_formatted]
        else:
        # Extrai retorno de várias linhas (lista de dicionarios)
            new_res = []
            rows = res['responseBody']['entities']['entity']

            # Se columns for uma lista, extrai no formato chave:valor
            if isinstance(columns, list):
                try:
                    for row in rows:
                        for i, column in enumerate(columns):
                            res_formatted[str.lower(column['name'])] = row.get(f'f{i}').get('$',None)  
                        new_res.append(res_formatted)
                        res_formatted = {}                        
                except Exception as e:
                    logger.error("Erro ao formatar dados da resposta. %s",e)
                finally:
                    pass
                return new_res

            # Se columns for um dicionario, extrai no formato chave:[valores]
            if isinstance(columns, dict):
                values = []
                try:            
                    for row in rows:
                        values.append(row.get('f0').get('$',None)) 
                    new_res = [{str.lower(columns['name']) : values}]
                except Exception as e:
                    logger.error("Erro ao formatar dados da resposta. %s",e)
                finally:
                    pass
                return new_res

    @AutenticacaoService.accessToken
    def buscar(self,saleSummaryNumber:int=None,lista:list=None) -> dict:
        """
            Busca títulos na entidade Financeiro (TGFFIN) pelo AD_REDE_SALESUMNUM.

            Parametros:
                saleSummaryNumber?: um RV
                lista?: lista de RVs

            Retorno: list[dict] com os títulos encontrados

            *Não é utilizado*
        """

        def montaExpressao(saleSummaryNumber:int=None,lista:list=None):
            """
                Monta o critério de busca por AD_REDE_SALESUMNUM (um RV ou uma lista).
                Retorna False se nenhum parâmetro for informado.
            """

            nonlocal criteria

            if not any([saleSummaryNumber,lista]):
                return False
            
            try:
                if saleSummaryNumber:
                    criteria = {
                        "expression": {
                            "$": "this.AD_REDE_SALESUMNUM = ?"
                        },
                        "parameter": [
                            {
                                "$": f"{saleSummaryNumber}",
                                "type": "I"
                            }
                        ]
                    }
                elif lista:
                    criteria = {
                        "expression": {
                            "$": "this.AD_REDE_SALESUMNUM IN ("+','.join('?' for _ in lista)+")"
                        },
                        "parameter": [ { "$": str(i), "type": "I" } for i in lista ]
                    }
                else:
                    pass
                return True
            except Exception as e:
                logger.error(f"Erro ao montar expressão: {e}")
                return False

        dados_financeiro:dict = {}
        url:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr?serviceName=CRUDServiceProvider.loadRecords&outputType=json'
        fieldset_list:str = 'AD_REDE_AMOUNT,AD_REDE_EXPIRATIONDATE,AD_REDE_INSTALLMENTNUM,AD_REDE_MDRAMOUNT,AD_REDE_MDRFEE,AD_REDE_NETAMOUNT,AD_REDE_PAYMENTDATE,AD_REDE_PAYMENTID,AD_REDE_PROCESSADO,AD_REDE_TID,AD_REDE_SALESUMNUM,NUFIN'
        criteria:dict={}
        payload:dict={}

        try:
            saleSummaryNumber = int(saleSummaryNumber) if saleSummaryNumber else None
            lista = [int(i) for i in lista] if lista else None
            
            if not montaExpressao(saleSummaryNumber=saleSummaryNumber,lista=lista):
                raise ValueError("Nenhum critério de busca fornecido.")

            payload = {
                    "serviceName": "CRUDServiceProvider.loadRecords",
                    "requestBody": {
                        "dataSet": {
                            "rootEntity": "Financeiro",
                            "includePresentationFields": "N",
                            "offsetPage": "0",
                            "criteria": criteria,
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
                dados_financeiro = self.formatar_retorno(res.json())
            else:
                raise Exception(f"{res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Erro ao buscar dados financeiro: {e}")
        finally:
            pass

        return dados_financeiro

    @AutenticacaoService.accessToken
    def atualizar(self,payload:list[dict]) -> bool:
        """
            Atualiza os campos AD_REDE_* dos títulos na entidade Financeiro via DatasetSP.save.

            Parametros:
                payload: registros {"pk": {"NUFIN": ...}, "values": {...}}

            Retorno: True se o Sankhya retornou status '1'

            *Não é utilizado*
        """
        
        sucesso:bool = False
        url:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr?serviceName=DatasetSP.save&outputType=json'        
        payload_send = {
            "serviceName":"DatasetSP.save",
            "requestBody":{
                "entityName":"Financeiro",
                "standAlone":False,
                "fields":self.fields,
                "records": payload
            }
        }
        headers = { "Authorization":f"Bearer {self.token}" }

        logger.info(f"Enviando headers de atualização para a API Sankhya: {headers}")
        logger.info(f"Enviando payload de atualização para a API Sankhya: {payload_send}")        

        try:
            res = requests.post(
                url=url,
                headers=headers,
                json=payload_send
            )
            if res.ok and res.json().get('status') in ['0','1']:
                sucesso = True if res.json().get('status') == '1' else False
            else:
                raise Exception(f"{res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Erro ao atualizar dados financeiro: {e}")
            logger.info("headers: %s", { "Authorization":f"Bearer {self.token}" })
            logger.info("payload: %s", payload_send)
        finally:
            pass

        return sucesso

    def formatarPayloadVenda(self,companyNumber:int,dadosRede:dict,dadosFinanceiro:dict) -> list[dict]:
        """
            Monta o payload de atualização dos títulos com os dados das parcelas da Rede.
            Liga a parcela ao título pela posição nas listas.

            Parametros:
                companyNumber: PV
                dadosRede: retorno de consultarVendasParceladas
                dadosFinanceiro: títulos do Sankhya (nufin)

            Retorno: list[dict] para atualizar ou [] em caso de erro

            *Não é utilizado*
        """

        try:
            return [
                {
                    "pk":{
                            "NUFIN": dadosFinanceiro[i].get("nufin")
                        },
                    "values": {
                        "0": item['amountInfo'].get("amount"),
                        "1": datetime.strptime(item.get("expirationDate"), '%Y-%m-%d').strftime('%d/%m/%Y'),
                        "2": item.get("installmentNumber"),
                        "3": item.get("mdrAmount"),
                        "4": item.get("mdrFee"),
                        "5": item['amountInfo'].get("netAmount"),
                        "10": companyNumber
                    }
                }
                for i, item in enumerate(dadosRede.get("content",{}).get("installments",[]))
            ]
        except Exception as e:
            logger.error(f"Erro ao formatar payload: {e}")
            return []

    def formatarPayloadPagamento(self,dadosPagamento:dict,dadosFinanceiro:dict) -> list[dict]:
        """
            Monta o payload que grava data e ID do pagamento nos títulos.
            Cruza ad_rede_salesumnum e ad_rede_expirationdate do título com
            saleSummaryNumber e paymentDate da ordem de crédito.

            Parametros:
                dadosPagamento: paymentsCreditOrders da Rede
                dadosFinanceiro: títulos do Sankhya

            Retorno: list[dict] para atualizar ou [] em caso de erro

            *Não é utilizado*
        """

        pagamento:dict = {}
        matching_financeiro:dict = {}
        payload_upd_snk:list[dict] = []
        update:dict = {}       

        try:
            # Formata payload de atualização para a API Sankhya
            for i, pagamento in enumerate(dadosPagamento):
                matching_financeiro = next((f for f in dadosFinanceiro if int(f.get("ad_rede_salesumnum")) == pagamento.get("saleSummaryNumber") and datetime.strptime(f.get('ad_rede_expirationdate'),'%d/%m/%Y').strftime('%Y-%m-%d') == pagamento.get("paymentDate")), None)
                if matching_financeiro:
                    update = {
                        "pk": {
                            "NUFIN": matching_financeiro.get("nufin")
                        },
                        "values": {
                            "6": datetime.strptime(pagamento.get("paymentDate"), '%Y-%m-%d').strftime('%d/%m/%Y'),
                            "7": pagamento.get("paymentId")
                        }
                    }
                    payload_upd_snk.append(update)
            return payload_upd_snk
        except Exception as e:
            logger.error(f"Erro ao formatar payload: {e}")
            return []