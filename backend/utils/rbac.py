"""
RBAC — Controle de acesso baseado em papéis.
Papéis: admin, psicologo, secretaria
"""

import json
import os
from functools import wraps
from fastapi import HTTPException, status

ADMIN_PRINCIPAL_EMAIL = os.getenv("ADMIN_EMAIL", "admin@clinicapsico.com.br")
CHAVE_TELAS_PERMITIDAS = "telas_permitidas"

CATALOGO_TELAS = [
    {"id": "dashboard", "label": "Dashboard (Visão Geral)", "categoria": "Visão Geral", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "landing", "label": "Página Inicial (Site)", "categoria": "Visão Geral", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "relatorios", "label": "Relatórios & Métricas", "categoria": "Visão Geral", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "pacientes", "label": "Pacientes", "categoria": "Gestão Clínica", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "agenda", "label": "Agenda & Calendário", "categoria": "Gestão Clínica", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "online", "label": "Atendimentos On-line", "categoria": "Gestão Clínica", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "psicologos", "label": "Psicólogos", "categoria": "Gestão Clínica", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "prontuarios", "label": "Prontuários", "categoria": "Gestão Clínica", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "documentos", "label": "Documentos e Laudos", "categoria": "Recursos & Instrumentos", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "testes", "label": "Correção de Testes", "categoria": "Recursos & Instrumentos", "sempre_ativo": False, "requer_plano_2": True},
    {"id": "financeiro", "label": "Financeiro & Caixa", "categoria": "Recursos & Instrumentos", "sempre_ativo": False, "requer_plano_2": True},
    {"id": "planos", "label": "Planos & Pagamentos", "categoria": "Conta & Conformidade", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "auditoria", "label": "Auditoria & LGPD", "categoria": "Conta & Conformidade", "sempre_ativo": False, "requer_plano_2": False},
    {"id": "configuracoes", "label": "Configurações", "categoria": "Conta & Conformidade", "sempre_ativo": False, "requer_plano_2": False},
]

TODAS_TELAS = [t["id"] for t in CATALOGO_TELAS]
TELAS_PLANO_BASICO = [t["id"] for t in CATALOGO_TELAS if not t["requer_plano_2"]]
TELAS_EXCLUSIVAS_PREMIUM = {t["id"] for t in CATALOGO_TELAS if t["requer_plano_2"]}


def get_clinica_id(usuario, db=None) -> int:
    """Retorna o ID da clínica à qual o usuário pertence (ID do admin dono da clínica)."""
    if not usuario:
        return 0
    clinica_id = getattr(usuario, "clinica_id", None)
    if clinica_id:
        return int(clinica_id)
    if getattr(usuario, "papel", None) == "admin":
        return int(usuario.id)
    if db is not None:
        from models import Usuario
        admins = db.query(Usuario).filter(Usuario.papel == "admin").order_by(Usuario.id.asc()).limit(2).all()
        if len(admins) == 1:
            return int(admins[0].clinica_id or admins[0].id)
    return int(usuario.id)


def get_clinic_user_ids(db, usuario) -> list[int]:
    """Retorna todos os IDs de usuários pertencentes exclusivamente à mesma clínica."""
    from sqlalchemy import or_
    from models import Usuario

    cid = get_clinica_id(usuario, db)
    rows = (
        db.query(Usuario.id)
        .filter(or_(Usuario.clinica_id == cid, Usuario.id == cid))
        .all()
    )
    ids = {r[0] for r in rows}
    ids.add(usuario.id)
    return list(ids)


def filtrar_por_escopo_clinica(query, model, db, usuario):
    """Restringe consultas: admin vê apenas dados da própria clínica; demais usuários veem os seus."""
    if getattr(usuario, "papel", None) == "admin":
        return query.filter(model.usuario_id.in_(get_clinic_user_ids(db, usuario)))
    return query.filter(model.usuario_id == usuario.id)


def validar_vinculos_clinica(db, usuario, paciente_id: int | None = None, psicologo_id: int | None = None) -> None:
    """Garante que paciente_id e psicologo_id referenciados pertencem à mesma clínica."""
    from models import Paciente, Psicologo

    clinic_ids = get_clinic_user_ids(db, usuario)
    if paciente_id is not None:
        paciente = (
            db.query(Paciente)
            .filter(Paciente.id == paciente_id, Paciente.usuario_id.in_(clinic_ids))
            .first()
        )
        if not paciente:
            raise HTTPException(status_code=404, detail="Paciente não encontrado na sua clínica")

    if psicologo_id is not None:
        psico = (
            db.query(Psicologo)
            .filter(Psicologo.id == psicologo_id, Psicologo.usuario_id.in_(clinic_ids))
            .first()
        )
        if not psico:
            raise HTTPException(status_code=404, detail="Psicólogo não encontrado na sua clínica")


def obter_telas_permitidas(db, usuario, plano_nome: str | None = None) -> list[str]:
    """
    Retorna a lista de telas autorizadas para o usuário dentro dos limites do plano da clínica.
    No Plano Básico, ninguém da clínica (nem o administrador) tem acesso a Financeiro ou Correção de Testes.
    """
    if plano_nome is None and db is not None and usuario is not None:
        from utils.plan_access import obter_plano_usuario
        plano_nome = obter_plano_usuario(db, usuario)

    is_premium = (plano_nome or "").strip().lower() == "premium"
    permitidas_pelo_plano = list(TODAS_TELAS if is_premium else TELAS_PLANO_BASICO)

    if not usuario or getattr(usuario, "papel", None) == "admin":
        return permitidas_pelo_plano

    if db is None:
        return permitidas_pelo_plano

    from models import Configuracao
    conf = (
        db.query(Configuracao)
        .filter(
            Configuracao.usuario_id == usuario.id,
            Configuracao.chave == CHAVE_TELAS_PERMITIDAS,
        )
        .first()
    )
    if not conf or not conf.valor:
        return permitidas_pelo_plano

    try:
        telas = json.loads(conf.valor)
        if isinstance(telas, list):
            filtradas = [t for t in telas if t in permitidas_pelo_plano]
            return filtradas
    except Exception:
        pass

    return permitidas_pelo_plano


def verificar_acesso_tela(db, usuario, *telas_aceitas: str) -> None:
    """Garante que o usuário possui autorização do administrador para acessar ao menos uma das telas."""
    if getattr(usuario, "papel", None) == "admin":
        return
    permitidas = obter_telas_permitidas(db, usuario)
    if not any(tela in permitidas for tela in telas_aceitas):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso a este módulo não autorizado pelo administrador da clínica.",
        )


def dependencia_tela(*telas_aceitas: str):
    """Dependency FastAPI para exigir autorização de pelo menos uma das telas informadas."""
    from fastapi import Depends
    from database import get_db
    from utils.auth import get_usuario_atual

    def _guard(db=Depends(get_db), usuario=Depends(get_usuario_atual)):
        verificar_acesso_tela(db, usuario, *telas_aceitas)
        return usuario

    return _guard


def is_admin_principal(usuario, db=None) -> bool:
    """
    Verifica se o usuário é o Administrador Principal da sua clínica.
    Cada clínica possui seu próprio administrador principal responsável pelos psicólogos dela.
    """
    if not usuario or getattr(usuario, "papel", None) != "admin":
        return False

    clinica_id = getattr(usuario, "clinica_id", None)
    user_id = getattr(usuario, "id", None)
    if clinica_id is not None and user_id is not None and clinica_id == user_id:
        return True

    admin_email = os.getenv("ADMIN_EMAIL", ADMIN_PRINCIPAL_EMAIL).strip().lower()
    user_email = (getattr(usuario, "email", "") or "").strip().lower()

    if user_id == 1 or (user_email and user_email == admin_email):
        return True

    if clinica_id is None:
        return True

    return False


def exigir_admin_principal(usuario, db=None):
    """Dependency / guard: lança 403 se não for o administrador principal."""
    if not is_admin_principal(usuario, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador principal pode cadastrar novos psicólogos."
        )
    return usuario


def exigir_papel(*papeis_permitidos: str):
    """
    Dependency factory: verifica se o usuário tem um dos papéis permitidos.

    Uso:
        @router.get("/...", dependencies=[Depends(exigir_papel("admin"))])
        def rota_admin(...): ...

    Ou como guard no corpo:
        verificar_papel(usuario, "admin", "psicologo")
    """
    def guard(usuario):
        if usuario.papel not in papeis_permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso restrito. Papel necessário: {', '.join(papeis_permitidos)}",
            )
        return usuario
    return guard


def verificar_papel(usuario, *papeis_permitidos: str):
    """Verificação inline de papel — lança 403 se não autorizado."""
    if usuario.papel not in papeis_permitidos:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Acesso restrito. Papel necessário: {', '.join(papeis_permitidos)}",
        )


def verificar_proprietario(usuario, recurso, campo="usuario_id"):
    """Verifica se o recurso pertence ao usuário autenticado."""
    owner_id = getattr(recurso, campo, None)
    if owner_id is None or owner_id != usuario.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para acessar este recurso.",
        )
