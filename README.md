# Cifra de Playfair — Cifragem, Transmissão Real entre Containers e Quebra por Criptoanálise

Projeto acadêmico para Segurança da Informação. Demonstra, de ponta a ponta e
com **comunicação HTTP real entre três containers Docker distintos**:

1. Como a Cifra de Playfair cifra uma mensagem (matriz 5×5, dígrafos, as três
   regras de substituição);
2. Como essa mensagem cifrada trafega de fato pela rede Docker, de um
   container para outro;
3. Como um atacante no meio do caminho (Eve) intercepta o tráfego e quebra a
   cifra com um **ataque de dicionário real**, validado por uma heurística de
   criptoanálise estatística (frequência de bigramas + proporção de vogais);
4. Por que essa cifra, considerada segura no século XIX, é trivialmente
   quebrável hoje.

Tudo isso por trás de uma interface única, visual, no estilo "console de
operações de segurança", pensada para ser apresentada em sala de aula a quem
não tem conhecimento profundo de criptografia.

---

## 1. Arquitetura

```
                         SEU NAVEGADOR
                               │
                               │  http://localhost:5000
                               ▼
                    ┌─────────────────────┐
                    │   container ALICE   │   Flask :5000
                    │  (remetente + UI)    │
                    └──────────┬──────────┘
                               │ POST /intercept
                               │ (HTTP real, rede docker)
                               ▼
                    ┌─────────────────────┐
                    │    container EVE     │   Flask :5001
                    │     (atacante)        │
                    └──────────┬──────────┘
                               │ POST /receive
                               │ (HTTP real, rede docker)
                               ▼
                    ┌─────────────────────┐
                    │    container BOB      │   Flask :5002
                    │   (destinatário)       │
                    └─────────────────────┘

           Rede Docker compartilhada: "playfair-net"
```

Pontos importantes da arquitetura:

- **O navegador só conversa com o container Alice.** É Alice (seu backend
  Flask) quem fala com Eve pela rede Docker interna, e é Eve quem fala com
  Bob. Isso evita problemas de CORS e, mais importante, reflete uma rede real:
  o "cliente" (navegador) nunca vê os containers internos diretamente — só o
  ponto de entrada.
- **A cifragem (Telas 1-5) acontece só dentro do container Alice**, sem
  precisar de rede — é matemática pura sobre a matriz 5×5.
- **A transmissão (Tela 6 em diante) é uma chamada HTTP de verdade**, do
  container `alice` para o container `eve`, usando o nome do serviço Docker
  como hostname (`http://eve:5001`). Não é simulação: se você rodar
  `docker compose logs -f`, vai ver essas requisições acontecendo entre
  processos/containers separados.
- **Eve nunca recebe a mensagem original.** Ela só vê o texto cifrado
  interceptado — exatamente como um atacante real veria o tráfego de rede.
- **Eve decide o que Bob recebe.** Se ela quebra a cifra, encaminha a
  mensagem já revelada para Bob (prova de que a comunicação foi violada). Se
  não quebra, encaminha só o texto cifrado, e Bob fica sem conseguir lê-lo
  (este projeto não implementa Bob decifrando com a chave verdadeira, pois o
  foco didático é a quebra pelo atacante).

---

## 2. Estrutura de pastas e explicação de cada arquivo

```
playfair-docker-project/
├── docker-compose.yml          # orquestra os 3 containers e a rede entre eles
│
├── alice/                      # CONTAINER 1 — Remetente
│   ├── Dockerfile              # imagem Python 3.11-slim + Flask
│   ├── requirements.txt        # Flask, requests
│   ├── playfair.py             # implementação da CIFRAGEM (matriz, dígrafos, regras)
│   ├── app.py                  # API Flask: /api/cipher, /api/transmit, serve o frontend
│   └── static/                 # frontend (SPA) — tudo que o navegador carrega
│       ├── index.html          # estrutura das 10 telas + topologia de rede
│       ├── style.css           # tema visual "console de segurança"
│       └── app.js              # lógica do SPA: navegação, chamadas à API, animações
│
├── eve/                         # CONTAINER 2 — Atacante (man-in-the-middle)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── playfair.py             # implementação da DESCRIPTOGRAFIA + ataque de dicionário
│   ├── statistical_attack.py   # 2º modo: busca estatística sem dicionário (hill-climbing)
│   ├── app.py                  # API Flask: /intercept, /attack-statistical, /wordlist
│   └── wordlist.txt            # dicionário de chaves candidatas usadas no ataque
│
└── bob/                          # CONTAINER 3 — Destinatário
    ├── Dockerfile
    ├── requirements.txt
    └── app.py                  # API Flask: /receive, /status
```

### `docker-compose.yml`
Define os três serviços (`alice`, `eve`, `bob`), a rede Docker
`playfair-net` que os conecta, as variáveis de ambiente que dizem a cada
container o endereço dos outros (`EVE_URL`, `BOB_URL`) e as portas publicadas
no host (5000, 5001, 5002) — publicadas de propósito para que, durante a
aula, seja possível abrir cada container individualmente com `curl` e provar
que são processos realmente separados.

### `alice/playfair.py`
O coração da **cifragem**. Implementa, com rastreamento (trace) de cada
etapa para a interface:
- `clean_text` — normaliza o texto (remove acento, maiúsculas, J→I);
- `build_matrix` — monta a matriz 5×5 a partir da chave;
- `split_digraphs` — quebra a mensagem em pares de letras, tratando letras
  repetidas e preenchimento com `X`;
- `encrypt_pair` / `encrypt_message` — aplica as três regras clássicas
  (mesma linha, mesma coluna, retângulo) e monta o texto cifrado final.

### `alice/app.py`
Backend Flask do container Alice. Serve o frontend (`static/index.html`) e
expõe:
- `POST /api/cipher` — roda `playfair.py` e devolve todo o trace didático
  (matriz, dígrafos, passo a passo) para a interface desenhar as Telas 2–5;
- `POST /api/transmit` — **faz a chamada HTTP real** para
  `http://eve:5001/intercept`, repassando o texto cifrado, e devolve a
  resposta de Eve (que já inclui o resultado do ataque e a confirmação de
  Bob) para o frontend;
- `GET /api/wordlist-hint` — busca em Eve a lista de chaves do dicionário,
  só para exibir como dica na Tela 1.

### `alice/static/`
O frontend (SPA sem framework, HTML+CSS+JS puros):
- `index.html` — a estrutura das 10 telas do enunciado e a barra de
  topologia (Alice / Eve / Bob) no topo;
- `style.css` — o tema visual: console escuro estilo SOC (Security
  Operations Center), com cyan = tráfego normal, âmbar = alerta/Eve,
  vermelho = cifra comprometida, violeta = destaque criptográfico;
- `app.js` — toda a lógica de navegação entre telas, chamadas a
  `/api/cipher` e `/api/transmit`, e as animações (matriz sendo montada,
  pacote viajando pela rede, log do ataque sendo "digitado" em tempo real).

### `eve/playfair.py`
O coração do **ataque de dicionário**. Implementa:
- `build_matrix` / `decrypt_pair` / `decrypt_message` — a mesma matriz de
  Alice, mas aplicando a regra inversa para decifrar;
- `plausibility_score` — uma heurística de criptoanálise estatística
  simplificada: mede a proporção de vogais e a frequência de bigramas comuns
  do português no texto decifrado. Texto decifrado com a chave **errada**
  vira ruído sem esse padrão; com a chave **certa**, o padrão aparece com
  força;
- `dictionary_attack` — testa cada chave do `wordlist.txt`, decifra,
  pontua, e declara quebrada a chave de maior pontuação (se ultrapassar um
  limiar mínimo, evitando falso positivo por acaso).

### `eve/statistical_attack.py`
O **segundo modo de ataque** (Modo 2 da Tela 8): uma busca estatística que
**não depende de nenhum dicionário de chaves**. Em vez de testar uma lista
fixa, ela tenta reconstruir a matriz inteira do zero por busca heurística
(hill-climbing com reaquecimento, no estilo *simulated annealing*),
avaliando milhares de matrizes 5×5 candidatas e pontuando cada uma pela
frequência de letras e bigramas do português. Veja a seção 5 abaixo —
**é importante entender as limitações reais deste modo antes de
apresentá-lo**.

### `eve/app.py`
Backend Flask do container Eve:
- `POST /intercept` — recebe o texto cifrado que Alice "enviou" pela rede,
  roda `dictionary_attack`, e **encaminha o resultado para Bob via HTTP real**
  (`http://bob:5002/receive`);
- `POST /attack-statistical` — roda `statistical_attack` (Modo 2). Esta
  rota é uma demonstração isolada: não encaminha nada para Bob, pois o
  fluxo principal de validação do projeto (Tela 9) continua sendo o ataque
  de dicionário;
- `GET /wordlist` — expõe as chaves candidatas (usado pela Tela 1 da
  interface e por quem quiser inspecionar via `curl` durante a aula).

### `eve/wordlist.txt`
O dicionário de chaves candidatas usado no ataque (uma por linha). Vem
preenchido com as chaves do enunciado:
`SEGURANCA, IFPI, COMPUTACAO, ADS, PIAUI, SISTEMA, SERVIDOR, REDE`.
**Edite este arquivo para adicionar a chave que você for usar na sua
apresentação**, caso queira usar uma diferente das padrão — veja a seção 6.

### `bob/app.py`
Backend Flask do container Bob:
- `POST /receive` — recebe o que sobrou depois da mensagem passar (ou não)
  pelas mãos de Eve, e guarda em memória;
- `GET /status` — mostra a última mensagem recebida — útil para, durante a
  aula, rodar `curl http://localhost:5002/status` num terminal separado e
  provar que Bob é, de fato, um processo/container independente.

---

## 3. Como executar

### Pré-requisitos
- Docker e Docker Compose instalados (`docker --version` e
  `docker compose version`).

### Subir o projeto
Na pasta raiz do projeto (onde está o `docker-compose.yml`):

```bash
docker compose up --build
```

Isso constrói as três imagens e inicia os três containers, já conectados na
rede `playfair-net`. Aguarde até ver os três servidores Flask "Running on
http://0.0.0.0:....".

### Acessar a interface
Abra o navegador em:

```
http://localhost:5000
```

Esse é o container Alice — a única porta que a interface visual usa.

### Provar que são containers reais (durante a aula)
Com os containers de pé, em outro terminal:

```bash
curl http://localhost:5002/status      # consulta direta ao container Bob
curl http://localhost:5001/wordlist    # dicionário de chaves do container Eve
docker compose logs -f                 # acompanha o tráfego real entre os 3 containers
docker compose ps                      # mostra os 3 containers rodando separadamente
```

### Encerrar
```bash
docker compose down
```

---

## 4. Roteiro sugerido para a apresentação em sala

1. **Antes de começar:** suba os containers (`docker compose up --build`) e
   deixe um terminal aberto com `docker compose logs -f` em segundo plano,
   visível para a turma — é a prova viva de que existem 3 processos
   conversando.
2. **Tela 1:** explique que Alice vai proteger a mensagem com uma chave.
   Use o exemplo padrão (`ATAQUE AO SERVIDOR` / `SEGURANCA`) ou deixe a
   turma sugerir outra — desde que a chave esteja no dicionário de Eve
   (mostrado na dica da própria tela).
3. **Telas 2–4:** use o botão **"Reproduzir todos"** na Tela 4 para passar
   automaticamente por todos os dígrafos, explicando ao vivo as três regras
   (mesma linha, mesma coluna, retângulo).
4. **Tela 5 → 6:** ao clicar em "TRANSMITIR", aponte para o terminal com os
   logs — a turma vai ver, em tempo real, a requisição chegando em Eve.
5. **Tela 7–8:** a interceptação e o ataque de dicionário. Deixe a animação
   correr — é o momento mais didático: a turma vê cada chave sendo testada e
   rejeitada até a correta funcionar.
6. **Tela 9:** o veredito. Mostre que a mensagem que Bob recebeu já chegou
   comprometida.
7. **Tela 10:** feche com a explicação conceitual — por que a cifra era boa
   para o século XIX e por que não serve mais hoje.
8. **Bônus:** repita o processo com uma chave **fora** do dicionário de Eve
   (ex: `BRASIL`). O ataque vai falhar honestamente, o que é uma ótima
   oportunidade para discutir os **limites** de um ataque de dicionário —
   ele só funciona se a chave estiver na lista testada.

---

## 5. O Modo 2 (busca estatística) — leia antes de apresentar

A Tela 8 tem um segundo bloco, abaixo do ataque de dicionário: um botão
**"Tentar busca estatística (sem dicionário)"**. Ele existe para contrastar
dois tipos bem diferentes de criptoanálise, e é importante apresentá-lo com
a expectativa correta.

**O que ele faz de verdade:** ao clicar, Eve gera milhares de matrizes 5×5
aleatórias e as refina por ~6 segundos com uma busca heurística
(hill-climbing / simulated annealing), pontuando cada candidata pela
frequência de letras e bigramas do português. Nenhuma chave é testada — a
matriz é reconstruída do zero. É uma implementação real dessa técnica, não
uma simulação.

**O que ele honestamente NÃO garante:** encontrar a chave exata. O espaço
de busca tem 25! (~1,55 × 10²⁵) matrizes possíveis, e isso é um problema
genuinamente difícil de otimização combinatória — o mesmo seria verdade na
literatura acadêmica sobre criptoanálise automatizada do Playfair. Durante
o desenvolvimento deste projeto, testes empíricos extensos mostraram algo
mais surpreendente do que se esperava:

- Em mensagens **curtas** (16 letras), a busca quase sempre **não
  converge** — pouco sinal estatístico para guiar a otimização.
- **Mensagens mais longas NÃO resolvem isso de forma confiável.** Testamos
  textos de até ~570 letras com orçamentos de até 60 segundos (e dezenas de
  reinícios aleatórios) e a taxa de sucesso continuou baixa. Um diagnóstico
  mais profundo mostrou por quê: a busca local (hill-climbing) consegue
  voltar exatamente à matriz certa se começar a até ~8 trocas de distância
  dela — mas uma matriz de partida aleatória está, em média, a ~20+ trocas
  de distância. Mais texto cifrado torna o sinal mais forte *uma vez que
  você já está perto*, mas não resolve o problema de **alcançar** essa
  vizinhança a partir de um ponto aleatório. Nem mesmo um algoritmo
  genético com recombinação (testado mas não incluído na versão final, por
  não ter superado o hill-climbing simples neste problema) contornou essa
  limitação.
- Por isso a interface **nunca finge sucesso**: ela reporta o melhor
  candidato encontrado, sua "confiança" (baseada em palavras reais de
  português reconhecidas no texto recuperado, com cobertura proporcional
  do texto — não na mesma métrica que guia a busca, para evitar falso
  positivo) e as estatísticas da busca (quantas matrizes foram avaliadas,
  quantos reinícios).

**Por que isso é, na verdade, o ponto pedagógico mais valioso desse modo:**
o contraste entre os dois ataques é didaticamente rico exatamente *por
causa* dessa diferença de confiabilidade — e o motivo técnico (alcance da
busca local vs. tamanho do espaço de busca) é, em si, um ótimo gancho para
discutir por que ataques sem informação auxiliar são tão mais caros que
ataques de dicionário:

| | Ataque de dicionário (Modo 1) | Busca estatística (Modo 2) |
|---|---|---|
| Precisa de uma lista de chaves? | Sim | Não |
| Velocidade | Instantâneo | ~6 segundos (de propósito) |
| Confiabilidade | Determinístico (acha se a chave estiver na lista) | Probabilístico — raramente converge, mesmo em textos longos |
| O que limita o sucesso | A chave não estar na lista | O ponto de partida aleatório quase nunca cai perto o suficiente da solução |

Sugestão de fala em aula: *"Um ataque de dicionário é barato mas limitado
ao que está na lista. Um ataque estatístico sem dicionário é geral, mas
muito mais caro — e, como vocês acabaram de ver rodando ao vivo, quase
nunca funciona, mesmo com mensagens longas e bastante tempo de busca. Isso
acontece porque o espaço de matrizes possíveis é gigantesco e um ponto de
partida aleatório quase nunca cai perto o suficiente da resposta certa
para a busca local conseguir refinar até lá. É exatamente por isso que,
na prática, atacantes preferem ataques de dicionário ou de texto
conhecido sempre que possível."*

---

## 6. Customizando para sua apresentação

- **Trocar a chave/mensagem padrão:** edite os atributos `value` e o texto
  dentro de `<textarea>` em `alice/static/index.html` (Tela 1).
- **Adicionar chaves ao dicionário de Eve:** edite `eve/wordlist.txt` (uma
  chave por linha, sem acento) e rode `docker compose up --build` novamente.
- **Ajustar a sensibilidade do ataque:** o parâmetro `min_threshold` em
  `eve/playfair.py` (função `dictionary_attack`) controla o quão "parecido
  com português real" um texto decifrado precisa ser para Eve declarar
  sucesso. O valor padrão (0.45) foi calibrado para funcionar bem com
  mensagens curtas/médias em português.

---

## 7. Notas técnicas e de honestidade acadêmica

- O **ataque de dicionário** é real: Eve de fato decifra o texto com cada
  chave candidata usando a regra inversa do Playfair — não há nenhuma
  "trapaça" comparando com a mensagem original (Eve nunca a recebe).
- A **validação de sucesso** usa uma heurística simplificada de
  criptoanálise estatística (frequência de bigramas do português + proporção
  de vogais), inspirada na técnica real de análise de frequência usada
  historicamente contra cifras clássicas. Não é um classificador de
  linguagem natural sofisticado — é deliberadamente simples, para ser
  explicável em uma aula.
- Por isso, o ataque só tem sucesso garantido se a chave usada por Alice
  estiver no `wordlist.txt` de Eve. Isso é uma limitação **real** de
  qualquer ataque de dicionário (não um defeito do projeto) e vale a pena
  ser discutida em aula.
- O **Modo 2 (busca estatística)** é igualmente real — uma implementação
  genuína de hill-climbing/simulated annealing sobre o espaço de matrizes
  5×5 — mas, como discutido na seção 5, **não há garantia de convergência**.
  Vale notar uma decisão de design importante: a métrica usada para *guiar*
  a busca (frequência de letras/bigramas) é diferente da métrica usada para
  *validar* o resultado final (presença de palavras reais de português).
  Isso é deliberado: usar a mesma heurística para guiar e validar permite
  que a busca "engane" a própria validação, convergindo para sequências de
  letras que pontuam bem na heurística sem formar texto real — algo
  observado empiricamente durante o desenvolvimento deste projeto.
