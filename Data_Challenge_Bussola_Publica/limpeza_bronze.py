from pathlib import Path
import os

raiz = Path(__file__).resolve().parent
pasta_json = raiz / "json_backups"

for caminho_pasta in pasta_json.iterdir():
    
    if caminho_pasta.name != ".gitkeep":
        
        lista = [arquivo for arquivo in caminho_pasta.iterdir()]
        lista.sort()
        
        while len(lista) > 7:
            arquivo_mais_antigo = lista[0]            
            os.remove(arquivo_mais_antigo)
            lista = lista[1:]