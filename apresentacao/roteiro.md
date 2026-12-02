# Roteiro da apresentação (até 20 min, 25 slides)

Orientações da banca: mínimo de 10 e máximo de 20 minutos por grupo, com pelo menos
5 minutos só sobre a descrição do problema; sem formalismos, com figuras e gráficos e
explicações em alto nível.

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

## Divisão entre os membros

| Tempo | Slides | Quem | Conteúdo |
|-------|--------|------|----------|
| 0:00–5:00 | 1–7 | Leonardo Dorneles | O problema: armazém, dados, objetivo, restrições, solução ótima, datasets |
| 5:00–8:00 | 8–11 | Gabriel Ortiz | Visão geral, organização do código, o que é um solver, pré-processamento |
| 8:00–11:30 | 12–16 | Fade Kanaan | Gulosa (como funciona, exemplo, código), GRASP e busca local |
| 11:30–15:30 | 17–20 | Rodrigo Thoma | O gargalo nos pedidos, busca exata, corredores apontados pelo HiGHS, Dinkelbach |
| 15:30–19:30 | 21–25 | Gustavo dos Anjos | Resultados, evolução por etapa, cada instância, conclusão, agradecimento |

A divisão segue o que cada um fez no código, para que quem apresenta consiga responder
às perguntas da sua parte: o Gabriel fez o gerador em lote; o Fade, o GRASP e a busca
local; o Rodrigo, a busca exata, o PLI com k fixo e o Dinkelbach; o Gustavo, as métricas
do avaliador, as figuras de análise e o refino. O Leonardo apresenta o problema, a parte
obrigatória de pelo menos 5 minutos.

## Pontos de fala

**Parte 1: o problema (5 min) · Leonardo**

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

**Parte 2: abordagem (6 min e 30 s) · Gabriel (slides 8–11) e Fade (slides 12–16)**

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
  roda a mesma gulosa, guarda a melhor e repete centenas de vezes. No exemplo, a ordem
  sorteada C1, C3, … já chega ao ótimo 5,00.
- **16 Busca local:** retirar, acrescentar ou trocar um corredor; aceita a primeira
  mudança que melhora. Quando trava (ótimo local), recomeça de outra ordem sorteada.
  Até aqui, chegamos a 98,8% da referência.

**Parte 2b: o que fez a diferença (4 min) · Rodrigo**

- **17 O gargalo eram os pedidos:** a gulosa encaixa os pedidos um a um e deixa buracos
  no estoque. Com os corredores fixos, o HiGHS acha a melhor combinação de pedidos em
  frações de segundo. Em x/0010, sem o corredor 222 (8 corredores), a gulosa fica em
  7 628 unidades, abaixo do mínimo de 7 668; o HiGHS chega a 7 680, razão 960,0, contra
  921,9 da nossa solução de 9 corredores.
- **18 Busca exata:** os mesmos movimentos da busca local, mas quem escolhe os pedidos
  de cada vizinho é o HiGHS. Testa os 60 corredores de fora com mais oferta e aceita a
  primeira melhoria. Em x/0010: só reescolher os pedidos já leva de 921,9 a 925,6;
  tirar o corredor 222 leva a 960,0; e três trocas chegam a 964,6, o melhor do desafio.
  Foi a etapa que mais ajudou: de 22 para 43 instâncias no melhor valor.
- **19 HiGHS aponta os corredores:** alguns bons corredores têm pouca oferta e ficavam
  fora da busca. Numa versão rápida do problema, em que vale visitar "meio corredor"
  (é a *relaxação linear*, se perguntarem), o HiGHS dá uma nota a cada corredor. Os 20
  de maior nota e os atuais vão para o problema de verdade, com um corredor a menos,
  igual ou a mais. Em x/0008, depois da busca exata (10 corredores, razão 421,4), nove
  dos nossos corredores estavam entre os 21 primeiros da nota, mas um era só o 238º; o
  HiGHS achou 9 corredores, sem esse, com razão 438,2, o melhor do desafio.
- **20 Dinkelbach:** com a razão atual, pergunta ao HiGHS se existe onda que colete mais
  por corredor. Se existe, ela vira a referência e a pergunta se repete; quando a
  resposta é "não", está provado que a solução é ótima. Em a/0009: 4,18 → 4,29 → 4,42
  e a prova. Provou o ótimo em 18 instâncias. Nas instâncias grandes o problema inteiro
  é pesado demais, e por isso as etapas anteriores usam o HiGHS em pedaços.

**Parte 3: resultados (4 min) · Gustavo**

- **21 Resultados:** a referência é o melhor valor de todas as equipes do desafio
  oficial; % = nosso valor ÷ referência. 50/50 viáveis, 99,84% em média, 45 de 50
  iguais ou acima, 151 s em média por instância (máximo 401 s). Por dataset:
  A 99,76%, B 99,93%, X 99,85%.
- **22 Evolução:** gulosa 91,9% → GRASP 98,8% → + Dinkelbach 99,1% → + busca exata
  99,8% → + k fixo 99,84%. As estrelas mostram quantas instâncias estão no melhor valor
  do desafio: de 8 para 45.
- **23 Cada instância:** verde claro = GRASP, verde = final, ★ = igual ou acima da
  referência. Só 5 ficaram abaixo: a/0010, a/0011, b/0006, x/0001 e x/0006, entre
  0,2% e 2,9% da referência.
- **24 Conclusão:** destaque para b/0013, com 757,11, acima do melhor do desafio (757,00).
  A lição: o gargalo era escolher os pedidos; usar o solver nos pedaços certos fez a
  diferença.

## Perguntas prováveis

Cada pergunta indica quem responde, pela parte que apresentou ou pelo código que fez.

**A solução de vocês é ótima?** *(responde: Rodrigo)* Em 18 instâncias o HiGHS provou que sim. Em 45 das 50
estamos iguais ou acima do melhor valor do desafio; nas outras 5 ficamos entre 0,2% e
2,9% abaixo (o pior caso é a/0010, com 97,1%).

**Por que não resolver tudo direto no HiGHS?** *(responde: Rodrigo)* Nas instâncias grandes, o problema inteiro
não termina no tempo: só a primeira etapa do HiGHS leva cerca de 9 s, e em 60 s ele não
encontra nada melhor que o GRASP. Com os corredores fixos, ou com poucos corredores
candidatos, o problema fica pequeno e ele resolve em segundos. Por isso usamos o HiGHS
em pedaços, depois do GRASP.

**O que é o refino (`solvers/refino.py`)? Por que ele é o padrão do gerador?** *(responde: Gustavo)* É uma
alternativa rápida e determinística: parte da gulosa e vai fechando corredores e
removendo pedidos enquanto a razão melhora, sem usar o HiGHS. É o padrão por ser rápido
e reprodutível, mas é bem mais fraco: chega a 93,7% da referência em média, contra
99,8% do solver completo. As soluções entregues vieram do solver completo.

**Os 10 minutos foram respeitados?** *(responde: Gabriel)* Sim: o solver completo roda em até 550 s por
instância (média de 151 s na rodada final).

**A gulosa olha só o total de unidades do corredor?** *(responde: Fade)* Não. A oferta útil serve só para
ordenar os corredores. Para um pedido entrar, cada item dele é conferido contra o
estoque livre daquele item nos corredores já abertos.

**O sorteio é feito uma vez ou a cada corredor?** *(responde: Fade)* Uma vez por repetição: sorteia a
ordem inteira e roda a gulosa com ela. Cada repetição tem um sorteio novo.

**O que é α?** *(responde: Fade)* A intensidade do sorteio: com α = 0,3, a oferta de cada corredor pode
cair até 30% antes de ordenar. α = 0 é a gulosa original.

**Como vocês garantem que a solução é válida?** *(responde: Gabriel)* O `gerar_solucoes.py` roda o
`checker.py` oficial em cada solução e só grava o arquivo se ela for viável.

**Por que o resultado pode mudar se rodar de novo?** *(responde: Fade)* A parada do GRASP depende do tempo
(paciência de 10 s): uma máquina mais rápida faz mais repetições no mesmo tempo. Por
isso o gerador só troca uma solução publicada por outra melhor.

**Existe alguma brecha no checker?** *(responde: Gabriel)* Sim: ele aceita índices negativos (em Python,
`lista[-5]` é `lista[0]`), o que conta um pedido duas vezes. Não usamos: viola o
formato e seria fraude.
