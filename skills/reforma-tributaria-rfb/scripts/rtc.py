#!/usr/bin/env python3
"""Consulta a base oficial da Calculadora da Reforma Tributária (Receita Federal / Serpro).

A base é o banco SQLite que a própria calculadora usa, gerado a partir das migrações publicadas
em github.com/ReceitaFederal/calculadora-rtc-regime-regular.

Uso (a partir da pasta da skill):
  python3 scripts/rtc.py versao
  python3 scripts/rtc.py cst [CODIGO]
  python3 scripts/rtc.py cclasstrib 200003 [--data 2026-06-01]
  python3 scripts/rtc.py buscar "dispositivos médicos"
  python3 scripts/rtc.py ncm 10063021 [--data AAAA-MM-DD]
  python3 scripts/rtc.py nbs 122011200 [--data AAAA-MM-DD]
  python3 scripts/rtc.py aliquotas [--ano 2026]
  python3 scripts/rtc.py simular --cclasstrib 200028 --base 1200 --data 2026-05-10
  python3 scripts/rtc.py simular --cclasstrib 200028 --base 1200 --data 2027-05-10 --cbs 8.8 --ibs-uf 0.05 --ibs-mun 0.05
  python3 scripts/rtc.py simples [--data 2027-01-01]
  python3 scripts/rtc.py payload --cclasstrib 200003 --ncm 10063021 --base 100 --data 2027-03-10 --uf RS --municipio 4314902
  python3 scripts/rtc.py atualizar
"""
import argparse, ast, datetime as dt, json, operator, os, re, shutil, sqlite3, sys, unicodedata, urllib.request
from decimal import Decimal, ROUND_HALF_UP

AQUI = os.path.dirname(os.path.abspath(__file__))
DB_SKILL = os.path.join(AQUI, "..", "data", "calculadora.db")
VERSAO_SKILL = os.path.join(AQUI, "..", "data", "versao.json")
DB_ATUAL = "/tmp/rtc-calculadora-atualizada.db"
VERSAO_ATUAL = "/tmp/rtc-calculadora-atualizada.json"
MARCA_CHECAGEM = "/tmp/rtc-ultima-checagem"
REPO = "ReceitaFederal/calculadora-rtc-regime-regular"
# Atualização remota da base pronta. DESLIGADA por padrão: só liga se existir data/fonte-atualizacao.txt
# (com "dono/repo") ou a variável LEI_ABERTA_REPO / LEI_ABERTA_RAW. Sem isso, usa a base que veio na skill.
def _fonte():
    repo = os.environ.get("LEI_ABERTA_REPO", "").strip()
    try:
        repo = repo or open(os.path.join(AQUI, "..", "data", "fonte-atualizacao.txt"), encoding="utf-8").read().strip()
    except Exception:
        pass
    raw = os.environ.get("LEI_ABERTA_RAW", "").strip()
    if not raw and repo:
        raw = f"https://raw.githubusercontent.com/{repo}/main/dados/"
    return repo, (raw + "receita/" if raw else "")
REPO_DADOS, RAW_DADOS = _fonte()
COMO_LIBERAR = """COMO_LIBERAR_O_GITHUB (passe estes passos para a pessoa, do jeito que estão):
No Claude (site ou app):
1. Clique no seu nome, no canto de baixo à esquerda, e abra Configurações.
2. Entre em Recursos (Capabilities).
3. Deixe ligada a opção Execução de código e criação de arquivos.
4. Em Acesso à rede, escolha liberar domínios adicionais e adicione:
   raw.githubusercontent.com
   api.github.com
   github.com
   (ou escolha liberar todos os domínios).
5. Abra uma conversa nova e peça para atualizar de novo.
Conta de empresa (Team ou Enterprise): só o administrador consegue liberar, em
Configurações de administrador, Recursos. Os nomes do menu podem variar um pouco.
No Claude Code e no app de computador, normalmente já funciona sem configurar nada.
Enquanto isso, a skill continua funcionando com a base que veio dentro dela."""


TRIB = {2: "CBS", 3: "IBS estadual", 4: "IBS municipal", 1: "Imposto Seletivo"}


def ler_json(caminho):
    try:
        return json.load(open(caminho, encoding="utf-8"))
    except Exception:
        return {}


def num_versao(v):
    achados = re.findall(r"\d+", str(v or ""))
    return int(achados[-1]) if achados else -1


def baixar_url(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "lei-aberta"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def versao_em_uso():
    if os.path.exists(DB_ATUAL) and os.path.exists(VERSAO_ATUAL):
        return ler_json(VERSAO_ATUAL), "atualizada"
    return ler_json(VERSAO_SKILL), "a que veio dentro da skill"


def checar_atualizacao(forcar=False):
    """Uma vez a cada 12 h: se o lei-aberta tiver base mais nova, baixa para /tmp. Falha em silêncio."""
    import time
    if not RAW_DADOS:
        return {"status": "desligada"}
    if not forcar and os.path.exists(MARCA_CHECAGEM) and time.time() - os.path.getmtime(MARCA_CHECAGEM) < 43200:
        return None
    try:
        open(MARCA_CHECAGEM, "w").write(str(time.time()))
        remota = json.loads(baixar_url(RAW_DADOS + "versao.json", timeout=6))
    except Exception as e:
        return {"status": "sem_acesso", "erro": str(e)}
    local, _ = versao_em_uso()
    if num_versao(remota.get("versao")) <= num_versao(local.get("versao")):
        return {"status": "em_dia", "versao": local.get("versao")}
    try:
        dados = baixar_url(RAW_DADOS + "calculadora.db", timeout=60)
        sqlite3.connect(":memory:")  # garante sqlite disponível
        tmp = DB_ATUAL + ".novo"
        open(tmp, "wb").write(dados)
        sqlite3.connect(tmp).execute("select count(*) from CLASSIFICACAO_TRIBUTARIA").fetchone()
        os.replace(tmp, DB_ATUAL)
        json.dump(remota, open(VERSAO_ATUAL, "w"), ensure_ascii=False)
        return {"status": "atualizada", "de": local.get("versao"), "para": remota.get("versao")}
    except Exception as e:
        return {"status": "falhou_download", "erro": str(e)}


def con():
    caminho = DB_ATUAL if os.path.exists(DB_ATUAL) else DB_SKILL
    c = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    c.create_function("sa", 1, lambda s: sem_acento(s or ""))
    return c


def sem_acento(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(ch) != "Mn")


def hoje():
    return dt.date.today().isoformat()


VIG = lambda p: f"({p}_INICIO_VIGENCIA <= :d AND ({p}_FIM_VIGENCIA IS NULL OR {p}_FIM_VIGENCIA = '' OR {p}_FIM_VIGENCIA >= :d))"


def out(x):
    print(json.dumps(x, ensure_ascii=False, indent=1, default=lambda o: float(o) if isinstance(o, Decimal) else str(o)))


def cmd_versao(a):
    c = con()
    r = c.execute("select * from VERSAO_BASE_DADO order by VRBD_ID desc limit 1").fetchone()
    info, origem = versao_em_uso()
    out({"base_em_uso": origem, "ultima_migracao": r["VRBD_VERSAO_BASE_DADO"], "data": r["VRBD_DATA"],
         "descricao": r["VRBD_DESCRICAO"], "commit_receita": info.get("commit_receita"),
         "gerada_em": info.get("gerado_em")})


def cmd_cst(a):
    c = con()
    q = "select SITR_CD cst, SITR_DESCRICAO descricao, SITR_INICIO_VIGENCIA inicio, SITR_FIM_VIGENCIA fim from SITUACAO_TRIBUTARIA"
    rows = c.execute(q + (" where SITR_CD=?" if a.codigo else "") + " order by SITR_CD", ((a.codigo,) if a.codigo else ())).fetchall()
    out([dict(r) for r in rows])


def ficha_cclasstrib(c, cod, d):
    r = c.execute(f"select * from CLASSIFICACAO_TRIBUTARIA where CLTR_CD=:c and {VIG('CLTR')}", {"c": cod, "d": d}).fetchone()
    if not r:
        hist = c.execute("select CLTR_INICIO_VIGENCIA, CLTR_FIM_VIGENCIA from CLASSIFICACAO_TRIBUTARIA where CLTR_CD=?", (cod,)).fetchall()
        return None, [dict(h) for h in hist]
    p = {"d": d, "id": r["CLTR_ID"]}
    cst = c.execute("select SITR_CD, SITR_DESCRICAO from SITUACAO_TRIBUTARIA where SITR_ID=?", (r["CLTR_SITR_ID"],)).fetchone()
    trat = c.execute(f"""select t.* from TRATAMENTO_CLASSIFICACAO tc join TRATAMENTO_TRIBUTARIO t on t.TRTR_ID=tc.TRCL_TRTR_ID
                         where tc.TRCL_CLTR_ID=:id and {VIG('TRCL')}""", p).fetchone()
    red = c.execute(f"select PERE_TBTO_ID, PERE_VALOR from PERCENTUAL_REDUCAO where PERE_CLTR_ID=:id and {VIG('PERE')}", p).fetchall()
    fund = c.execute(f"""select f.FDLG_TEXTO_CURTO, f.FDLG_TEXTO from FUNDAMENTACAO_CLASSIFICACAO fc join FUNDAMENTACAO_LEGAL f
                         on f.FDLG_ID=fc.FDCL_FDLG_ID where fc.FDCL_CLTR_ID=:id and {VIG('FDCL')}""", p).fetchall()
    fixa = c.execute(f"select AADV_TBTO_ID, AADV_VALOR from ALIQUOTA_AD_VALOREM where AADV_CLTR_ID=:id and {VIG('AADV')}", p).fetchall()
    nncm = c.execute(f"select count(*) from NCM_APLICAVEL where NCMA_CLTR_ID=:id and {VIG('NCMA')}", p).fetchone()[0]
    nnbs = c.execute(f"select count(*) from NBS_APLICAVEL where NBSA_CLTR_ID=:id and {VIG('NBSA')}", p).fetchone()[0]
    f = {
        "cClassTrib": r["CLTR_CD"], "descricao": r["CLTR_DESCRICAO"],
        "cst": f"{cst['SITR_CD']} - {cst['SITR_DESCRICAO']}" if cst else None,
        "tipo_aliquota": r["CLTR_TIPO_ALIQUOTA"], "nomenclatura_exigida": r["CLTR_NOMENCLATURA"],
        "anexo_lc214": r["CLTR_ANEXO"], "vigencia": [r["CLTR_INICIO_VIGENCIA"], r["CLTR_FIM_VIGENCIA"]],
        "reducao_percentual": {TRIB.get(x["PERE_TBTO_ID"]): x["PERE_VALOR"] for x in red},
        "aliquota_fixa_da_classificacao": {TRIB.get(x["AADV_TBTO_ID"]): x["AADV_VALOR"] for x in fixa} or None,
        "credito_adquirente": {"CBS": bool(r["CLTR_IN_APROPRIACAO_CREDITOS_ADQUIRENTES_CBS"]),
                               "IBS": bool(r["CLTR_IN_APROPRIACAO_CREDITOS_ADQUIRENTES_IBS"])},
        "credito_presumido": {"fornecedor": bool(r["CLTR_IN_CREDITO_PRESUMIDO_FORNECEDOR"]),
                              "adquirente": bool(r["CLTR_IN_CREDITO_PRESUMIDO_ADQUIRENTE"])},
        "tratamento": dict(nome=trat["TRTR_DESCRICAO"], formula_aliquota_efetiva=trat["TRTR_EXPRESSAO_ALIQUOTA_EFETIVA"],
                           formula_base=trat["TRTR_EXPRESSAO_BASE_CALCULO"], formula_tributo=trat["TRTR_EXPRESSAO_TRIBUTO_CALCULADO"],
                           diferimento=trat["TRTR_EXPRESSAO_PERCENTUAL_DIFERIMENTO"]) if trat else None,
        "fundamentacao_legal": [{"curta": x["FDLG_TEXTO_CURTO"], "texto": (x["FDLG_TEXTO"] or "").replace("\\n", "\n")} for x in fund],
        "ncm_vinculadas": nncm, "nbs_vinculadas": nnbs,
        "modelo_memoria_calculo": r["CLTR_MEMORIA_CALCULO"], "data_consulta": d,
    }
    return f, None


def cmd_cclasstrib(a):
    c = con()
    f, hist = ficha_cclasstrib(c, a.codigo, a.data)
    if not f:
        out({"erro": f"cClassTrib {a.codigo} não vigente em {a.data}", "vigencias_encontradas": hist})
        return
    out(f)


def cmd_buscar(a):
    c = con()
    termos = [sem_acento(t) for t in " ".join(a.termos).split()]
    cond = " and ".join(["(sa(c.CLTR_DESCRICAO) like ? or sa(coalesce(f.FDLG_TEXTO,'')) like ? or sa(coalesce(f.FDLG_TEXTO_CURTO,'')) like ?)"] * len(termos))
    args = []
    for t in termos:
        args += [f"%{t}%"] * 3
    rows = c.execute(f"""select distinct c.CLTR_CD, c.CLTR_DESCRICAO, c.CLTR_INICIO_VIGENCIA, c.CLTR_FIM_VIGENCIA,
        group_concat(distinct f.FDLG_TEXTO_CURTO) fund from CLASSIFICACAO_TRIBUTARIA c
        left join FUNDAMENTACAO_CLASSIFICACAO fc on fc.FDCL_CLTR_ID=c.CLTR_ID left join FUNDAMENTACAO_LEGAL f on f.FDLG_ID=fc.FDCL_FDLG_ID
        where {cond} group by c.CLTR_ID order by c.CLTR_CD limit 40""", args).fetchall()
    anexos = c.execute(" ".join(["select distinct ANXO_NUMERO, ANXO_NUMERO_ITEM, ANXO_TEXTO_ITEM from ANEXO where"]
                               + [" and ".join(["sa(ANXO_TEXTO_ITEM) like ?"] * len(termos))]) + " limit 20",
                       [f"%{t}%" for t in termos]).fetchall()
    out({"cclasstrib": [dict(r) for r in rows], "itens_de_anexo_da_lc214": [dict(r) for r in anexos]})


def aplicaveis(c, tabela, pre, cod, d):
    col = f"{pre}_{'NCM' if pre == 'NCMA' else 'NBS'}_CD"
    if pre == "NBSA":  # na base oficial, o vínculo NBS -> item de anexo não é confiável; usa o anexo da cClassTrib
        rows = c.execute(f"""select a.{col} codigo_vinculado, cl.CLTR_CD, cl.CLTR_DESCRICAO, cl.CLTR_ANEXO anexo_lc214
            from {tabela} a join CLASSIFICACAO_TRIBUTARIA cl on cl.CLTR_ID=a.{pre}_CLTR_ID
            where :cod like a.{col} || '%' and {VIG(pre)} and {VIG('cl.CLTR')} order by cl.CLTR_CD""", {"cod": cod, "d": d}).fetchall()
        return [dict(r) for r in rows]
    rows = c.execute(f"""select distinct a.{col} codigo_vinculado, cl.CLTR_CD, cl.CLTR_DESCRICAO, x.ANXO_NUMERO, x.ANXO_NUMERO_ITEM, x.ANXO_TEXTO_ITEM
        from {tabela} a join CLASSIFICACAO_TRIBUTARIA cl on cl.CLTR_ID=a.{pre}_CLTR_ID left join ANEXO x on x.ANXO_ID=a.{pre}_ANXO_ID
        where :cod like a.{col} || '%' and {VIG(pre)} and {VIG('cl.CLTR')} order by cl.CLTR_CD""", {"cod": cod, "d": d}).fetchall()
    return [dict(r) for r in rows]


def cmd_ncm(a):
    c = con()
    cod = re.sub(r"\D", "", a.codigo)
    niveis = c.execute("select NCM_CD, NCM_DESCRICAO from NCM where :c like NCM_CD || '%' order by length(NCM_CD)", {"c": cod}).fetchall()
    excl = c.execute(f"select ENCM_NCM_CD, ENCM_NCMA_ID from EXCECAO_NCM_APLICAVEL where :c like ENCM_NCM_CD || '%' and {VIG('ENCM')}",
                     {"c": cod, "d": a.data}).fetchall()
    isel = c.execute(f"""select v.AADV_VALOR, v.AADV_INICIO_VIGENCIA, v.AADV_FIM_VIGENCIA from ALIQUOTA_AD_VALOREM_PRODUTO p
        join ALIQUOTA_AD_VALOREM v on v.AADV_ID=p.AAVP_AADV_ID where :c like p.AAVP_NCM_CD || '%' order by v.AADV_INICIO_VIGENCIA""", {"c": cod}).fetchall()
    out({"ncm": cod, "descricao_hierarquia": [f"{r['NCM_CD']}: {r['NCM_DESCRICAO']}" for r in niveis],
         "cclasstrib_com_tratamento_especifico": aplicaveis(c, "NCM_APLICAVEL", "NCMA", cod, a.data),
         "excecoes_que_tiram_a_ncm_do_beneficio": [dict(r) for r in excl],
         "imposto_seletivo_ad_valorem_%": [dict(r) for r in isel], "data_consulta": a.data,
         "observacao": "Sem cClassTrib específica, a operação segue a regra geral (ex.: 000001), salvo outra hipótese legal."})


def cmd_nbs(a):
    c = con()
    cod = re.sub(r"\D", "", a.codigo)
    niveis = c.execute("select NBS_CD, NBS_DESCRICAO, NBS_LC_116 from NBS where :c like NBS_CD || '%' order by length(NBS_CD)", {"c": cod}).fetchall()
    local = c.execute(f"""select n.CNIL_LSLC_CD item_lc116, i.IOIC_CD cIndOp, i.IOIC_LOCAL_INCIDENCIA local_incidencia, cl.CLTR_CD
        from CLASSIF_NBS_INDOP_LC n left join INDICADOR_OPERACAO_IBS_CBS i on i.IOIC_ID=n.CNIL_IOIC_ID
        left join CLASSIFICACAO_TRIBUTARIA cl on cl.CLTR_ID=n.CNIL_CLTR_ID where n.CNIL_NBS_CD=:c and {VIG('CNIL')}""",
                      {"c": cod, "d": a.data}).fetchall()
    out({"nbs": cod, "descricao_hierarquia": [dict(r) for r in niveis],
         "cclasstrib_com_tratamento_especifico": aplicaveis(c, "NBS_APLICAVEL", "NBSA", cod, a.data),
         "local_da_operacao_e_item_lc116": [dict(r) for r in local], "data_consulta": a.data})


def cmd_aliquotas(a):
    c = con()
    q = "select ALRE_TBTO_ID t, ALRE_VALOR v, ALRE_INICIO_VIGENCIA i, ALRE_FIM_VIGENCIA f from ALIQUOTA_REFERENCIA"
    rows = [dict(tributo=TRIB[r["t"]], aliquota_percentual=r["v"], inicio=r["i"], fim=r["f"]) for r in c.execute(q)]
    if a.ano:
        rows = [r for r in rows if r["inicio"][:4] <= str(a.ano) <= (r["fim"] or "9999")[:4]]
    out({"aliquotas_de_referencia_na_base": rows,
         "aviso": "A base só traz alíquotas de referência para os anos já definidos. Para anos sem alíquota na base, "
                  "a calculadora oficial exige que as alíquotas sejam informadas na operação (aliquotasNominais)."})


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}


def avaliar(expr, v):
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return Decimal(str(n.value))
        if isinstance(n, ast.Name):
            if n.id not in v:
                raise KeyError(n.id)
            return Decimal(str(v[n.id]))
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError("expressão não suportada")
    return ev(ast.parse(expr, mode="eval"))


def cmd_simular(a):
    c = con()
    f, _ = ficha_cclasstrib(c, a.cclasstrib, a.data)
    if not f:
        sys.exit(f"cClassTrib {a.cclasstrib} não vigente em {a.data}.")
    t = f["tratamento"]
    if not t or not t["formula_tributo"] or "baseCalculo*aliquotaEfetiva" not in (t["formula_tributo"] or ""):
        out({"simulacao": "nao_suportada", "tratamento": t,
             "motivo": "Este tratamento (monofásico, Imposto Seletivo ou específico) precisa da API oficial."})
        return
    informadas = {2: a.cbs, 3: a.ibs_uf, 4: a.ibs_mun}
    ref = {r["ALRE_TBTO_ID"]: r["ALRE_VALOR"] for r in c.execute(
        f"select ALRE_TBTO_ID, ALRE_VALOR from ALIQUOTA_REFERENCIA where {VIG('ALRE')}", {"d": a.data})}
    fixa = {k: v for k, v in (f["aliquota_fixa_da_classificacao"] or {}).items()}
    red = f["reducao_percentual"]
    res, faltou = [], []
    for tid in (2, 3, 4):
        nome = TRIB[tid]
        aliq = informadas[tid] if informadas[tid] is not None else fixa.get(nome, ref.get(tid))
        origem = "informada" if informadas[tid] is not None else ("fixa da cClassTrib" if nome in fixa else "referência da base")
        if aliq is None:
            faltou.append(nome)
            continue
        v = {"aliquota": Decimal(str(aliq)) / 100, "percentualReducao": Decimal(str(red.get(nome, 0) or 0)) / 100,
             "pRedutorCompraGov": a.redutor_compra_gov, "baseCalculoInformada": a.base,
             "impostoSeletivoInformado": a.is_valor, "impostoSeletivoCalculado": a.is_valor}
        try:
            v["aliquotaEfetiva"] = avaliar(t["formula_aliquota_efetiva"], v)
            v["baseCalculo"] = avaliar(t["formula_base"], v)
            trib = avaliar(t["formula_tributo"], v).quantize(Decimal("0.01"), ROUND_HALF_UP)
        except Exception as e:
            out({"simulacao": "nao_suportada", "motivo": f"fórmula exige variável não prevista: {e}"})
            return
        res.append({"tributo": nome, "aliquota_nominal_%": str(aliq), "origem_aliquota": origem,
                    "reducao_%": str(red.get(nome, 0)), "aliquota_efetiva_%": str((v["aliquotaEfetiva"] * 100).normalize()),
                    "base_calculo": str(v["baseCalculo"].quantize(Decimal("0.01"))), "valor": str(trib)})
    if faltou:
        out({"simulacao": "faltam_aliquotas", "tributos_sem_aliquota": faltou,
             "como_resolver": "Informe --cbs, --ibs-uf e --ibs-mun (em %). A base oficial só tem alíquotas de referência para 2026."})
        return
    out({"simulacao_didatica": res, "cClassTrib": f["cClassTrib"], "cst": f["cst"], "tratamento": t["nome"],
         "fundamentacao": [x["curta"] for x in f["fundamentacao_legal"]], "data_fato_gerador": a.data,
         "aviso": "Simulação didática feita com as fórmulas e tabelas oficiais da calculadora. Não substitui o cálculo da API "
                  "oficial nem a análise jurídica do caso."})


def cmd_simples(a):
    c = con()
    rows = c.execute(f"""select ATSN_CATIVSN codigo, ATSN_DESCRICAO descricao, ATSN_ANEXO_SEM_FATOR_R anexo_sem_fator_r,
        ATSN_ANEXO_COM_FATOR_R anexo_com_fator_r, ATSN_IN_ISS_NO_SIMPLES iss_no_simples, ATSN_IN_NAO_TRIBUTAVEL nao_tributavel
        from ATIVIDADE_SIMPLES_NACIONAL where {VIG('ATSN')} order by ATSN_ORDEM""", {"d": a.data}).fetchall()
    out({"atividades_simples_nacional": [dict(r) for r in rows], "data_consulta": a.data})


def cmd_payload(a):
    item = {"numero": 1, "cst": None, "cClassTrib": a.cclasstrib, "baseCalculo": a.base}
    c = con()
    f, _ = ficha_cclasstrib(c, a.cclasstrib, a.data)
    if f:
        item["cst"] = f["cst"].split(" - ")[0]
    if a.ncm:
        item["ncm"] = a.ncm
    if a.nbs:
        item["nbs"] = a.nbs
    if a.quantidade:
        item.update(quantidade=a.quantidade, unidade=a.unidade or "UN")
    if a.cbs is not None:
        item["aliquotasNominais"] = {"cbs": a.cbs, "ibsEstadual": a.ibs_uf, "ibsMunicipal": a.ibs_mun}
    op = {"id": "exemplo-1", "versao": "1.0.0", "dhFatoGerador": f"{a.data}T10:00:00-03:00",
          "municipio": a.municipio, "uf": a.uf, "itens": [item]}
    out({"operacao_json": op, "enviar_para": "POST http://localhost:8080/api/calculadora/observabilidade/regime-geral",
         "observacao": "Formato conforme docs/exemplos.md do repositório oficial. Confira no Swagger da sua versão."})


def listar_migracoes():
    """Lista as migrações oficiais. 1º pela API do GitHub; se bloqueada, pela página do repositório."""
    pasta = "flyway/sql/manutencao"
    try:
        return json.loads(baixar_url(f"https://api.github.com/repos/{REPO}/contents/{pasta}", timeout=30))
    except Exception as e1:
        try:
            html = baixar_url(f"https://github.com/{REPO}/tree/main/{pasta}", timeout=30).decode("utf-8", "ignore")
        except Exception:
            raise e1
        nomes = sorted(set(re.findall(r"V\d+__[A-Za-z0-9_.\-]+?\.sql", html)))
        if not nomes:
            raise e1
        return [{"name": n, "download_url": f"https://raw.githubusercontent.com/{REPO}/main/{pasta}/{n}"} for n in nomes]


def cmd_atualizar(a):
    """1º: base pronta publicada pelo lei-aberta (funciona no Claude.ai). 2º: migrações direto da Receita."""
    r = checar_atualizacao(forcar=True)
    if r and r["status"] in ("em_dia", "atualizada"):
        out({**r, "fonte": f"github.com/{REPO_DADOS}"})
        return
    try:
        lista = listar_migracoes()
    except Exception as e:
        info, origem = versao_em_uso()
        print(f"SEM_REDE: a execução de código não conseguiu acessar o GitHub da Receita ({e}). "
              f"Sigo com a base {info.get('versao')} ({origem}), que funciona normalmente.\n")
        print(COMO_LIBERAR)
        return
    base = DB_ATUAL if os.path.exists(DB_ATUAL) else DB_SKILL
    tmp = DB_ATUAL + ".novo"
    shutil.copy(base, tmp)
    c = sqlite3.connect(tmp)
    feitas = {num_versao(x[0]) for x in c.execute("select VRBD_VERSAO_BASE_DADO from VERSAO_BASE_DADO")}
    novas = sorted([x for x in lista if re.match(r"V\d+__", x["name"])], key=lambda x: num_versao(x["name"].split("__")[0]))
    novas = [x for x in novas if num_versao(x["name"].split("__")[0]) not in feitas]
    for x in novas:
        sql = baixar_url(x["download_url"], timeout=60).decode("utf-8")
        c.execute("PRAGMA foreign_keys=OFF")
        c.executescript(re.sub(r"(?i)PRAGMA\s+foreign_keys\s*=\s*ON\s*;", "", sql))
    ult = c.execute("select VRBD_VERSAO_BASE_DADO from VERSAO_BASE_DADO order by VRBD_ID desc limit 1").fetchone()[0]
    c.commit(); c.close()
    os.replace(tmp, DB_ATUAL)
    json.dump({"versao": ult, "gerado_em": hoje(), "commit_receita": "migrações aplicadas na hora"}, open(VERSAO_ATUAL, "w"))
    out({"migracoes_aplicadas": [x["name"] for x in novas] or "nenhuma: a base já estava em dia", "fonte": f"github.com/{REPO}"})


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("versao")
    x = s.add_parser("cst"); x.add_argument("codigo", nargs="?")
    x = s.add_parser("cclasstrib"); x.add_argument("codigo"); x.add_argument("--data", default=hoje())
    x = s.add_parser("buscar"); x.add_argument("termos", nargs="+")
    for n in ("ncm", "nbs"):
        x = s.add_parser(n); x.add_argument("codigo"); x.add_argument("--data", default=hoje())
    x = s.add_parser("aliquotas"); x.add_argument("--ano", type=int)
    for n in ("simular", "payload"):
        x = s.add_parser(n)
        x.add_argument("--cclasstrib", required=True); x.add_argument("--base", type=Decimal, required=True)
        x.add_argument("--data", default=hoje())
        x.add_argument("--cbs", type=Decimal); x.add_argument("--ibs-uf", type=Decimal); x.add_argument("--ibs-mun", type=Decimal)
        if n == "simular":
            x.add_argument("--is-valor", type=Decimal, default=Decimal(0), help="Imposto Seletivo do item, se houver")
            x.add_argument("--redutor-compra-gov", type=Decimal, default=Decimal(0))
        else:
            x.add_argument("--ncm"); x.add_argument("--nbs"); x.add_argument("--quantidade", type=Decimal)
            x.add_argument("--unidade"); x.add_argument("--uf", default="SP"); x.add_argument("--municipio", type=int, default=3550308)
    x = s.add_parser("simples"); x.add_argument("--data", default=hoje())
    s.add_parser("atualizar")
    a = p.parse_args()
    if a.cmd != "atualizar":
        checar_atualizacao()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
