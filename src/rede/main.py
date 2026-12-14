import os, uvicorn
from dotenv import load_dotenv
load_dotenv()

def main() -> None:
    """
        Inicia o servidor uvicorn com a aplicação rede.app:app em HOST/PORT do .env.

        Gera ValueError se HOST/PORT não estiverem configurados ou se PORT não for um número.
    """

    host:str | None = os.getenv('HOST')
    port:str | None = os.getenv('PORT')
    if not any([host,port]):
        raise ValueError("Host/Port config not found")
    
    try:
        porta:int = int(port)
    except (TypeError, ValueError):
        raise ValueError(f"Port type invalid. Expected int. Found {type(port)}")

    uvicorn.run(app="rede.app:app",
                host=host,
                port=porta)
    
if __name__ == "__main__":
    main()