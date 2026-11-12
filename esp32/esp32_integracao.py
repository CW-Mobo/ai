
import io
import os
import time
from datetime import datetime
import requests
from PIL import Image

# CONFIGURACOES
ESP32_IP = os.getenv("ESP32_IP") # ALTERAR CASO O IP MUDE

ESP32_URL = f"http://{ESP32_IP}/capture"

API_URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{API_URL}/health"
PREDICT_URL = f"{API_URL}/predict"

# Tempo minimo entre acionamentos do gatilho
INTERVALO_MINIMO = 2.0

TIMEOUT_CAMERA = 10
TIMEOUT_API = 60

MAX_IMAGEM_BYTES = 5 * 1024 * 1024

session = requests.Session()

# Controle de disparos
ultimo_disparo = 0.0
captura_em_andamento = False


# VERIFICAR API
def verificar_api():

    try:
        resposta = session.get(
            HEALTH_URL,
            timeout=10
        )

        resposta.raise_for_status()

        dados = resposta.json()

        return (
            dados.get("status") == "online"
            and dados.get("modelo") == "carregado"
        )

    except (requests.RequestException, ValueError) as erro:

        print("Falha na verificacao da API:", erro)

        return False


# CAPTURAR IMAGEM DA ESP32-CAM
def capturar_foto():

    resposta = session.get(
        ESP32_URL,
        timeout=TIMEOUT_CAMERA
    )

    resposta.raise_for_status()

    imagem_bytes = resposta.content

    if not imagem_bytes:
        raise ValueError("Imagem vazia")

    if len(imagem_bytes) > MAX_IMAGEM_BYTES:
        raise ValueError("Imagem excede 5 MB")

    with Image.open(io.BytesIO(imagem_bytes)) as imagem:

        if imagem.format != "JPEG":
            raise ValueError("Formato invalido")

        imagem.verify()

    return imagem_bytes

# ENVIAR IMAGEM PARA IA
def classificar_foto(imagem_bytes):

    nome_arquivo = (
        f"mobo_{datetime.now():%Y%m%d_%H%M%S_%f}.jpg"
    )

    resposta = session.post(
        PREDICT_URL,
        files={
            "file": (
                nome_arquivo,
                imagem_bytes,
                "image/jpeg"
            )
        },
        timeout=TIMEOUT_API
    )

    resposta.raise_for_status()

    return resposta.json()


# GATILHO DE CAPTURA
def acionar_gatilho():
    """
    Executa uma unica captura e classificacao.

    ========================================================
    FUTURA INTEGRACAO COM O CONTROLE MOBILE
    ========================================================

    Esta funcao sera chamada quando o operador pressionar
    o botao de fotografia no aplicativo de controle da garra.

    Exemplo de fluxo futuro:

        BOTAO FOTOGRAFAR (APP MOBILE)
                    |
                    v
            Requisicao HTTP
                    |
                    v
             acionar_gatilho()
                    |
                    v
              ESP32-CAM
                    |
                    v
              IA / MODELO
                    |
                    v
             RESULTADO NO APP

    O aplicativo nao precisara executar TensorFlow.
    A IA continuara rodando no servidor Python.

    IMPORTANTE:
    Quando integrarmos o controle mobile, criaremos
    um endpoint FastAPI para acionar esta funcao.

    Nao chamar esta funcao diretamente pelo aplicativo,
    pois o aplicativo nao executara o codigo Python local.
    ========================================================
    """

    global ultimo_disparo
    global captura_em_andamento

    if captura_em_andamento:

        print(
            "Captura ignorada: "
            "processamento em andamento."
        )

        return None

    agora = time.monotonic()

    tempo_restante = (
        INTERVALO_MINIMO
        - (agora - ultimo_disparo)
    )

    if tempo_restante > 0:

        print(
            f"Aguarde {tempo_restante:.1f}s "
            "para fotografar novamente."
        )

        return None

    captura_em_andamento = True
    ultimo_disparo = agora

    inicio = time.perf_counter()

    try:

        print("\nCapturando imagem da ESP32-CAM...")

        imagem = capturar_foto()

        print(
            f"Imagem recebida: "
            f"{len(imagem) / 1024:.1f} KB"
        )

        print("Enviando para IA...")

        resultado = classificar_foto(imagem)

        duracao = time.perf_counter() - inicio

        print("\nRESULTADO DA IA")
        print("-" * 40)

        print(
            "Classe:",
            resultado.get("classe_prevista")
        )

        print(
            "Confianca:",
            resultado.get("confianca")
        )

        print(
            "ID:",
            resultado.get("id")
        )

        print(
            f"Tempo de processamento: {duracao:.2f}s"
        )

        return resultado

    except (
        requests.RequestException,
        ValueError,
        OSError
    ) as erro:

        print(
            "Erro na captura ou classificacao:",
            erro
        )

        return None

    finally:

        captura_em_andamento = False


# CONTROLE PELO TERMINAL
def main():

    print("=" * 55)
    print("MOBO - CONTROLE MANUAL DA CAMERA")
    print("=" * 55)

    if not verificar_api():

        print("API indisponivel.")
        return

    print("API conectada.")
    print("ESP32-CAM:", ESP32_URL)

    print(
        "Intervalo minimo:",
        INTERVALO_MINIMO,
        "segundos"
    )

    print("\nCapturas ilimitadas.")

    print(
        "\n[ENTER] Fotografar | [Q] Encerrar"
    )

    total_disparos = 0
    sucessos = 0
    falhas = 0

    try:

        while True:

            comando = input(
                "\n[ENTER] Fotografar | [Q] Sair: "
            ).strip().lower()

            if comando == "q":

                print("\nEncerrando controle...")
                break

            if comando != "":

                print("Comando desconhecido.")
                continue

            # ================================================
            # GATILHO PROVISORIO: TECLA ENTER
            #
            # FUTURAMENTE:
            # Este acionamento sera substituido pelo botao
            # FOTOGRAFAR do aplicativo mobile.
            #
            # O aplicativo enviara uma requisicao HTTP
            # ao servidor, que acionara a captura.
            # ================================================

            resultado = acionar_gatilho()

            if resultado is None:
                continue

            total_disparos += 1
            sucessos += 1

            print(
                f"\nCapturas realizadas: {total_disparos}"
            )

    except (KeyboardInterrupt, EOFError):

        print("\nControle interrompido.")

    finally:

        session.close()

        print("\n" + "=" * 55)
        print("SESSAO FINALIZADA")
        print(f"Capturas realizadas: {total_disparos}")
        print(f"Sucessos: {sucessos}")
        print("=" * 55)


if __name__ == "__main__":
    main()
