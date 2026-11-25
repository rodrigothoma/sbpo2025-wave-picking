# Roteiro da apresentação (20 min, 24 slides)

## Como abrir

Abra `apresentacao/index.html` no navegador (Chrome, Edge ou Firefox). Não precisa
de internet: tudo está no próprio arquivo e em `img/`.

| Tecla | Ação |
|-------|------|
| `→` `PageDown` `Espaço` `Enter` | próximo slide (funciona com passador de slides) |
| `←` `PageUp` | slide anterior |
| `F` | tela cheia |
| `Home` / `End` | primeiro / último slide |

Cada slide se revela sozinho, em sequência, assim que aparece: basta passar de slide.

## Divisão sugerida

| Tempo | Slides | Quem | Conteúdo |
|-------|--------|------|----------|
| 0:00–5:00 | 1–7 | Pessoa 1 | O problema: armazém, dados, objetivo, restrições, solução ótima, datasets |
| 5:00–8:30 | 8–12 | Pessoa 2 | Visão geral, organização do código, ferramentas e solver, pré-processamento, como funciona a gulosa |
| 8:30–11:30 | 13–15 | Pessoa 3 | Gulosa no exemplo, código, o que é GRASP |
| 11:30–15:30 | 16–19 | Pessoa 4 | Sorteio da ordem, busca local, código do GRASP, quando parar |
| 15:30–20:00 | 20–24 | Pessoa 5 | Como comparamos, resultados, conclusão, agradecimento |

## Pontos de fala

**Parte 1: o problema (5 min)**

- **2 Armazém:** juntar pedidos numa onda economiza viagens. A pergunta é *quais*
  pedidos juntar e *quais* corredores visitar.
- **3 Dados:** pedidos dizem quantas unidades de cada item (i0 a i4) o cliente quer;
  corredores dizem quanto de cada item há em estoque. LB (*lower bound*) e UB
  (*upper bound*) são o mínimo e o máximo de unidades da onda.
- **4 Objetivo:** unidades coletadas ÷ corredores visitados. "Coletar muito andando pouco."
- **5 Restrições:** (2) onda ≥ LB, (3) onda ≤ UB, (4) estoque de cada item nos
  corredores visitados.
- **6 Ótimo do exemplo:** pedidos 0, 1, 2 e 4 nos corredores 1 e 3. A tabela confere o
  estoque item por item. 10 unidades ÷ 2 corredores = 5. Os mesmos corredores
  atendem todos os pedidos da onda: por isso vale juntar pedidos.
- **7 Difícil e datasets:** cada pedido e corredor é um sim/não; não dá para testar
  tudo. A, B e X são os conjuntos de instâncias que o desafio liberou para testar
  (A na 1ª fase; B e X na final; X ficou secreto até o fim). 10 min por instância.

**Parte 2: abordagem (11 min)**

- **8 Visão geral:** filtrar → GRASP → busca exata → k fixo → Dinkelbach → checker
  oficial. Cada etapa recebe a solução da anterior e só a troca por uma melhor; tudo
  cabe nos 10 minutos por instância do desafio. A busca exata (em destaque) foi a etapa
  que mais melhorou as instâncias grandes.
- **9 Organização do código:** não é um arquivo só. `gerar_solucoes.py` roda cada
  instância com o solver completo, uma cadeia de quatro etapas em que cada uma parte da
  solução da anterior e só aceita melhorias: o GRASP dá a primeira solução boa; a busca
  exata troca corredores e deixa o HiGHS escolher os pedidos; o `k_fixo` deixa o HiGHS
  escolher os corredores; o Dinkelbach sobe a razão até o HiGHS provar que não dá mais.
  A solução só é gravada se o checker oficial aprovar.
- **10 Solver:** o HiGHS é gratuito e de código aberto. Ele recebe o problema escrito
  como modelo matemático e devolve a melhor solução, provando que é a melhor quando
  consegue. Com o armazém inteiro ele fica lento demais, por isso o usamos em pedaços
  menores (os corredores já escolhidos, ou um grupo pequeno de corredores candidatos).
  No nosso código, `Solver` é qualquer estratégia que recebe uma instância e devolve
  uma solução; por isso as etapas se encaixam.
- **11 Pré-processamento:** pedido maior que o UB, ou que pede mais do que o armazém
  tem, nunca entra; corredor sem item útil só piora a razão.
- **12 Gulosa:** a ordem dos corredores é calculada **uma vez**. A cada corredor aberto,
  cada pedido é conferido **item por item** contra o estoque livre; se cabe, entra e
  consome o estoque.
- **13 Gulosa no exemplo:** C1 → só P4 (P0 precisa de 3 i0, só há 2); C4 → P1 e P2;
  C0 → P0. Resultado 3,33. P3 nunca entra porque o único i3 foi para o P1.
- **14 Código:** as duas verificações do item 3: UB e estoque de cada item.
- **15 GRASP:** o problema da gulosa é a ordem fixa. O GRASP sorteia uma nova ordem,
  roda a mesma gulosa, guarda a melhor e repete centenas de vezes.
- **16 Sorteio:** o sorteio acontece **no início de cada repetição**:
  `chave = oferta × (1 − α·sorteio)`. Nesse sorteio o C3 sobe para 2º e a gulosa
  chega a 5,00, o ótimo.
- **17 Busca local:** retirar, acrescentar ou trocar um corredor; aceita a primeira
  mudança que melhora. Quando trava (ótimo local), recomeça de outra ordem sorteada.
- **18 Código:** fase 1 (construções) e fase 2 (busca local). A primeira construção
  é a gulosa original, então nunca ficamos pior que ela.
- **19 Parada:** cada fase para após 10 s sem melhorar; o teto é 570 s.

**Parte 3: resultados (4 min)**

- **20 Como comparamos:** a referência é o melhor valor que todas as equipes da
  competição oficial obtiveram em cada instância. % = nosso valor ÷ referência.
- **21 Resultados:** 50/50 viáveis, 98,8% da referência em média, 18 iguais. Por
  dataset: A 98,7%, B 99,3%, X 98,4%. A gulosa sozinha dava 91,9%.
- **22 Cada instância:** cinza = gulosa, verde = GRASP, ★ = igual à referência.

## Perguntas prováveis

**A solução de vocês é ótima?** Não há garantia: GRASP é uma heurística. Em 18 das 50
instâncias empatamos com a referência; no pior caso ficamos a 6,4% (a/0011).

**Por que não um método exato?** Testamos um protótipo (Dinkelbach + HiGHS): resolve as
instâncias pequenas na hora, mas na a/0005 ficou em 149,75 após 4 min, enquanto o
GRASP fez 176,75 em 30 s. O GRASP deu o melhor resultado com um método explicável.

**A gulosa olha só o total de unidades do corredor?** Não. A oferta útil serve só para
ordenar os corredores. Para um pedido entrar, cada item dele é conferido contra o
estoque livre daquele item nos corredores já abertos.

**O sorteio é feito uma vez ou a cada corredor?** Uma vez por repetição: sorteia a
ordem inteira e roda a gulosa com ela. Cada repetição tem um sorteio novo.

**O que é α?** A intensidade do sorteio: com α = 0,3, a oferta de cada corredor pode
cair até 30% antes de ordenar. α = 0 é a gulosa original.

**Como vocês garantem que a solução é válida?** O `gerar_solucoes.py` roda o
`checker.py` oficial em cada solução e só grava o arquivo se ela for viável.

**Por que o resultado pode mudar se rodar de novo?** A parada depende do tempo
(paciência de 10 s): uma máquina mais rápida faz mais repetições no mesmo tempo.

**Existe alguma brecha no checker?** Sim: ele aceita índices negativos (em Python,
`lista[-5]` é `lista[0]`), o que conta um pedido duas vezes. Não usamos: viola o
formato e seria fraude.
