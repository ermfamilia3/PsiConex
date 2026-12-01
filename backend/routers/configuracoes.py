import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import Configuracao, Usuario
from schemas import ConfiguracaoCreate, ConfiguracaoResponse, PermissaoTelasUpdate
from utils.auth import get_usuario_atual
from utils.audit import registrar_audit
from utils.plan_access import (
    PLANO_PREMIUM,
    contar_usuarios_ativos_clinica,
    obter_plano_usuario,
    obter_recursos_plano,
)
from utils.rbac import (
    CATALOGO_TELAS,
    CHAVE_TELAS_PERMITIDAS,
    TELAS_EXCLUSIVAS_PREMIUM,
    TODAS_TELAS,
    get_clinic_user_ids,
    get_clinica_id,
    obter_telas_permitidas,
    verificar_acesso_tela,
)

router = APIRouter(prefix="/configuracoes", tags=["Configurações"])

TEMAS_VALIDOS = {"azul", "verde", "lavanda", "terracota", "petroleo", "grafite"}
FONTES_VALIDAS = {"normal", "grande", "extra"}
MODOS_VALIDOS = {"claro", "escuro"}


def _obter_config_clinica(db: Session, chave: str, padrao: str, clinica_id: int | None = None) -> str:
    if clinica_id is not None:
        conf = (
            db.query(Configuracao)
            .filter(Configuracao.usuario_id == clinica_id, Configuracao.chave == chave)
            .first()
        )
        if conf and conf.valor:
            return conf.valor
        return padrao

    admin = db.query(Usuario).filter(Usuario.papel == "admin").order_by(Usuario.id.asc()).first()
    if admin:
        conf = (
            db.query(Configuracao)
            .filter(Configuracao.usuario_id == admin.id, Configuracao.chave == chave)
            .first()
        )
        if conf and conf.valor:
            return conf.valor
    conf_any = db.query(Configuracao).filter(Configuracao.chave == chave).order_by(Configuracao.id.asc()).first()
    if conf_any and conf_any.valor:
        return conf_any.valor
    return padrao


@router.get("/aparencia")
def obter_aparencia_publica(db: Session = Depends(get_db)):
    """Retorna o tema de cores, tamanho de fonte e modo claro/escuro padrão da plataforma pública."""
    tema = _obter_config_clinica(db, "tema_cor", "azul")
    fonte = _obter_config_clinica(db, "tamanho_fonte", "grande")
    modo = _obter_config_clinica(db, "modo_cor", "claro")
    return {
        "tema_cor": tema if tema in TEMAS_VALIDOS else "azul",
        "tamanho_fonte": fonte if fonte in FONTES_VALIDAS else "grande",
        "modo_cor": modo if modo in MODOS_VALIDOS else "claro",
    }


@router.get("/")
def obter_todas_configuracoes(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    clinica_id = get_clinica_id(usuario, db)
    configs_clinica = db.query(Configuracao).filter(Configuracao.usuario_id == clinica_id).all()
    resultado = {c.chave: c.valor for c in configs_clinica if c.chave != CHAVE_TELAS_PERMITIDAS}
    if usuario.id != clinica_id:
        configs_user = db.query(Configuracao).filter(Configuracao.usuario_id == usuario.id).all()
        for c in configs_user:
            if c.chave != CHAVE_TELAS_PERMITIDAS and c.valor is not None:
                resultado[c.chave] = c.valor

    if "nome_clinica" not in resultado:
        resultado["nome_clinica"] = "Minha Clínica PSICO"
    if "email_contato" not in resultado:
        resultado["email_contato"] = usuario.email
    if "modalidade_padrao" not in resultado:
        resultado["modalidade_padrao"] = "Híbrido"
    if "tema_cor" not in resultado or resultado["tema_cor"] not in TEMAS_VALIDOS:
        resultado["tema_cor"] = "azul"
    if "tamanho_fonte" not in resultado or resultado["tamanho_fonte"] not in FONTES_VALIDAS:
        resultado["tamanho_fonte"] = "grande"
    if "modo_cor" not in resultado or resultado["modo_cor"] not in MODOS_VALIDOS:
        resultado["modo_cor"] = "claro"
    return resultado


@router.post("/")
def salvar_configuracoes(
    dados: dict[str, str | None],
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    verificar_acesso_tela(db, usuario, "configuracoes")
    destino_id = get_clinica_id(usuario, db) if usuario.papel == "admin" else usuario.id

    for chave, valor in dados.items():
        if chave == CHAVE_TELAS_PERMITIDAS:
            continue
        if chave == "tema_cor" and valor not in TEMAS_VALIDOS:
            valor = "azul"
        if chave == "tamanho_fonte" and valor not in FONTES_VALIDAS:
            valor = "grande"
        if chave == "modo_cor" and valor not in MODOS_VALIDOS:
            valor = "claro"
        conf = db.query(Configuracao).filter(
            Configuracao.usuario_id == destino_id,
            Configuracao.chave == chave
        ).first()
        if conf:
            conf.valor = valor
        else:
            conf = Configuracao(usuario_id=destino_id, chave=chave, valor=valor)
            db.add(conf)

    db.commit()
    registrar_audit(db, usuario.id, "ATUALIZAR", "configuracoes")
    return {"mensagem": "Configurações salvas com sucesso!"}


@router.get("/permissoes-telas")
def listar_permissoes_telas(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Lista apenas os psicólogos da mesma clínica e as telas disponíveis no plano atual da clínica."""
    if usuario.papel != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas administradores podem gerenciar permissões de telas.",
        )

    clinic_ids = get_clinic_user_ids(db, usuario)
    plano_clinica = obter_plano_usuario(db, usuario)
    recursos_plano = obter_recursos_plano(plano_clinica)
    is_premium = plano_clinica == PLANO_PREMIUM

    profissionais = (
        db.query(Usuario)
        .filter(Usuario.id.in_(clinic_ids), Usuario.papel != "admin")
        .order_by(Usuario.nome.asc())
        .all()
    )
    return {
        "plano_clinica": plano_clinica,
        "acesso_ilimitado": is_premium,
        "usuarios_ativos": contar_usuarios_ativos_clinica(db, usuario),
        "limite_usuarios": recursos_plano.get("limite_usuarios"),
        "catalogo_telas": [
            {
                **t,
                "disponivel_no_plano": (not t["requer_plano_2"]) or is_premium,
            }
            for t in CATALOGO_TELAS
        ],
        "usuarios": [
            {
                "id": u.id,
                "nome": u.nome,
                "email": u.email,
                "papel": u.papel,
                "ativo": u.ativo,
                "telas_permitidas": obter_telas_permitidas(db, u, plano_clinica),
            }
            for u in profissionais
        ],
    }


@router.put("/permissoes-telas/{usuario_id}")
def atualizar_permissoes_telas(
    usuario_id: int,
    dados: PermissaoTelasUpdate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Permite ao administrador autorizar telas do plano atual da sua clínica para um psicólogo da mesma clínica."""
    if usuario.papel != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas administradores podem alterar permissões de telas.",
        )

    alvo = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not alvo:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if get_clinica_id(alvo, db) != get_clinica_id(usuario, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para gerenciar profissionais de outra clínica.",
        )
    if alvo.papel == "admin":
        raise HTTPException(status_code=400, detail="Administradores seguem diretamente os módulos do plano da clínica.")

    plano_clinica = obter_plano_usuario(db, usuario)
    if plano_clinica != PLANO_PREMIUM:
        bloqueadas = [t for t in dados.telas_permitidas if t in TELAS_EXCLUSIVAS_PREMIUM]
        if bloqueadas:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "No Plano Básico não é permitido autorizar as telas Financeiro ou Correção de Testes. "
                    "Atualize o plano da clínica para o Premium."
                ),
            )

    telas_desconhecidas = [t for t in dados.telas_permitidas if t not in TODAS_TELAS]
    if telas_desconhecidas:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tela(s) inválida(s): {', '.join(telas_desconhecidas)}",
        )

    telas_limpas = []
    for t in dados.telas_permitidas:
        if t in TODAS_TELAS and t not in telas_limpas:
            if plano_clinica != PLANO_PREMIUM and t in TELAS_EXCLUSIVAS_PREMIUM:
                continue
            telas_limpas.append(t)

    if not telas_limpas:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecione pelo menos uma tela autorizada para o profissional.",
        )

    valor_json = json.dumps(telas_limpas)
    conf = db.query(Configuracao).filter(
        Configuracao.usuario_id == alvo.id,
        Configuracao.chave == CHAVE_TELAS_PERMITIDAS,
    ).first()
    if conf:
        conf.valor = valor_json
    else:
        conf = Configuracao(
            usuario_id=alvo.id,
            chave=CHAVE_TELAS_PERMITIDAS,
            valor=valor_json,
        )
        db.add(conf)

    db.commit()
    registrar_audit(
        db,
        usuario.id,
        "ATUALIZAR_PERMISSOES",
        "configuracoes",
        alvo.id,
        dados_novos={"usuario_id": alvo.id, "telas_permitidas": telas_limpas},
    )
    return {
        "usuario_id": alvo.id,
        "telas_permitidas": telas_limpas,
        "mensagem": f"Permissões de {alvo.nome} atualizadas com sucesso!",
    }
