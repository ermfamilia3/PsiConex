"""
Controle de acesso por Plano de Assinatura.
- Plano 1 (Básico): acesso limitado (até 50 pacientes, sem Correção de Testes e sem Financeiro).
- Plano 2 (Premium): acesso ilimitado a todos os módulos.
"""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import Assinatura, Usuario
from utils.auth import get_usuario_atual
from utils.rbac import get_clinic_user_ids, get_clinica_id, verificar_acesso_tela

PLANO_BASICO = "Básico"
PLANO_PREMIUM = "Premium"
LIMITE_PACIENTES_BASICO = 50
LIMITE_USUARIOS_BASICO = 6


def normalizar_nome_plano(nome: str | None) -> str:
    valor = (nome or "").strip().lower()
    if valor in ("premium", "plano 2", "plano_2", "plano2", "ilimitado"):
        return PLANO_PREMIUM
    return PLANO_BASICO


def obter_plano_usuario(db: Session, usuario: Usuario) -> str:
    """
    Retorna o plano ativo da clínica do usuário ('Básico' = Plano 1, 'Premium' = Plano 2).
    Todos os usuários da mesma clínica compartilham o plano contratado pela clínica.
    """
    clinica_id = get_clinica_id(usuario, db)
    assinatura = (
        db.query(Assinatura)
        .filter(Assinatura.usuario_id == clinica_id, Assinatura.status == "Ativo")
        .order_by(Assinatura.id.desc())
        .first()
    )

    if not assinatura and usuario.id != clinica_id:
        assinatura = (
            db.query(Assinatura)
            .filter(Assinatura.usuario_id == usuario.id, Assinatura.status == "Ativo")
            .order_by(Assinatura.id.desc())
            .first()
        )

    if not assinatura:
        return PLANO_BASICO

    return normalizar_nome_plano(assinatura.plano)


def obter_recursos_plano(plano_nome: str) -> dict:
    plano = normalizar_nome_plano(plano_nome)
    if plano == PLANO_PREMIUM:
        return {
            "plano": PLANO_PREMIUM,
            "codigo": "plano_2",
            "rotulo": "Plano 2 · Acesso Ilimitado",
            "acesso_ilimitado": True,
            "limite_pacientes": None,
            "limite_usuarios": None,
            "permite_testes": True,
            "permite_financeiro": True,
        }
    return {
        "plano": PLANO_BASICO,
        "codigo": "plano_1",
        "rotulo": "Plano 1 · Acesso Limitado",
        "acesso_ilimitado": False,
        "limite_pacientes": LIMITE_PACIENTES_BASICO,
        "limite_usuarios": LIMITE_USUARIOS_BASICO,
        "permite_testes": False,
        "permite_financeiro": False,
    }


def contar_usuarios_ativos_clinica(db: Session, usuario: Usuario) -> int:
    """Conta quantas pessoas têm acesso ativo ao sistema na clínica do usuário."""
    clinic_ids = get_clinic_user_ids(db, usuario)
    return (
        db.query(Usuario)
        .filter(Usuario.id.in_(clinic_ids), Usuario.ativo == True)
        .count()
    )


def exigir_vaga_usuario_plano(db: Session, usuario: Usuario) -> None:
    """Bloqueia inclusão de mais de 6 pessoas com acesso ao sistema no Plano 1 (Básico)."""
    if obter_plano_usuario(db, usuario) == PLANO_PREMIUM:
        return
    total_ativos = contar_usuarios_ativos_clinica(db, usuario)
    if total_ativos >= LIMITE_USUARIOS_BASICO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Limite de {LIMITE_USUARIOS_BASICO} pessoas com acesso ao sistema atingido no Plano 1 (Básico). "
                "Faça o upgrade para o Plano 2 (Premium — Acesso Ilimitado) para adicionar mais pessoas."
            ),
        )


def exigir_plano_premium(db: Session, usuario: Usuario, recurso_nome: str) -> None:
    """Bloqueia recursos exclusivos do Plano 2 (Premium) para usuários no Plano 1 (Básico)."""
    plano_atual = obter_plano_usuario(db, usuario)
    if plano_atual != PLANO_PREMIUM:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Acesso bloqueado no Plano 1 (Básico): '{recurso_nome}' é exclusivo do "
                "Plano 2 (Premium — Acesso Ilimitado). Faça o upgrade em Planos & Pagamentos."
            ),
        )


def dependencia_modulo_premium(tela_id: str, recurso_nome: str):
    """Exige assinatura ativa no Plano 2 (Premium) e autorização do administrador para a tela."""
    def _guard(
        db: Session = Depends(get_db),
        usuario: Usuario = Depends(get_usuario_atual),
    ):
        exigir_plano_premium(db, usuario, recurso_nome)
        verificar_acesso_tela(db, usuario, tela_id)
        return usuario

    return _guard
