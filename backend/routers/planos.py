from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from database import get_db
from models import Assinatura, Usuario
from schemas import AssinaturaCreate, AssinaturaUpdate, AssinaturaResponse
from utils.auth import get_usuario_atual
from utils.audit import registrar_audit
from utils.plan_access import (
    LIMITE_USUARIOS_BASICO,
    contar_usuarios_ativos_clinica,
    obter_plano_usuario,
    obter_recursos_plano,
    normalizar_nome_plano,
)
from utils.rbac import get_clinic_user_ids, get_clinica_id
from services.mercadopago_service import criar_preferencia_pagamento

router = APIRouter(prefix="/planos", tags=["Planos & Assinaturas"])

PLANOS_CATALOGO = [
    {
        "id": "basico",
        "nome": "Básico",
        "codigo": "plano_1",
        "subtitulo": "Plano 1 · Acesso Limitado",
        "preco": 69.00,
        "periodo": "mês",
        "acesso_ilimitado": False,
        "recursos": [
            "Até 6 pessoas com acesso ao sistema",
            "Até 50 pacientes cadastrados (acesso limitado)",
            "Agenda completa de atendimentos",
            "Prontuário com evolução e histórico",
            "Emissão de documentos e laudos em PDF",
            "Atendimento on-line integrado",
            "Backup seguro em nuvem"
        ],
        "restricoes": [
            "Máximo de 6 pessoas com acesso ao sistema",
            "Sem acesso à Correção de Testes Psicológicos",
            "Sem acesso ao Módulo Financeiro & Caixa"
        ]
    },
    {
        "id": "premium",
        "nome": "Premium",
        "codigo": "plano_2",
        "subtitulo": "Plano 2 · Acesso Ilimitado",
        "preco": 110.00,
        "periodo": "mês",
        "acesso_ilimitado": True,
        "recursos": [
            "Pessoas ilimitadas com acesso ao sistema",
            "Acesso ilimitado a todas as telas e módulos",
            "Pacientes ilimitados",
            "Correção e controle de testes psicológicos",
            "Módulo Financeiro e fluxo de caixa completo",
            "Atendimentos on-line com Jitsi Meet integrado",
            "Prontuários ilimitados com criptografia",
            "Multi-psicólogos por clínica e relatórios gerenciais",
            "Auditoria avançada de acessos e LGPD"
        ],
        "restricoes": []
    }
]


@router.get("/catalogo")
def obter_catalogo_planos():
    return PLANOS_CATALOGO


@router.get("/", response_model=list[AssinaturaResponse])
def listar_assinaturas(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    clinica_id = get_clinica_id(usuario, db)
    clinic_ids = get_clinic_user_ids(db, usuario)
    query = db.query(Assinatura).filter(Assinatura.usuario_id.in_(clinic_ids))
    if usuario.papel != "admin" and usuario.id != clinica_id:
        query = query.filter(Assinatura.usuario_id == clinica_id)
    return query.order_by(Assinatura.inicio.desc(), Assinatura.id.desc()).all()


@router.get("/atual")
def obter_plano_atual(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    clinica_id = get_clinica_id(usuario, db)
    assinatura = db.query(Assinatura).filter(
        Assinatura.usuario_id == clinica_id,
        Assinatura.status == "Ativo"
    ).order_by(Assinatura.id.desc()).first()

    if not assinatura:
        # Cria plano básico padrão (Plano 1) vinculado à clínica se não houver
        assinatura = Assinatura(
            usuario_id=clinica_id,
            plano="Básico",
            valor=69.00,
            inicio=date.today(),
            status="Ativo",
            observacoes="Plano 1 inicial (acesso limitado)"
        )
        db.add(assinatura)
        db.commit()
        db.refresh(assinatura)

    plano_norm = normalizar_nome_plano(assinatura.plano)
    plano_info = next((p for p in PLANOS_CATALOGO if p["nome"].lower() == plano_norm.lower()), PLANOS_CATALOGO[0])
    recursos = obter_recursos_plano(plano_norm)

    return {
        "assinatura": assinatura,
        "detalhes_plano": plano_info,
        "recursos": recursos,
        "usuarios_ativos": contar_usuarios_ativos_clinica(db, usuario),
        "limite_usuarios": recursos.get("limite_usuarios"),
    }


@router.post("/checkout")
async def iniciar_checkout_plano(
    plano_nome: str,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    if usuario.papel != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador da clínica pode contratar ou alterar o plano.",
        )

    plano_info = next((p for p in PLANOS_CATALOGO if p["nome"].lower() == plano_nome.lower()), None)
    if not plano_info:
        raise HTTPException(status_code=400, detail="Plano não encontrado no catálogo")

    clinica_id = get_clinica_id(usuario, db)

    # Gera link Mercado Pago
    mp_res = await criar_preferencia_pagamento(
        plano_nome=plano_info["nome"],
        valor=plano_info["preco"],
        usuario_email=usuario.email,
        usuario_nome=usuario.nome
    )
    if mp_res.get("status") == "erro":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não foi possível gerar o pagamento no Mercado Pago. Tente novamente.",
        )

    # Inativa assinaturas ativas anteriores da clínica
    anteriores = db.query(Assinatura).filter(
        Assinatura.usuario_id == clinica_id,
        Assinatura.status == "Ativo"
    ).all()
    for a in anteriores:
        a.status = "Substituído"

    nova_assinatura = Assinatura(
        usuario_id=clinica_id,
        plano=plano_info["nome"],
        valor=plano_info["preco"],
        inicio=date.today(),
        status="Ativo" if mp_res.get("status") == "simulado" else "Pendente",
        mercadopago_id=mp_res.get("id"),
        mercadopago_link=mp_res.get("init_point"),
        observacoes="Assinatura da clínica via Mercado Pago"
    )
    db.add(nova_assinatura)
    db.commit()
    db.refresh(nova_assinatura)

    registrar_audit(
        db, usuario.id, "ASSINAR_PLANO", "assinaturas", nova_assinatura.id,
        dados_novos={"plano": plano_info["nome"], "valor": plano_info["preco"]}
    )

    return {
        "assinatura_id": nova_assinatura.id,
        "plano": nova_assinatura.plano,
        "status": nova_assinatura.status,
        "checkout_url": mp_res.get("init_point"),
        "sandbox_url": mp_res.get("sandbox_init_point"),
        "mensagem": "Redirecionando para o Mercado Pago..."
    }


@router.post("/webhook")
async def webhook_mercadopago(request: Request, db: Session = Depends(get_db)):
    """Recebe notificações de pagamento do Mercado Pago."""
    try:
        corpo = await request.json()
        topic = corpo.get("type") or corpo.get("topic")
        data_id = corpo.get("data", {}).get("id") or corpo.get("id")

        if data_id:
            assinatura = db.query(Assinatura).filter(Assinatura.mercadopago_id == str(data_id)).first()
            if assinatura:
                assinatura.status = "Ativo"
                db.commit()
        return {"status": "ok"}
    except Exception:
        return {"status": "ok"}
