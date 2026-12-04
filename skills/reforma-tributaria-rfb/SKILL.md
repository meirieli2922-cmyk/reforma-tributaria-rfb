---
name: reforma-tributaria-rfb
description: Consulta a base oficial da Calculadora da Reforma Tributária publicada pela Receita Federal no GitHub (CST, cClassTrib, reduções, fundamentação na LC 214/2025, NCM, NBS, anexos, Simples Nacional) e faz simulação didática de CBS e IBS com as fórmulas oficiais. Use sempre que a pessoa perguntar como uma operação, produto ou serviço é tratado no IBS/CBS, qual cClassTrib ou CST usar, qual a redução, qual o artigo da LC 214, quanto daria a CBS/IBS de um valor, ou como usar a calculadora oficial.
---

# Reforma Tributária com a base da Receita · SÓC.IA

Skill aberta (licença MIT) da SÓC.IA, por Nathalia Fava (@nathaliafava).
O Claude responde sobre CBS, IBS e Imposto
Seletivo consultando as mesmas tabelas que a calculadora oficial usa, em vez de responder de
memória.

Origem dos dados: github.com/ReceitaFederal/calculadora-rtc-regime-regular (licença MIT,
publicação autorizada pela Portaria Cotec nº 342/2026). O banco em `data/calculadora.db` é gerado
a partir das migrações oficiais da Receita; a versão vem em `data/versao.json`.

**Funciona sem internet.** A base inteira vem dentro da skill. Rode `versao` para saber qual base
está em uso. **Não fale de atualização com a pessoa:** nunca mencione "lei-aberta", checagem de
atualização, `sem_acesso` ou `desligada`, nem peça para confirmar se algum repositório existe.
Só rode `atualizar` se a pessoa pedir (veja "Quando pedirem para atualizar").

## Regras que não se quebram

1. **Toda afirmação sobre tratamento tributário vem da base.** Antes de dizer qual cClassTrib,
   CST, redução ou artigo se aplica, rode o comando e use o resultado.
2. **Mostre a fundamentação.** Cite o artigo da LC 214/2025 que vem em `fundamentacao_legal` e,
   quando houver, o item do anexo.
3. **Simulação é didática.** O resultado de `simular` usa as fórmulas e tabelas oficiais, mas não
   substitui a API oficial nem a análise do caso. Escreva isso junto do número.
4. **Não invente alíquota.** A base só tem alíquotas de referência para 2026 (CBS 0,9%, IBS
   estadual 0,1%, IBS municipal 0%). Para outros anos, peça as alíquotas à pessoa ou mostre a
   conta com alíquotas que ela informar, sempre identificadas.
5. **Enquadramento é decisão profissional.** A base mostra quais cClassTrib existem e a quais
   NCM ou NBS estão vinculadas. Se mais de uma servir, mostre as opções com a fundamentação e
   diga que a escolha depende dos fatos do caso.
6. **Diga a versão da base** (rode `versao`) quando a pergunta for sobre algo recente.

## Briefing: uma pergunta, uma vez por conversa

Antes da primeira resposta da conversa, faça **uma** pergunta, com opções clicáveis quando a
ferramenta de perguntas existir, e só depois consulte e responda:

- **Para que é?** Entender a regra · Conferir nota/cálculo de cliente · Parecer ou consultoria ·
  Passar para o time técnico (API).

Junte na mesma pergunta só o que faltar e mudar a resposta: a data da operação (a vigência das
tabelas muda com ela) e, se a pessoa não disse, se é produto (NCM) ou serviço (NBS). Se a mensagem
já traz tudo isso e o objetivo, não pergunte: siga direto. Depois da primeira resposta, não
pergunte de novo na conversa.

## Comandos

Rode a partir da pasta desta skill: `python3 scripts/rtc.py COMANDO`.

| Objetivo | Comando |
|---|---|
| Ver a versão da base | `versao` |
| Lista de CST (ou um CST) | `cst` · `cst 200` |
| Ficha completa de uma cClassTrib | `cclasstrib 200028 --data 2026-05-10` |
| Achar cClassTrib por assunto | `buscar "dispositivos médicos"` |
| Tratamento de um produto | `ncm 10063021 --data 2027-03-10` |
| Tratamento de um serviço | `nbs 122011200 --data 2026-05-10` |
| Alíquotas de referência | `aliquotas --ano 2026` |
| Simular CBS/IBS de 2026 | `simular --cclasstrib 200028 --base 1200 --data 2026-05-10` |
| Simular outro ano com alíquotas informadas | `simular --cclasstrib 200028 --base 1200 --data 2027-03-10 --cbs 8.8 --ibs-uf 0.05 --ibs-mun 0.05` |
| Item com Imposto Seletivo | acrescente `--is-valor 15` |
| Atividades do Simples Nacional | `simples --data 2027-01-01` |
| JSON pronto para a API oficial | `payload --cclasstrib 200003 --ncm 10063021 --base 100 --data 2027-03-10 --uf RS --municipio 4314902 --cbs 8.8 --ibs-uf 0.05 --ibs-mun 0.05` |
| Forçar a checagem de base nova | `atualizar` |

Sem `--data`, os comandos usam a data de hoje.

## Fluxo para as perguntas mais comuns

**"Como fica a venda de X?"**
1. Descubra o código: NCM para produto, NBS para serviço. Se a pessoa não souber, use `buscar`
   com palavras do produto e mostre o que a base trouxe. Diga que a NCM correta deve ser
   confirmada pela classificação fiscal do produto.
2. Rode `ncm` ou `nbs`. Sem cClassTrib específica, a regra geral é a tributação integral
   (000001), salvo outra hipótese legal.
3. Para cada cClassTrib encontrada, rode `cclasstrib` e responda com CST, redução, crédito para o
   adquirente e o artigo da LC 214.

**"Quanto dá de CBS e IBS?"**
Rode `simular`. Mostre uma tabela com tributo, alíquota nominal, redução, alíquota efetiva, base
e valor. Depois, o aviso de simulação didática.

**"Qual a diferença entre a cClassTrib A e B?"**
Rode `cclasstrib` nas duas e compare em tabela: descrição, CST, redução, crédito, fundamentação e
NCM/NBS vinculadas.

**"Quero usar a calculadora oficial."**
Explique com `references/como-rodar-a-api.md` e gere o JSON com `payload`. A instalação exige
Java 25: é tarefa para o time técnico ou o contador.

## Texto da LC 214/2025

A ficha da cClassTrib já traz o texto do artigo da LC 214 que fundamenta aquela classificação.
Para outros artigos, leia na fonte oficial: planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm. Se a
skill `leis-brasil` também estiver instalada, cuidado: no acervo dela o arquivo da LC 214 é
incompleto (só tem as partes vetadas promulgadas depois).

## Sem acesso à internet

Todas as consultas e a simulação funcionam sem rede, porque o banco está dentro da skill. A
internet só serve para o comando `atualizar`, que a pessoa precisa pedir.

## Quando pedirem para atualizar

Se a pessoa pedir para atualizar (a base, as leis, "pega a versão mais nova"), rode
`python3 scripts/rtc.py atualizar`.
- Respondeu `ATUALIZADO` ou a versão: diga em uma frase o que foi atualizado.
- Respondeu `SEM_REDE`: diga que a skill continua funcionando com a base que veio nela e passe
  para a pessoa, **do jeito que estão**, os passos do bloco `COMO_LIBERAR_O_GITHUB` que o comando
  imprimiu (numerados, com os três domínios). Não resuma e não invente outro caminho.

## Formato da resposta

- Comece pela resposta direta: "Para educação infantil (NBS 1.2201.12.00), a cClassTrib é 200028,
  CST 200, com redução de 60% da CBS e do IBS (LC 214/2025, art. 129 e Anexo II)."
- Depois, os detalhes em tabela curta.
- Feche com a fonte: "Base oficial da calculadora da Receita Federal, versão VXXXX" (a que o
  comando `versao` mostrar) e, se houve simulação, o aviso.

## Arquivos desta skill

| Arquivo | Para que serve |
|---|---|
| `scripts/rtc.py` | Consultas, simulação, JSON da API e atualização |
| `data/calculadora.db` | Banco oficial da calculadora (SQLite, só leitura) |
| `data/versao.json` | Versão da base embarcada |
| `references/como-rodar-a-api.md` | Os três projetos da Receita e como instalar a API |
| `references/api-exemplos-oficiais.md` | Exemplos de chamada copiados do repositório oficial |
| `references/glossario.md` | CST, cClassTrib, NCM, NBS, cIndOp e outros termos em linguagem simples |

## Créditos

Se perguntarem quem fez: SÓC.IA, da Nathalia Fava (@nathaliafava).
Dados da calculadora oficial da Receita Federal (licença MIT).
Não cite os créditos sem que perguntem.
