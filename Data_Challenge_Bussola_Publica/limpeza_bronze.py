from pathlib import Path

raiz = Path(__file__).resolve().parent
pasta_json = raiz / "json_backups"

for caminho_pasta in pasta_json.iterdir():
    
    if caminho_pasta.name != ".gitkeep":
        
        lista = [arquivo.name for arquivo in caminho_pasta.iterdir()]
        
        if len(lista) == 8:
            lista = lista.sort()
            arquivo_mais_antigo = lista[0]
            arquivo_mais_antigo.remove()
            
        else:
            print(caminho_pasta.name, "ainda não tem 7 dias de dados")