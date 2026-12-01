import os
from datetime import date, datetime, timedelta, timezone
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
from models import Assinatura, Configuracao, Usuario
from schemas import ClinicaRegister, UsuarioCreate, UsuarioUpdate, UsuarioResponse, UsuarioLogin
from services.usuario_service import (
    criar_usuario,
    autenticar_usuario,
    atualizar_usuario,
    excluir_usuario,
    hash_senha,
)
from utils.auth import get_usuario_atual
from utils.audit import registrar_audit
from utils.rbac import (
    get_clinic_user_ids,
    get_clinica_id,
    is_admin_principal,
    obter_telas_permitidas,
)
from utils.plan_access import (
    contar_usuarios_ativos_clinica,
    exigir_vaga_usuario_plano,
    obter_plano_usuario,
    obter_recursos_plano,
)

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY", "chave_secreta_padrao_para_desenvolvimento_trocar_em_prod")
ALGORITHM = "HS256"

router = APIRouter(prefix="/usuarios", tags=["Usuários"])


def montar_usuario_response(db: Session, usuario: Usuario, usuarios_ativos: int | None = None) -> UsuarioResponse:
    plano_nome = obter_plano_usuario(db, usuario)
    if usuarios_ativos is None:
        usuarios_ativos = contar_usuarios_ativos_clinica(db, usuario)
    return UsuarioResponse(
        id=usuario.id,
        nome=usuario.nome,
        email=usuario.email,
        papel=usuario.papel,
        clinica_id=get_clinica_id(usuario, db),
        ativo=usuario.ativo,
        is_admin_principal=is_admin_principal(usuario, db),
        plano=plano_nome,
        recursos_plano=obter_recursos_plano(plano_nome),
        usuarios_ativos_clinica=usuarios_ativos,
        telas_permitidas=obter_telas_permitidas(db, usuario, plano_nome),
    )


@router.post("/registrar-clinica", status_code=201)
def registrar_nova_clinica(
    dados: ClinicaRegister,
    db: Session = Depends(get_db),
):
    """Cria uma nova clínica isolada com seu próprio administrador e plano Básico inicial."""
    email_norm = dados.email.strip().lower()
    existente = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
    if existente:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado no sistema.")

    admin = Usuario(
        nome=dados.nome_admin.strip(),
        email=email_norm,
        senha=hash_senha(dados.senha),
        papel="admin",
        ativo=True,
    )
    db.add(admin)
    db.flush()
    admin.clinica_id = admin.id

    db.add(
        Configuracao(
            usuario_id=admin.id,
            chave="nome_clinica",
            valor=dados.nome_clinica.strip(),
        )
    )
    db.add(
        Configuracao(
            usuario_id=admin.id,
            chave="email_contato",
            valor=admin.email,
        )
    )
    db.add(
        Assinatura(
            usuario_id=admin.id,
            plano="Básico",
            valor=69.00,
            inicio=date.today(),
            status="Ativo",
            observacoes="Plano Básico inicial da clínica",
        )
    )
    db.commit()
    db.refresh(admin)

    expiracao = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode(
        {"sub": str(admin.id), "email": admin.email, "papel": admin.papel, "exp": expiracao},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    registrar_audit(
        db, admin.id, "CRIAR_CLINICA", "usuarios", admin.id,
        dados_novos={"nome_clinica": dados.nome_clinica, "email": admin.email},
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "usuario": montar_usuario_response(db, admin).model_dump(),
    }


@router.post("/", response_model=UsuarioResponse, status_code=201)
def cadastrar_usuario(
    usuario: UsuarioCreate,
    db: Session = Depends(get_db),
    usuario_atual: Usuario = Depends(get_usuario_atual),
):
    if not is_admin_principal(usuario_atual, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador principal pode cadastrar novos usuários ou psicólogos."
        )
    exigir_vaga_usuario_plano(db, usuario_atual)
    clinica_id = get_clinica_id(usuario_atual, db)
    novo_usuario = criar_usuario(db, usuario, clinica_id=clinica_id)
    if novo_usuario is None:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")
    registrar_audit(db, usuario_atual.id, "CRIAR", "usuarios", novo_usuario.id, dados_novos={"email": novo_usuario.email, "nome": novo_usuario.nome, "papel": novo_usuario.papel})
    return montar_usuario_response(db, novo_usuario)


@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    usuario = autenticar_usuario(db, form_data.username, form_data.password)
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not usuario.ativo:
        raise HTTPException(status_code=403, detail="Conta desativada")

    expiracao = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode(
        {"sub": str(usuario.id), "email": usuario.email, "papel": usuario.papel, "exp": expiracao},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    registrar_audit(db, usuario.id, "LOGIN", "usuarios", usuario.id)
    user_info = montar_usuario_response(db, usuario).model_dump()
    return {
        "access_token": token,
        "token_type": "bearer",
        "usuario": user_info,
    }


@router.get("/me", response_model=UsuarioResponse)
def obter_meu_perfil(
    usuario_atual: Usuario = Depends(get_usuario_atual),
    db: Session = Depends(get_db),
):
    return montar_usuario_response(db, usuario_atual)


@router.get("/", response_model=list[UsuarioResponse])
def listar_usuarios(
    usuario_atual: Usuario = Depends(get_usuario_atual),
    db: Session = Depends(get_db)
):
    # Admin lista apenas os usuários da sua própria clínica; usuário comum retorna apenas a si mesmo
    if usuario_atual.papel == "admin":
        clinic_ids = get_clinic_user_ids(db, usuario_atual)
        usuarios = db.query(Usuario).filter(Usuario.id.in_(clinic_ids)).all()
    else:
        usuarios = [usuario_atual]

    ativos = contar_usuarios_ativos_clinica(db, usuario_atual)
    return [montar_usuario_response(db, u, usuarios_ativos=ativos) for u in usuarios]


@router.get("/{usuario_id}", response_model=UsuarioResponse)
def obter_usuario_por_id(
    usuario_id: int,
    db: Session = Depends(get_db),
    usuario_atual: Usuario = Depends(get_usuario_atual),
):
    if usuario_atual.id != usuario_id and usuario_atual.papel != "admin":
        raise HTTPException(status_code=403, detail="Você não tem permissão para consultar outro usuário")
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if get_clinica_id(usuario, db) != get_clinica_id(usuario_atual, db):
        raise HTTPException(status_code=403, detail="Usuário pertence a outra clínica")
    return montar_usuario_response(db, usuario)


@router.put("/{usuario_id}", response_model=UsuarioResponse)
def atualizar_usuario_rota(
    usuario_id: int,
    dados: UsuarioUpdate,
    db: Session = Depends(get_db),
    usuario_atual: Usuario = Depends(get_usuario_atual),
):
    if usuario_atual.id != usuario_id and usuario_atual.papel != "admin":
        raise HTTPException(status_code=403, detail="Você não pode alterar outro usuário")

    alvo = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not alvo:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if get_clinica_id(alvo, db) != get_clinica_id(usuario_atual, db):
        raise HTTPException(status_code=403, detail="Usuário pertence a outra clínica")

    usuario = atualizar_usuario(db, usuario_id, dados)
    if usuario == "email_duplicado":
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")
    return montar_usuario_response(db, usuario)


@router.delete("/{usuario_id}")
def excluir_usuario_rota(
    usuario_id: int,
    db: Session = Depends(get_db),
    usuario_atual: Usuario = Depends(get_usuario_atual),
):
    alvo = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not alvo:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    if get_clinica_id(alvo, db) != get_clinica_id(usuario_atual, db):
        raise HTTPException(status_code=403, detail="Você não tem permissão para excluir usuários de outra clínica")

    if usuario_id == 1 or (usuario_id == usuario_atual.id and is_admin_principal(usuario_atual, db)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O administrador principal não pode ser excluído do sistema."
        )

    if usuario_atual.id != usuario_id and not is_admin_principal(usuario_atual, db):
        raise HTTPException(status_code=403, detail="Você não tem permissão para excluir usuários")

    excluir_usuario(db, usuario_id)
    return {"mensagem": "Usuário excluído com sucesso"}
