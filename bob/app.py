"""
app.py - Container BOB (destinatario)

Responsabilidades deste servico:
  1. POST /receive -> recebe o que chegou ao final do trajeto Alice -> Eve
                      -> Bob. Em uma rede comprometida (como nesta
                      demonstracao), o que Bob recebe na pratica e o
                      resultado que Eve decidiu encaminhar: se Eve quebrou
                      a cifra, Bob recebe a mensagem ja revelada por ela
                      (prova de que a comunicacao foi violada); se Eve nao
                      quebrou, Bob recebe apenas o texto cifrado.
  2. GET /status  -> expoe os dados da ultima mensagem recebida, para que
                      o frontend (e o professor, via curl direto) possa
                      "exibir os dados recebidos" por Bob.

Este container e deliberadamente simples: seu papel didatico e mostrar
que o destinatario final so enxerga aquilo que sobrou depois de a
mensagem atravessar (ou nao) as maos de um atacante no meio do caminho.
"""

import time

from flask import Flask, jsonify, request

app = Flask(__name__)

last_received = None


@app.route("/health")
def health():
    return jsonify({"service": "bob", "status": "ok"})


@app.route("/receive", methods=["POST"])
def receive():
    global last_received
    data = request.get_json(force=True) or {}

    last_received = {
        "ciphertext": data.get("ciphertext"),
        "recovered_message": data.get("recovered_message"),
        "cracked_key": data.get("cracked_key"),
        "confidence": data.get("confidence"),
        "compromised": bool(data.get("compromised")),
        "received_at": time.time(),
    }

    return jsonify({
        "status": "ok",
        "received_at": last_received["received_at"],
        "message": last_received["recovered_message"],
        "compromised": last_received["compromised"],
    })


@app.route("/status")
def status():
    if last_received is None:
        return jsonify({"status": "empty", "detail": "Nenhuma mensagem recebida ainda."})
    return jsonify({"status": "ok", "data": last_received})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, threaded=True)
