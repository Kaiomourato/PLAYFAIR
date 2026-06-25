"""
statistical_attack.py - Ataque ESTATISTICO (sem dicionario) ao container Eve.

Diferente do ataque de dicionario (que testa um numero pequeno e FIXO de
chaves conhecidas), este modulo tenta reconstruir a matriz Playfair do
ZERO, por busca heuristica (hill-climbing com reaquecimento, no estilo de
"simulated annealing"), avaliando milhares de matrizes candidatas e
pontuando cada uma por quao parecido com portugues real seria o texto
decifrado resultante (frequencia de letras + frequencia de bigramas).

HONESTIDADE ACADEMICA - leia antes de usar:
Buscar a matriz certa entre as 25! (~1,55 x 10^25) permutacoes possiveis e
um problema genuinamente dificil de otimizacao combinatoria. Este modulo
implementa uma tecnica real (a mesma familia usada em trabalhos academicos
sobre criptoanalise automatizada do Playfair), mas, como na literatura,
ELA NAO GARANTE encontrar a chave exata - especialmente em mensagens curtas,
onde ha pouco sinal estatistico. Por isso a funcao abaixo retorna sempre o
MELHOR candidato encontrado dentro do orcamento de tempo, acompanhado de uma
pontuacao de confianca, em vez de simular um "sucesso garantido". Mensagens
mais longas tendem a produzir resultados mais confiaveis.
"""

import math
import random
import time

ALPHABET = "ABCDEFGHIKLMNOPQRSTUVWXYZ"

# Frequencia aproximada de letras no portugues (valores amplamente citados
# na literatura de linguistica), com I e J somados (Playfair classico funde
# J em I). Usada para a classica "analise de frequencia de letras".
_MONOGRAM_FREQ = {
    "A": 14.63, "E": 12.57, "O": 10.73, "S": 7.81, "R": 6.53,
    "I": 6.58, "D": 4.99, "N": 5.05, "M": 4.74, "U": 4.63,
    "T": 4.34, "C": 3.88, "L": 2.78, "P": 2.52, "V": 1.67,
    "G": 1.30, "H": 1.28, "Q": 1.20, "B": 1.04, "F": 1.02,
    "Z": 0.47, "X": 0.21, "K": 0.02, "W": 0.01, "Y": 0.01,
}
_total = sum(_MONOGRAM_FREQ.values())
MONOGRAM_PROB = {k: v / _total for k, v in _MONOGRAM_FREQ.items()}

# Bigramas comuns do portugues com peso relativo aproximado (didatico, nao
# extraido de um corpus especifico). Usado como reforço estrutural, com
# pouco peso em relacao a frequencia de letras (mais robusta em textos
# curtos) para evitar que falsos-positivos dominem a busca.
_COMMON_BIGRAMS = {
    "DE": 120, "ES": 100, "OS": 95, "RA": 90, "AS": 85, "EN": 80, "AR": 78,
    "ER": 75, "OR": 72, "RE": 70, "TA": 68, "TO": 65, "DO": 64, "DA": 62,
    "CO": 60, "CA": 58, "ME": 56, "TE": 55, "NT": 54, "ST": 52, "AD": 50,
    "AL": 48, "AN": 47, "EM": 65, "IS": 44, "RO": 43, "SE": 60, "QU": 42,
    "UE": 58, "EI": 40, "AM": 39, "EL": 38, "IA": 50, "ON": 36, "IN": 45,
    "IC": 34, "OM": 33, "UM": 40, "UN": 30, "AT": 38, "NA": 55, "CI": 36,
    "TI": 35, "LA": 33, "RI": 34, "MA": 42, "PA": 38, "VA": 30, "VE": 32,
    "AC": 30, "EC": 30, "ID": 32, "UR": 33, "SA": 36, "SO": 34, "NO": 38,
    "PO": 32, "PR": 30, "TR": 32, "FA": 24, "LO": 30, "MO": 32, "NE": 36,
    "NI": 28, "PE": 34, "VI": 30, "BA": 26, "CE": 30, "DI": 32, "GU": 22,
    "IL": 24, "IM": 28, "IR": 26, "IT": 30, "LE": 32, "LI": 28, "MI": 26,
    "OU": 28, "PI": 22, "SI": 30, "SU": 22, "UA": 18, "UI": 20, "UT": 18,
}
_BIGRAM_BASELINE = 4
_W_MONOGRAM = 2.0
_W_BIGRAM = 1.0


def _bigram_weight(bg):
    return _COMMON_BIGRAMS.get(bg, _BIGRAM_BASELINE)


def score_text(text):
    """Log-verossimilhança (quanto maior, mais 'parecido com portugues')."""
    n = len(text)
    if n < 2:
        return -1e9
    mono = sum(math.log(MONOGRAM_PROB.get(ch, 0.0005)) for ch in text)
    bi = sum(math.log(_bigram_weight(text[i:i + 2])) for i in range(n - 1))
    return _W_MONOGRAM * mono + _W_BIGRAM * bi


def _decrypt_with_flat(ciphertext, flat_seq):
    matrix = [flat_seq[r * 5:(r + 1) * 5] for r in range(5)]
    pos = {matrix[r][c]: (r, c) for r in range(5) for c in range(5)}
    out = []
    for i in range(0, len(ciphertext) - 1, 2):
        a, b = ciphertext[i], ciphertext[i + 1]
        ra, ca = pos[a]
        rb, cb = pos[b]
        if ra == rb:
            out.append(matrix[ra][(ca - 1) % 5] + matrix[rb][(cb - 1) % 5])
        elif ca == cb:
            out.append(matrix[(ra - 1) % 5][ca] + matrix[(rb - 1) % 5][cb])
        else:
            out.append(matrix[ra][cb] + matrix[rb][ca])
    return "".join(out)


def _random_flat():
    seq = list(ALPHABET)
    random.shuffle(seq)
    return seq


def _neighbor(flat_seq):
    """Gera uma matriz vizinha: troca 2 celulas (70%), 2 linhas (15%) ou
    2 colunas inteiras (15%) - moves estruturais maiores ajudam a escapar
    de otimos locais que trocas de celula isolada nao alcançam."""
    seq = flat_seq[:]
    x = random.random()
    if x < 0.70:
        i, j = random.sample(range(25), 2)
        seq[i], seq[j] = seq[j], seq[i]
    elif x < 0.85:
        r1, r2 = random.sample(range(5), 2)
        seq[r1 * 5:r1 * 5 + 5], seq[r2 * 5:r2 * 5 + 5] = (
            seq[r2 * 5:r2 * 5 + 5], seq[r1 * 5:r1 * 5 + 5]
        )
    else:
        c1, c2 = random.sample(range(5), 2)
        for r in range(5):
            i1, i2 = r * 5 + c1, r * 5 + c2
            seq[i1], seq[i2] = seq[i2], seq[i1]
    return seq


def _flat_to_matrix(flat_seq):
    return [flat_seq[r * 5:(r + 1) * 5] for r in range(5)]


def hill_climb_search(ciphertext, time_budget_s=5.0, evals_per_restart=8000):
    """
    Busca por simulated annealing com reaquecimento e reinicios aleatorios,
    limitada por um orcamento de TEMPO (nao de iteracoes), para que a
    demonstracao em sala tenha duracao previsivel independente do tamanho
    da mensagem.

    Retorna um dicionario com o melhor candidato encontrado, sua pontuacao
    interna (log-verossimilhanca) e estatisticas de execucao.
    """
    start = time.time()
    best_seq, best_score = None, -1e18
    restarts_done = 0
    evaluations = 0

    while time.time() - start < time_budget_s:
        restarts_done += 1
        current = _random_flat()
        cur_score = score_text(_decrypt_with_flat(ciphertext, current))
        evaluations += 1
        stale = 0
        temp = 3.0
        evals_this_restart = 0

        while (time.time() - start < time_budget_s
               and evals_this_restart < evals_per_restart):
            temp = max(0.02, temp * 0.997)
            candidate = _neighbor(current)
            cscore = score_text(_decrypt_with_flat(ciphertext, candidate))
            evaluations += 1
            evals_this_restart += 1

            if cscore > cur_score:
                current, cur_score, stale = candidate, cscore, 0
            elif random.random() < math.exp((cscore - cur_score) / temp):
                current, cur_score = candidate, cscore
                stale += 1
            else:
                stale += 1

            if stale > 500:
                temp = min(3.0, temp * 3)
                stale = 0

            if cur_score > best_score:
                best_seq, best_score = current[:], cur_score

    matrix = _flat_to_matrix(best_seq)
    recovered = _decrypt_with_flat(ciphertext, best_seq)
    elapsed = time.time() - start

    return {
        "matrix": matrix,
        "recovered_message": recovered,
        "internal_score": round(best_score, 2),
        "restarts": restarts_done,
        "evaluations": evaluations,
        "elapsed_s": round(elapsed, 2),
    }


def plausibility_score(text):
    """
    Pontuacao 0.0-1.0 baseada em quanto do texto e EFETIVAMENTE COBERTO por
    palavras reais do portugues (>=6 letras) encontradas como substring.

    Por que cobertura proporcional, e nao apenas contagem de palavras: em
    textos longos ha "area de superficie" suficiente para que 1-2 palavras
    reais apareçam por pura coincidencia dentro de ruido (confirmado
    empiricamente: o texto totalmente errado "...ASEGUROPNEDATITF..."
    continha por acaso as palavras "SEGURO" e "ESTADO" e teria sido
    declarado falso-sucesso com uma metrica baseada so em contagem). Exigir
    que uma fracao substancial dos CARACTERES do texto esteja coberta por
    palavras reconhecidas e uma barra muito mais dificil de cruzar por
    acaso.
    """
    if len(text) < 6:
        return 0.0, []

    found = [w for w in _PT_WORDS if len(w) >= 6 and w in text]
    found.sort(key=len, reverse=True)

    # soma o comprimento das palavras encontradas SEM dupla contagem de
    # caracteres sobrepostos (ex.: "SERVIDORES" e "SERVIDOR" no mesmo trecho)
    covered = [False] * len(text)
    for w in found:
        start = 0
        while True:
            idx = text.find(w, start)
            if idx == -1:
                break
            for i in range(idx, idx + len(w)):
                covered[i] = True
            start = idx + 1

    coverage = sum(covered) / len(text)
    # exige cobertura substancial: 40% do texto coberto -> score 1.0
    score = min(1.0, coverage / 0.40)
    return round(score, 3), found


_PT_WORDS = {
    # vocabulario tematico (seguranca/redes/computacao) - alta chance de
    # aparecer em mensagens de exemplo desta propria demonstracao
    "ATAQUE", "ATAQUES", "SERVIDOR", "SERVIDORES", "SEGURANCA", "SISTEMA",
    "SISTEMAS", "DEFESA", "QUARTEL", "MILITAR", "REDE", "REDES",
    "COMPUTADOR", "COMPUTADORES", "INTERNET", "SENHA", "SENHAS", "CHAVE",
    "CHAVES", "CIFRA", "CIFRAS", "MENSAGEM", "MENSAGENS", "ANALISE",
    "DESENVOLVIMENTO", "FACULDADE", "ESTUDANTE", "PROFESSOR", "PROFESSORA",
    "INFORMACAO", "INFORMACOES", "TECNOLOGIA", "SEGURO", "PERIGO",
    "VITORIA", "CIDADE", "ESTADO", "GOVERNO", "POLICIA", "EXERCITO",
    "DADOS", "DADO", "ACESSO", "USUARIO", "USUARIOS", "PROTOCOLO",
    "CRIPTOGRAFIA", "VULNERABILIDADE", "AMEACA", "AMEACAS", "FIREWALL",
    "BACKUP", "AUDITORIA", "INVASOR", "INVASORES", "HACKER", "VIRUS",
    "MALWARE", "CONEXAO", "TRANSMISSAO", "RECEPTOR", "REMETENTE",
    "DESTINATARIO", "CRIPTOANALISE", "ALGORITMO", "ALGORITMOS", "MATRIZ",
    # vocabulario geral comum (cobertura ampla, palavras de 5+ letras)
    "TEMPO", "VIDA", "MUNDO", "FORMA", "GRUPO", "LUGAR", "PESSOA",
    "PESSOAS", "TRABALHO", "HISTORIA", "MOMENTO", "RESULTADO",
    "QUESTAO", "PROBLEMA", "PROCESSO", "PROJETO", "SOCIEDADE", "POLITICA",
    "ECONOMIA", "EMPRESA", "MERCADO", "PRODUTO", "SERVICO", "CLIENTE",
    "QUALIDADE", "QUANTIDADE", "EXEMPLO", "EXPERIENCIA", "CONHECIMENTO",
    "EDUCACAO", "ESCOLA", "UNIVERSIDADE", "DISCIPLINA", "ATIVIDADE",
    "DOCUMENTO", "RELATORIO", "PESQUISA", "CIENCIA", "NATUREZA", "SAUDE",
    "MEDICO", "HOSPITAL", "FAMILIA", "AMIGO", "AMIGOS", "CRIANCA",
    "CRIANCAS", "HOMEM", "MULHER", "PAIS", "FILHO", "FILHA", "IRMAO",
    "VIAGEM", "CAMINHO", "DIREITO", "JUSTICA", "LIBERDADE", "VERDADE",
    "REALIDADE", "FUTURO", "PASSADO", "PRESENTE", "COMECO", "FINAL",
    "DURANTE", "ANTES", "DEPOIS", "ENQUANTO", "PORQUE", "ENTRETANTO",
    "TAMBEM", "SEMPRE", "NUNCA", "TALVEZ", "REALMENTE", "CERTAMENTE",
    "POSSIVEL", "IMPOSSIVEL", "NECESSARIO", "IMPORTANTE", "DIFICIL",
    "FACIL", "GRANDE", "PEQUENO", "NOVO", "VELHO", "BOM", "MAU",
    "BRASIL", "PIAUI", "TERESINA", "NORDESTE", "REGIAO", "PAIS",
}


def statistical_attack(ciphertext, time_budget_s=6.0, success_threshold=0.25):
    """Roda a busca e empacota o resultado no mesmo formato (success,
    confidence, recovered_message) usado pelo ataque de dicionario."""
    result = hill_climb_search(ciphertext, time_budget_s=time_budget_s)
    confidence, found_words = plausibility_score(result["recovered_message"])
    success = confidence >= success_threshold

    return {
        "method": "statistical_search",
        "matrix": result["matrix"],
        "recovered_message": result["recovered_message"],
        "confidence": confidence,
        "found_words": found_words,
        "success": success,
        "restarts": result["restarts"],
        "evaluations": result["evaluations"],
        "elapsed_s": result["elapsed_s"],
    }


if __name__ == "__main__":
    # Auto-teste rapido
    import sys
    sys.path.insert(0, ".")
    from playfair import build_matrix as _bm  # reaproveita o builder de Eve

    def _encrypt_for_test(message, key):
        info = _bm(key)
        matrix, pos = info["matrix"], info["position_of"]
        clean = "".join(c for c in message.upper() if "A" <= c <= "Z").replace("J", "I")
        pairs = []
        i = 0
        while i < len(clean):
            a = clean[i]
            if i + 1 == len(clean):
                b = "X"; i += 1
            else:
                b = clean[i + 1]
                if a == b:
                    b = "X"; i += 1
                else:
                    i += 2
            pairs.append((a, b))
        out = []
        for a, b in pairs:
            ra, ca = pos[a]; rb, cb = pos[b]
            if ra == rb:
                out.append(matrix[ra - 1][ca % 5] + matrix[rb - 1][cb % 5])
            elif ca == cb:
                out.append(matrix[ra % 5][ca - 1] + matrix[rb % 5][cb - 1])
            else:
                out.append(matrix[ra - 1][cb - 1] + matrix[rb - 1][ca - 1])
        return "".join(out)

    ct = _encrypt_for_test("ATAQUE AO SERVIDOR", "SEGURANCA")
    print("Ciphertext:", ct)
    res = statistical_attack(ct, time_budget_s=6.0)
    print(f"Recuperado: {res['recovered_message']}  | confianca={res['confidence']}"
          f" | sucesso={res['success']} | tempo={res['elapsed_s']}s"
          f" | avaliacoes={res['evaluations']} | restarts={res['restarts']}")
