def funcao_conectar_banco():

    from sqlalchemy import create_engine
    from dotenv import load_dotenv
    import os

    # carregando as credenciais
    load_dotenv()

    # buscando as variáveis
    USER = os.getenv("user")
    PASSWORD = os.getenv("password")
    HOST = os.getenv("host")
    PORT = os.getenv("port")
    DBNAME = os.getenv("dbname")

    # montando a conexão
    engine = create_engine(f"postgresql+psycopg2://{USER}:{PASSWORD}@{HOST}:{PORT}/{DBNAME}?sslmode=require",
                            pool_pre_ping=True,
                            pool_recycle=300)

    # testando a conexão
    try:
        with engine.connect():
            return engine
        
    except Exception as e:
        print(f"Failed to connect: {e}")
        raise
    



#teste = funcao_conectar_banco()
#print(teste)