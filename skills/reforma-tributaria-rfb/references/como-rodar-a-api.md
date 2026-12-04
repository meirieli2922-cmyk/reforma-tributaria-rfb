# Os projetos da Receita Federal e como rodar a calculadora

A Receita Federal publicou três projetos no GitHub, em github.com/ReceitaFederal, todos com
licença MIT. A publicação foi autorizada pela Portaria Cotec nº 342/2026.

| Projeto | O que faz | Tecnologia |
|---|---|---|
| calculadora-rtc-regime-regular | Calcula CBS, IBS e Imposto Seletivo no regime regular, consulta as tabelas oficiais e gera e valida o XML dos grupos de tributação | Java 25, Spring Boot, SQLite |
| calculadora-rtc-simples-nacional | Calcula CBS e IBS das operações do Simples Nacional | Java 25, Spring Boot |
| calculadora-rtc-gerador-danfse | Gera o PDF do DANFSe a partir do XML da NFS-e | Go |

Esta skill já traz o banco do primeiro projeto, que também tem as tabelas do Simples Nacional.
Por isso as consultas funcionam sem instalar nada. Para o cálculo oficial, com memória de cálculo
e XML, é preciso rodar a API.

## Quem deve instalar

O time técnico, a software house do ERP ou um contador com apoio de TI. A Receita descreve a
calculadora como componente para ser integrado aos sistemas, não como programa para o usuário
final.

## Passo a passo (resumo do README oficial)

1. Instalar o Java 25 ou mais novo.
2. Clonar: `git clone https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git`
3. Gerar o banco (obrigatório), na raiz do projeto:
   ```bash
   mkdir -p ./calculadora/db
   ./mvnw flyway:migrate -Dflyway.configFiles=./flyway/flyway-pro.conf --batch-mode --errors
   ```
4. Subir a API:
   ```bash
   ./mvnw spring-boot:run -Dspring-boot.run.profiles=offline
   ```
5. A API fica em `http://localhost:8080/api` e a documentação interativa em
   `http://localhost:8080/api/swagger-ui.html`.

No Windows, use `mvnw.cmd` no lugar de `./mvnw`.

## Endpoints mais usados

| Para quê | Endpoint |
|---|---|
| Calcular a operação (para no primeiro erro) | `POST /api/calculadora/regime-geral` |
| Calcular com erro por item, sem parar os outros | `POST /api/calculadora/observabilidade/regime-geral` |
| Explicar um código de erro | `GET /api/calculadora/observabilidade/erros?codigo=REG-011` |
| Gerar o XML do resultado | `POST /api/calculadora/xml/generate?tipo=nfe` |
| Validar XML contra o XSD | `POST /api/calculadora/xml/validate?tipo=nfe&subtipo=grupo` |
| Tabelas abertas (CST, cClassTrib, NCM, NBS, alíquotas) | `GET /api/calculadora/dados-abertos/...` |

Simples Nacional (porta 8082):
`POST /api/calculadora/observabilidade/simples-nacional` e
`GET /api/calculadora/simples-nacional/atividades?data=AAAA-MM-DD`.

DANFSe: o serviço em Go sobe na porta 8080 por padrão (variável `SERVER_PORT`) e também pode
rodar em Docker. As rotas e o formato estão no README do projeto.

## Como o Claude ajuda aqui

- Gerar o JSON da operação: `python3 scripts/rtc.py payload ...`
- Explicar a resposta da API: cada grupo traz `memoriaCalculo` em texto, e o Claude traduz para
  linguagem simples.
- Explicar um erro: com o código do erro (ex.: `REG-011`), use o endpoint de erros ou procure o
  código no repositório.
- Com o Claude Code ou um ambiente com Java, o próprio Claude pode clonar, gerar o banco e subir
  a API seguindo estes passos.
