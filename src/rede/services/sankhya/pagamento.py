import requests
from datetime import datetime
from dotenv import load_dotenv
from src.rede.services.sankhya.autenticacao import AutenticacaoService
from src.rede.utils.log import set_logger
logger = set_logger(__name__)
load_dotenv()

class PagamentoService(AutenticacaoService):

    def __init__(self):
        """
            Serviço da tabela AD_REDEPAGAMENTO.
            self.fields define a ordem dos campos usada nos payloads do DatasetSP.save
            (ex.: "6" = PAYMENTDATE, "7" = PAYMENTID).
        """

        self.token = None        
        super().__init__()
        self.fields:list = [
                    "AMOUNT",
                    "BANDEIRA",
                    "EXPIRATIONDATE",
                    "MDRAMOUNT",
                    "MDRFEE",
                    "NETAMOUNT",
                    "PAYMENTDATE",
                    "PAYMENTID"
                ]
        self.payload_registro:list[dict] = []
        self.payload_pagamento:list[dict] = []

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

    def formatarPayloadRegistro(self,dadosRede:dict,dadosSankhya:dict) -> bool:
        """
            Monta o payload que grava os dados das parcelas da Rede nas linhas da AD_REDEPAGAMENTO.
            Liga a parcela à linha pelo número da parcela (installmentNumber = desdobramento).
            Guarda o resultado em self.payload_registro.

            Parametros:
                dadosRede: retorno de consultarVendasParceladas
                dadosSankhya: linhas com idPgto e desdobramento

            Retorno: True se montou, False em caso de erro

            *Não é utilizado*
        """

        matching:dict = {}
        payload_upd_snk:list[dict] = []
        update:dict = {}       

        try:
            # Formata payload de atualização para a API Sankhya
            for i, item in enumerate(dadosSankhya):
                matching = next((f for f in dadosRede.get("content",{}).get("installments",[]) if int(f.get("installmentNumber")) == int(item.get("desdobramento"))), None)
                if matching:
                    update = {
                        "pk":{
                                "ID": str(item.get('idPgto'))
                            },
                        "values": {
                            "0": matching['amountInfo'].get("amount"),
                            "1": matching.get("brand"),
                            "2": datetime.strptime(matching.get("expirationDate"), '%Y-%m-%d').strftime('%d/%m/%Y'),
                            "3": matching.get("mdrAmount"),
                            "4": matching.get("mdrFee"),
                            "5": matching['amountInfo'].get("netAmount")
                        }
                    }
                    payload_upd_snk.append(update)
            self.payload_registro = payload_upd_snk
            return True
        except Exception as e:
            logger.error(f"Erro ao formatar payload de registro: {e}")
            return False

    def formatarPayloadPagamento(self,dadosPagamento:dict,dadosFinanceiro:dict) -> bool:
        """
            Monta o payload que grava PAYMENTDATE e PAYMENTID nas linhas da AD_REDEPAGAMENTO.
            Cruza salesumnum e expirationdate da linha com saleSummaryNumber e paymentDate
            da ordem de crédito. Guarda o resultado em self.payload_pagamento.

            Parametros:
                dadosPagamento: paymentsCreditOrders da Rede
                dadosFinanceiro: linhas da AD_REDEPAGAMENTO

            Retorno: True se montou, False em caso de erro
        """

        financeiro:dict = {}
        matching_pagamento:dict = {}
        payload_upd_snk:list[dict] = []
        update:dict = {}       

        try:
            # Formata payload de atualização para a API Sankhya
            for i, financeiro in enumerate(dadosFinanceiro):
                matching_pagamento = next((p for p in dadosPagamento if int(financeiro.get("salesumnum")) == p.get("saleSummaryNumber") and datetime.strptime(financeiro.get('expirationdate'),'%d/%m/%Y').strftime('%Y-%m-%d') == p.get("paymentDate")), None)
                if matching_pagamento:
                    update = {
                        "pk": {
                            "ID": financeiro.get("id")
                        },
                        "values": {
                            "6": datetime.strptime(matching_pagamento.get("paymentDate"), '%Y-%m-%d').strftime('%d/%m/%Y'),
                            "7": matching_pagamento.get("paymentId")
                        }
                    }
                    payload_upd_snk.append(update)
            self.payload_pagamento = payload_upd_snk
            return True
        except Exception as e:
            logger.error(f"Erro ao formatar payload de pagamento: {e}")
            return False

    @AutenticacaoService.accessToken
    def buscar(self,saleSummaryNumber:int=None,nsu:int=None,lista_saleSummaryNumber:list=None,lista_nsu:list=None) -> dict:
        
        """
            Busca no Sankhya na tabela AD_REDEPAGAMENTO de acordo com o
            parâmetro passado
            
        """
        
        def validaParametros(saleSummaryNumber,nsu,lista_saleSummaryNumber,lista_nsu):
            """
                Valida se pelo menos um critério de busca foi informado.
                Gera ValueError se nenhum for.
            """

            saleSummaryNumber = int(saleSummaryNumber) if saleSummaryNumber else None
            nsu = int(nsu) if nsu else None
            lista_saleSummaryNumber = [int(i) for i in lista_saleSummaryNumber] if lista_saleSummaryNumber else None
            lista_nsu = [int(i) for i in lista_nsu] if lista_nsu else None
            
            if not any([saleSummaryNumber,nsu,lista_saleSummaryNumber,lista_nsu]):
                raise ValueError("Nenhum critério de busca fornecido.")                

        def montaExpressao(saleSummaryNumber,nsu,lista_saleSummaryNumber,lista_nsu):
            
            """
                Monta a expressão para buscar no sankhya de acordo com o 
                parâmetro passado
            """
            
            nonlocal criteria
            
            try:
                if saleSummaryNumber:
                    criteria = {
                        "expression": {
                            "$": "this.SALESUMNUM = ?"
                        },
                        "parameter": [
                            {
                                "$": f"{saleSummaryNumber}",
                                "type": "I"
                            }
                        ]
                    }
                elif nsu:
                    criteria = {
                        "expression": {
                            "$": "this.NSU = ?"
                        },
                        "parameter": [
                            {
                                "$": f"{nsu}",
                                "type": "I"
                            }
                        ]
                    }
                elif lista_saleSummaryNumber:
                    criteria = {
                        "expression": {
                            "$": "this.SALESUMNUM IN ("+','.join('?' for _ in lista_saleSummaryNumber)+")"
                        },
                        "parameter": [ { "$": str(i), "type": "I" } for i in lista_saleSummaryNumber ]
                    }
                elif lista_nsu:
                    criteria = {
                        "expression": {
                            "$": "this.NSU IN ("+','.join('?' for _ in lista_nsu)+")"
                        },
                        "parameter": [ { "$": str(i), "type": "I" } for i in lista_nsu ]
                    }
                else:
                    pass
                return True
            except Exception as e:
                logger.error(f"Erro ao montar expressão: {e}")
                return False

        dados_pagamento:dict = {}
        url:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr?serviceName=CRUDServiceProvider.loadRecords&outputType=json'
        fieldset_list:str = '*'
        criteria:dict={}
        payload:dict={}

        validaParametros(saleSummaryNumber,nsu,lista_saleSummaryNumber,lista_nsu)
        montaExpressao(saleSummaryNumber,nsu,lista_saleSummaryNumber,lista_nsu)

        try:
            payload = {
                    "serviceName": "CRUDServiceProvider.loadRecords",
                    "requestBody": {
                        "dataSet": {
                            "rootEntity": "AD_REDEPAGAMENTO",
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
                dados_pagamento = self.formatarRetorno(res.json())
            else:
                raise Exception(f"{res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Erro ao buscar dados do pagamento: {e}")
        finally:
            pass

        return dados_pagamento

    @AutenticacaoService.accessToken
    def enviar(self,payload:list[dict]=None) -> bool:
        """
            Grava as linhas da AD_REDEPAGAMENTO via DatasetSP.save.

            Parametros:
                payload?: registros. Se não informado, usa self.payload_registro

            Retorno: True se o Sankhya retornou status '1'

            *Não é utilizado*
        """
        
        sucesso:bool = False
        url:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr?serviceName=DatasetSP.save&outputType=json'       
        if not payload:
            payload = self.payload_registro
            if not payload:
                return False

        payload_send = {
            "serviceName":"DatasetSP.save",
            "requestBody":{
                "entityName":"AD_REDEPAGAMENTO",
                "standAlone":False,
                "fields":self.fields,
                "records": payload
            }
        }
        headers = { "Authorization":f"Bearer {self.token}" }

        logger.info(f"Enviando headers de registro para a API Sankhya: {headers}")
        logger.info(f"Enviando payload de registro para a API Sankhya: {payload_send}")        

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
            logger.error(f"Erro ao enviar dados pagamento: {e}")
            logger.info("headers: %s", { "Authorization":f"Bearer {self.token}" })
            logger.info("payload: %s", payload_send)
        finally:
            pass

        return sucesso
    
    @AutenticacaoService.accessToken
    def atualizar(self,payload:list[dict]=None) -> bool:
        """
            Atualiza as linhas da AD_REDEPAGAMENTO via DatasetSP.save.

            Parametros:
                payload?: registros. Se não informado, usa self.payload_pagamento

            Retorno: True se o Sankhya retornou status '1'
        """
        
        sucesso:bool = False
        url:str = 'https://api.sankhya.com.br/gateway/v1/mge/service.sbr?serviceName=DatasetSP.save&outputType=json'        
        if not payload:
            payload = self.payload_pagamento
            if not payload:
                return False
                    
        payload_send = {
            "serviceName":"DatasetSP.save",
            "requestBody":{
                "entityName":"AD_REDEPAGAMENTO",
                "standAlone":False,
                "fields":self.fields,
                "records": payload
            }
        }
        headers = { "Authorization":f"Bearer {self.token}" }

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
            logger.error(f"Erro ao atualizar dados do pagamento: {e}")
            logger.info("headers: %s", { "Authorization":f"Bearer {self.token}" })
            logger.info("payload: %s", payload_send)
        finally:
            pass

        return sucesso    