"""
app.py - Container ALICE (remetente)

Responsabilidades deste servico:
  1. Servir o frontend (SPA) que roda no navegador do usuario.
  2. POST /api/cipher    -> roda a cifra Playfair completa localmente
                            (matriz, digrafos, criptografia passo a passo)
                            e devolve o trace didatico inteiro.
  3. POST /api/transmit  -> envia de fato o texto cifrado pela rede Docker
                            para o container EVE (http://eve:5001/intercept),
                            que por sua vez ataca a cifra e encaminha o
                            resultado para o container BOB. A resposta de
                            Eve (que inclui a confirmacao de Bob) e
                            devolvida ao frontend.

Alice nunca conversa diretamente com Bob: a mensagem cifrada trafega
Alice -> Eve -> Bob, exatamente como pedido no enunciado (Eve fica no
meio do caminho como atacante intermediario / man-in-the-middle).
"""

import os
import time

from flask import Flask, jsonify, request, send_from_directory
import requests

from playfair import encrypt_message

EVE_URL = os.environ.get("EVE_URL", "http://eve:5001")

app = Flask(__name__, static_folder="static", static_url_path="")


def serialize_matrix_info(matrix_info):
    """Converte tuplas (linha, coluna) em listas para serializar em JSON."""
    return {
        "original_key": matrix_info["original_key"],
        "clean_key": matrix_info["clean_key"],
        "key_no_repeats": matrix_info["key_no_repeats"],
        "remaining_letters": matrix_info["remaining_letters"],
        "matrix": matrix_info["matrix"],
        "position_of": {
            letter: list(pos) for letter, pos in matrix_info["position_of"].items()
        },
    }


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/wordlist-hint")
def wordlist_hint():
    """
    Proxy simples para o dicionario de chaves usado por Eve, exibido como
    dica na Tela 1. O navegador so fala com Alice (mesma origem); e Alice
    quem busca essa informacao de Eve pela rede Docker interna.
    """
    try:
        response = requests.get(f"{EVE_URL}/wordlist", timeout=5)
        response.raise_for_status()
        return jsonify(response.json())
    except requests.exceptions.RequestException:
        return jsonify({"wordlist": []})


@app.route("/api/health")
def health():
    return jsonify({"service": "alice", "status": "ok"})


@app.route("/api/cipher", methods=["POST"])
def cipher():
    """Executa a cifragem Playfair completa e retorna todo o trace
    (matriz, digrafos, passo a passo de criptografia, resultado final)."""
    data = request.get_json(force=True) or {}
    message = (data.get("message") or "").strip()
    key = (data.get("key") or "").strip()

    if not message or not key:
        return jsonify({"error": "Informe 'message' e 'key'."}), 400

    result = encrypt_message(message, key)
    result["matrix_info"] = serialize_matrix_info(result["matrix_info"])

    return jsonify(result)


@app.route("/api/attack-statistical", methods=["POST"])
def attack_statistical_proxy():
    """
    Proxy para o segundo modo de ataque de Eve (busca estatistica, sem
    dicionario). Timeout maior que o normal porque essa busca roda por
    alguns segundos de proposito (ver eve/statistical_attack.py).
    """
    data = request.get_json(force=True) or {}
    ciphertext = (data.get("ciphertext") or "").strip()

    if not ciphertext:
        return jsonify({"error": "Informe 'ciphertext'."}), 400

    try:
        response = requests.post(
            f"{EVE_URL}/attack-statistical",
            json={"ciphertext": ciphertext},
            timeout=20,
        )
        response.raise_for_status()
        return jsonify(response.json())
    except requests.exceptions.RequestException as exc:
        return jsonify({
            "error": "Falha ao executar a busca estatistica no container Eve.",
            "detail": str(exc),
        }), 502


@app.route("/api/transmit", methods=["POST"])
def transmit():
    """
    Envia o texto cifrado de verdade, via HTTP, do container Alice para o
    container Eve (rede Docker interna). Eve intercepta, ataca a cifra e
    encaminha para Bob; tudo isso acontece em containers distintos.
    """
    data = request.get_json(force=True) or {}
    ciphertext = (data.get("ciphertext") or "").strip()

    if not ciphertext:
        return jsonify({"error": "Informe 'ciphertext'."}), 400

    sent_at = time.time()
    try:
        response = requests.post(
            f"{EVE_URL}/intercept",
            json={"ciphertext": ciphertext},
            timeout=15,
        )
        response.raise_for_status()
        eve_payload = response.json()
    except requests.exceptions.RequestException as exc:
        return jsonify({
            "error": "Falha ao transmitir a mensagem para o container Eve.",
            "detail": str(exc),
        }), 502

    eve_payload["transmission_latency_ms"] = round((time.time() - sent_at) * 1000, 1)
    return jsonify(eve_payload)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)
