"""
playfair.py - Lado Eve (atacante): construcao de matriz, descriptografia
e ataque de dicionario com validacao por criptoanalise estatistica simples.

A logica de construcao da matriz e identica a do container Alice (mesmo
algoritmo classico de Playfair), pois Eve precisa testar cada chave
candidata construindo a mesma matriz que Alice teria construido.
"""

import unicodedata

ALPHABET = "ABCDEFGHIKLMNOPQRSTUVWXYZ"

# Bigramas mais frequentes do portugues (aproximacao para fins didaticos).
# Usados para pontuar a "plausibilidade linguistica" de um texto decifrado,
# emulando uma criptoanalise estatistica simplificada (Tela 10: o ataque
# real explora exatamente a frequencia de digrafos do idioma).
COMMON_PT_BIGRAMS = {
    "DE", "RA", "ES", "OS", "AS", "EN", "AR", "ER", "OR", "RE",
    "TA", "TO", "DO", "DA", "CO", "CA", "ME", "TE", "NT", "ST",
    "AD", "AL", "AN", "EM", "IS", "RO", "SE", "QU", "UE", "EI",
    "AM", "EL", "IA", "ON", "IN", "IC", "OM", "UM", "UN", "AT",
}

VOWELS = set("AEIOU")


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def clean_text(text: str) -> str:
    text = strip_accents(text).upper()
    only_letters = [ch for ch in text if "A" <= ch <= "Z"]
    converted = ["I" if ch == "J" else ch for ch in only_letters]
    return "".join(converted)


def build_matrix(key: str):
    """Mesma construcao de matriz usada por Alice (necessaria para Eve
    poder testar cada chave candidata do seu dicionario)."""
    clean_key = clean_text(key)

    seen = set()
    key_no_repeats = []
    for ch in clean_key:
        if ch not in seen:
            seen.add(ch)
            key_no_repeats.append(ch)

    remaining_letters = [ch for ch in ALPHABET if ch not in seen]
    full_sequence = key_no_repeats + remaining_letters
    matrix = [full_sequence[row * 5:(row + 1) * 5] for row in range(5)]

    position_of = {}
    for r, row in enumerate(matrix):
        for c, letter in enumerate(row):
            position_of[letter] = (r + 1, c + 1)

    return {"matrix": matrix, "position_of": position_of}


def decrypt_pair(pair, matrix, position_of):
    """Aplica a regra inversa do Playfair a um digrafo cifrado."""
    a, b = pair[0], pair[1]
    ra, ca = position_of[a]
    rb, cb = position_of[b]

    if ra == rb:
        na = matrix[ra - 1][(ca - 2) % 5]   # uma coluna a esquerda (wrap)
        nb = matrix[rb - 1][(cb - 2) % 5]
    elif ca == cb:
        na = matrix[(ra - 2) % 5][ca - 1]   # uma linha acima (wrap)
        nb = matrix[(rb - 2) % 5][cb - 1]
    else:
        na = matrix[ra - 1][cb - 1]         # retangulo e auto-inverso
        nb = matrix[rb - 1][ca - 1]

    return na + nb


def decrypt_message(ciphertext: str, key: str) -> str:
    """Descriptografa um texto cifrado completo usando a chave candidata."""
    info = build_matrix(key)
    matrix, position_of = info["matrix"], info["position_of"]

    cleaned = clean_text(ciphertext)
    plaintext_chars = []
    for i in range(0, len(cleaned) - 1, 2):
        pair = cleaned[i:i + 2]
        plaintext_chars.append(decrypt_pair(pair, matrix, position_of))

    return "".join(plaintext_chars)


def plausibility_score(text: str) -> float:
    """
    Pontuacao heuristica (0.0 a 1.0) de quao parecido um texto decifrado
    e com portugues real. Combina:
      - proporcao de vogais (portugues fica tipicamente entre 40% e 52%)
      - frequencia de bigramas comuns do portugues

    Isso simula, de forma simplificada e didatica, uma criptoanalise
    estatistica: textos decifrados com a chave ERRADA tendem a virar
    "ruido" sem este padrao linguistico; com a chave CERTA, o padrao
    aparece com forca.
    """
    if len(text) < 2:
        return 0.0

    vowel_count = sum(1 for ch in text if ch in VOWELS)
    vowel_ratio = vowel_count / len(text)
    # Pontuacao maxima quando a proporcao de vogais esta no intervalo
    # tipico do portugues (0.40 a 0.52); cai conforme se afasta dele.
    ideal_center = 0.46
    vowel_score = max(0.0, 1 - abs(vowel_ratio - ideal_center) / 0.30)

    bigram_hits = 0
    total_bigrams = len(text) - 1
    for i in range(total_bigrams):
        if text[i:i + 2] in COMMON_PT_BIGRAMS:
            bigram_hits += 1
    bigram_score = bigram_hits / total_bigrams if total_bigrams else 0.0

    # Penaliza sequencias improvaveis de consoantes repetidas (ex: "QQ", "ZK")
    repeat_penalty = 0.0
    for i in range(len(text) - 1):
        if text[i] == text[i + 1] and text[i] not in VOWELS and text[i] != "X":
            repeat_penalty += 0.05

    score = (0.45 * vowel_score) + (0.55 * bigram_score) - repeat_penalty
    return max(0.0, min(1.0, score))


def dictionary_attack(ciphertext: str, wordlist, min_threshold: float = 0.45):
    """
    Executa um ataque de dicionario real: para cada chave candidata da
    wordlist, decifra o texto interceptado e calcula sua plausibilidade
    linguistica (criptoanalise estatistica simplificada).

    Todas as chaves sao testadas e pontuadas. A unica chave declarada
    "Sucesso" e a de MAIOR pontuacao entre todas as candidatas, desde que
    essa pontuacao supere 'min_threshold' (uma chave aleatoria nao deve
    ser capaz de passar por puro acaso). Isso evita falsos positivos
    quando mais de uma chave erra cruzar um limiar fixo isoladamente.

    Retorna o trace completo de tentativas (para a Tela 8 - Criptoanalise)
    e o resultado final.
    """
    attempts = []

    for candidate_key in wordlist:
        decrypted = decrypt_message(ciphertext, candidate_key)
        score = plausibility_score(decrypted)
        attempts.append({
            "key": candidate_key,
            "decrypted_preview": decrypted,
            "score": round(score, 3),
            "success": False,
        })

    best_idx = max(range(len(attempts)), key=lambda i: attempts[i]["score"])
    best = attempts[best_idx]
    cracked = best["score"] >= min_threshold

    if cracked:
        best["success"] = True

    return {
        "attempts": attempts,
        "cracked": cracked,
        "cracked_key": best["key"] if cracked else None,
        "recovered_message": best["decrypted_preview"] if cracked else None,
        "confidence": best["score"] if cracked else None,
    }


if __name__ == "__main__":
    # Auto-teste: cifra "DMBMRGNMEGSZLCTE" (saida do teste de Alice) deve
    # ser quebrada pelo dicionario contendo SEGURANCA.
    wordlist = ["IFPI", "COMPUTACAO", "ADS", "PIAUI", "SISTEMA",
                "SEGURANCA", "SERVIDOR", "REDE"]
    result = dictionary_attack("DMBMRGNMEGSZLCTE", wordlist)
    for a in result["attempts"]:
        status = "Sucesso" if a["success"] else "Falhou"
        print(f"Tentando chave {a['key']}... {status} "
              f"(score={a['score']}, texto='{a['decrypted_preview']}')")
    print("\nChave quebrada:", result["cracked_key"])
    print("Mensagem recuperada:", result["recovered_message"])
