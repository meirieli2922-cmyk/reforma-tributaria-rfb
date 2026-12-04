# Reforma Tributária com a base da Receita (skill para o Claude)

Skill que faz o Claude responder sobre **CBS, IBS e Imposto Seletivo** consultando as mesmas tabelas da calculadora oficial da Receita Federal, em vez de responder de memória.

- CST e cClassTrib, reduções de alíquota e fundamentação na LC 214/2025
- Tratamento por NCM (produtos) e NBS (serviços), anexos e Simples Nacional
- Simulação didática de CBS e IBS com as fórmulas oficiais
- Funciona sem internet: a base vem dentro da skill (`skills/reforma-tributaria-rfb/data/`)

## Como instalar

**No Claude (app ou claude.ai):** baixe este repositório como .zip (botão **Code** > **Download ZIP**), depois vá em Configurações > Skills > Enviar skill.

**No Claude Code:**

```
/plugin marketplace add meirieli2922-cmyk/reforma-tributaria-rfb
/plugin install reforma-tributaria-rfb@reforma-tributaria-rfb
```

## Exemplos de pergunta

- "Como fica a venda de arroz NCM 10063021? Simule sobre R$ 500."
- "Qual cClassTrib usar na venda de medicamentos?"
- "Qual a diferença entre as cClassTrib 200032 e 200009?"

## Aviso

As simulações são didáticas: não substituem a API oficial nem a análise do caso. O enquadramento é decisão profissional.

## Créditos

- Skill criada pela **SÓC.IA**, de Nathalia Fava (@nathaliafava), sob licença MIT. Esta é uma cópia republicada sem alterações.
- Dados da calculadora oficial da Receita Federal: [ReceitaFederal/calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) (licença MIT).
