"""
playfair.py - Implementacao real da Cifra de Playfair (lado Alice / remetente)

Este modulo implementa, com rastreamento (trace) didatico de cada etapa:
  1. Limpeza e normalizacao da chave e da mensagem
  2. Construcao da matriz 5x5
  3. Preparacao da mensagem (remocao de espacos, tratamento de letras
     repetidas, insercao da letra de preenchimento 'X')
  4. Divisao em digrafos (pares de letras)
  5. Criptografia digrafo a digrafo, com a regra aplicada
     (mesma linha / mesma coluna / retangulo)

Alfabeto utilizado: 25 letras (I e J compartilham a mesma celula),
que e a convencao classica da Cifra de Playfair.
"""

import unicodedata

ALPHABET = "ABCDEFGHIKLMNOPQRSTUVWXYZ"  # 25 letras - sem o J (fundido em I)


def strip_accents(text: str) -> str:
    """Remove acentos (ex: A, E, C) para que a cifra trabalhe em A-Z puro."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def clean_text(text: str) -> str:
    """
    Normaliza um texto livre para o alfabeto da cifra:
      - remove acentos
      - converte para maiusculas
      - remove tudo que nao for letra A-Z
      - converte J -> I (convencao classica do Playfair)
    """
    text = strip_accents(text).upper()
    only_letters = [ch for ch in text if "A" <= ch <= "Z"]
    converted = ["I" if ch == "J" else ch for ch in only_letters]
    return "".join(converted)


def build_matrix(key: str):
    """
    Constroi a matriz 5x5 da cifra de Playfair a partir da chave.

    Retorna um dicionario com o trace completo do processo, pronto para
    ser exibido na Tela 2 (Geracao da Matriz):
      - chave_original
      - chave_limpa (maiuscula, sem acento, J->I)
      - chave_sem_repetidas (letras unicas, na ordem de aparicao)
      - letras_restantes (alfabeto remanescente, em ordem A-Z)
      - matrix: lista de 5 listas de 5 letras
      - position_of: dict letra -> (linha, coluna) 1-indexado
    """
    clean_key = clean_text(key)

    seen = set()
    key_no_repeats = []
    for ch in clean_key:
        if ch not in seen:
            seen.add(ch)
            key_no_repeats.append(ch)

    remaining_letters = [ch for ch in ALPHABET if ch not in seen]

    full_sequence = key_no_repeats + remaining_letters  # sempre 25 letras

    matrix = [full_sequence[row * 5:(row + 1) * 5] for row in range(5)]

    position_of = {}
    for r, row in enumerate(matrix):
        for c, letter in enumerate(row):
            position_of[letter] = (r + 1, c + 1)  # 1-indexado para exibicao

    return {
        "original_key": key,
        "clean_key": clean_key,
        "key_no_repeats": key_no_repeats,
        "remaining_letters": remaining_letters,
        "matrix": matrix,
        "position_of": position_of,
    }


def split_digraphs(message: str):
    """
    Divide a mensagem limpa em digrafos, aplicando as regras classicas:
      - Se as duas letras de um par forem iguais, insere 'X' entre elas
        (e a segunda letra original volta para o inicio do proximo par).
      - Se a mensagem tiver comprimento impar, adiciona 'X' ao final.

    Retorna o trace de cada decisao tomada, para exibir na Tela 3.
    """
    steps = []
    pairs = []
    i = 0
    n = len(message)

    while i < n:
        a = message[i]
        if i + 1 == n:
            b = "X"
            steps.append({
                "type": "padding_final",
                "detail": f"Numero impar de letras restantes: '{a}' recebe X de preenchimento.",
            })
            i += 1
        else:
            b = message[i + 1]
            if a == b:
                b = "X"
                steps.append({
                    "type": "double_letter",
                    "detail": f"Letras repetidas ('{a}{message[i+1]}'): insere-se X entre elas.",
                })
                i += 1
            else:
                i += 2
        pairs.append(a + b)

    return {
        "digraphs": pairs,
        "steps": steps,
    }


def locate(position_of, letter):
    return position_of[letter]


def encrypt_pair(pair, matrix, position_of):
    """
    Criptografa um unico digrafo aplicando as 3 regras classicas do Playfair.
    Retorna um dicionario com o trace completo (posicoes, regra, resultado),
    no formato esperado pela Tela 4 (Processo de Criptografia).
    """
    a, b = pair[0], pair[1]
    ra, ca = position_of[a]
    rb, cb = position_of[b]

    if ra == rb:
        rule = "mesma_linha"
        rule_label = "Mesma linha"
        na = matrix[ra - 1][ca % 5]        # uma coluna a direita (com wrap)
        nb = matrix[rb - 1][cb % 5]
    elif ca == cb:
        rule = "mesma_coluna"
        rule_label = "Mesma coluna"
        na = matrix[ra % 5][ca - 1]        # uma linha abaixo (com wrap)
        nb = matrix[rb % 5][cb - 1]
    else:
        rule = "retangulo"
        rule_label = "Retangulo"
        na = matrix[ra - 1][cb - 1]        # mesma linha de a, coluna de b
        nb = matrix[rb - 1][ca - 1]        # mesma linha de b, coluna de a

    result = na + nb

    return {
        "pair": pair,
        "positions": {a: [ra, ca], b: [rb, cb]},
        "rule": rule,
        "rule_label": rule_label,
        "result": result,
    }


def encrypt_message(message: str, key: str):
    """
    Pipeline completo de criptografia, retornando todo o trace didatico
    usado pelas Telas 3, 4 e 5 do frontend.
    """
    matrix_info = build_matrix(key)
    cleaned = clean_text(message)
    digraph_info = split_digraphs(cleaned)

    encryption_steps = [
        encrypt_pair(pair, matrix_info["matrix"], matrix_info["position_of"])
        for pair in digraph_info["digraphs"]
    ]

    ciphertext = "".join(step["result"] for step in encryption_steps)

    return {
        "original_message": message,
        "cleaned_message": cleaned,
        "matrix_info": matrix_info,
        "digraph_info": digraph_info,
        "encryption_steps": encryption_steps,
        "ciphertext": ciphertext,
    }


if __name__ == "__main__":
    # Auto-teste rapido usando o exemplo do enunciado do trabalho
    result = encrypt_message("ATAQUE AO SERVIDOR", "SEGURANCA")
    print("Matriz:")
    for row in result["matrix_info"]["matrix"]:
        print(" ".join(row))
    print("\nMensagem limpa:", result["cleaned_message"])
    print("Digrafos:", result["digraph_info"]["digraphs"])
    print("\nPasso a passo:")
    for step in result["encryption_steps"]:
        print(step["pair"], "->", step["rule_label"], "->", step["result"])
    print("\nTexto cifrado final:", result["ciphertext"])
