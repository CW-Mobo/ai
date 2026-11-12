import argparse
from datetime import datetime
from pathlib import Path

import requests

parser = argparse.ArgumentParser()
parser.add_argument(
    "--camera",
    required=True,
    help="IP da ESP32-CAM"
)
args = parser.parse_args()

url = f"http://{args.camera}/capture"

print(f"Conectando à câmera: {url}")

try:
    resposta = requests.get(url, timeout=10)
    resposta.raise_for_status()

    imagem = resposta.content

    if not imagem.startswith(b"\xff\xd8"):
        raise ValueError("A resposta não é um JPEG válido")

    pasta = Path("capturas")
    pasta.mkdir(exist_ok=True)

    nome = datetime.now().strftime(
        "lichia_%Y%m%d_%H%M%S.jpg"
    )

    arquivo = pasta / nome
    arquivo.write_bytes(imagem)

    print("Captura realizada com sucesso!")
    print(f"Arquivo: {arquivo.resolve()}")
    print(f"Tamanho: {len(imagem)} bytes")

except requests.RequestException as erro:
    print(f"Erro de comunicação: {erro}")

except ValueError as erro:
    print(f"Erro na imagem: {erro}")
