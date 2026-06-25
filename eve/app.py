"""
app.py - Container EVE (atacante)

Responsabilidades deste servico:
  1. POST /intercept -> recebe (intercepta) o texto cifrado que Alice
                        enviou. Executa um ataque de dicionario real
                        contra ele (tentando cada chave do arquivo
                        wordlist.txt) e calcula uma pontuacao de
                        plausibilidade linguistica para cada tentativa.
  2. Se a cifra for quebrada, Eve encaminha o resultado (mensagem
     recuperada + chave quebrada) para o container BOB via rede Docker
     (http://bob:5002/receive), simulando o atacante "deixando a
     mensagem seguir seu curso" depois de espiona-la.
  3. GET /wordlist -> expoe o dicionario de chaves usado no ataque,
     para fins de transparencia didatica na interface.

Eve NUNCA recebe a mensagem original em texto puro: ela so ve o texto
cifrado interceptado, exatamente como um atacante real em uma rede.
"""

import os
import time
from pathlib import Path

from flask import Flask, jsonify, request
import requests

from playfair import dictionary_attack
from statistical_attack import statistical_attack

BOB_URL = os.environ.get("BOB_URL", "http://bob:5002")
WORDLIST_PATH = Path(__file__).parent / "wordlist.txt"

app = Flask(__name__)

# Historico simples (em memoria) das interceptacoes, util para debug/aula.
intercepted_log = []


def load_wordlist():
    if WORDLIST_PATH.exists():
        words = [
            line.strip().upper()
            for line in WORDLIST_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if words:
            return words
    # Lista padrao de fallback (igual ao enunciado), caso o arquivo nao exista.
    return ["SEGURANCA", "IFPI", "COMPUTACAO", "ADS", "PIAUI",
            "SISTEMA", "SERVIDOR", "REDE"]


WORDLIST = load_wordlist()


@app.route("/health")
def health():
    return jsonify({"service": "eve", "status": "ok"})


@app.route("/wordlist")
def wordlist():
    return jsonify({"wordlist": WORDLIST})


@app.route("/attack-statistical", methods=["POST"])
def attack_statistical():
    """
    Segundo modo de ataque: busca estatistica (hill-climbing / simulated
    annealing) que NAO depende de nenhuma lista de chaves. Mais geral que
    o ataque de dicionario, porem mais lento e, como na literatura real
    sobre criptoanalise automatizada do Playfair, NEM SEMPRE converge -
    sobretudo em mensagens curtas. Ver statistical_attack.py para os
    detalhes e a discussao de honestidade academica sobre essa limitacao.

    Este modo e uma demonstracao isolada: ao contrario de /intercept, ele
    NAO encaminha nada para Bob (o fluxo principal de validacao do projeto
    continua sendo o ataque de dicionario).
    """
    data = request.get_json(force=True) or {}
    ciphertext = (data.get("ciphertext") or "").strip().upper()

    if not ciphertext:
        return jsonify({"error": "Nenhum texto cifrado recebido."}), 400

    result = statistical_attack(ciphertext)
    return jsonify(result)


@app.route("/intercept", methods=["POST"])
def intercept():
    data = request.get_json(force=True) or {}
    ciphertext = (data.get("ciphertext") or "").strip().upper()

    if not ciphertext:
        return jsonify({"error": "Nenhum texto cifrado recebido."}), 400

    intercepted_at = time.time()
    intercepted_log.append({"ciphertext": ciphertext, "at": intercepted_at})

    attack_result = dictionary_attack(ciphertext, WORDLIST)

    bob_ack = None
    forwarded = False
    if attack_result["cracked"]:
        try:
            response = requests.post(
                f"{BOB_URL}/receive",
                json={
                    "ciphertext": ciphertext,
                    "recovered_message": attack_result["recovered_message"],
                    "cracked_key": attack_result["cracked_key"],
                    "confidence": attack_result["confidence"],
                    "compromised": True,
                },
                timeout=10,
            )
            response.raise_for_status()
            bob_ack = response.json()
            forwarded = True
        except requests.exceptions.RequestException as exc:
            bob_ack = {"error": "Falha ao encaminhar para Bob.", "detail": str(exc)}
    else:
        # Mesmo sem quebrar a cifra, Eve encaminha o texto cifrado original
        # para Bob, que e o unico capaz de le-lo com a chave verdadeira
        # (fora do ataque de dicionario, este projeto nao simula Bob
        # decifrando, pois o foco didatico e a quebra por Eve).
        try:
            response = requests.post(
                f"{BOB_URL}/receive",
                json={
                    "ciphertext": ciphertext,
                    "recovered_message": None,
                    "cracked_key": None,
                    "confidence": None,
                    "compromised": False,
                },
                timeout=10,
            )
            response.raise_for_status()
            bob_ack = response.json()
            forwarded = True
        except requests.exceptions.RequestException as exc:
            bob_ack = {"error": "Falha ao encaminhar para Bob.", "detail": str(exc)}

    return jsonify({
        "intercepted_ciphertext": ciphertext,
        "intercepted_at": intercepted_at,
        "wordlist_used": WORDLIST,
        "attempts": attack_result["attempts"],
        "cracked": attack_result["cracked"],
        "cracked_key": attack_result["cracked_key"],
        "recovered_message": attack_result["recovered_message"],
        "confidence": attack_result["confidence"],
        "forwarded_to_bob": forwarded,
        "bob_ack": bob_ack,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, threaded=True)
