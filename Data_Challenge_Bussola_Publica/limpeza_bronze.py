from pathlib import Path
import os

raiz = Path(__file__).resolve().parent
pasta_json = raiz / "json_backups"

for caminho_pasta in pasta_json.iterdir():
    
    if caminho_pasta.name != ".gitkeep":
        
        lista = [arquivo for arquivo in caminho_pasta.iterdir()]
        
        while len(lista) > 7:
            
            lista.sort()
            arquivo_mais_antigo = lista[0]
            #print(arquivo_mais_antigo)
            
            os.remove(arquivo_mais_antigo)
            lista = lista[1:]
            
            #print(len(lista))