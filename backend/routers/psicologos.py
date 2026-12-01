from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
from models import Psicologo, Usuario
from schemas import PsicologoCreate, PsicologoUpdate, PsicologoResponse
from services.usuario_service import hash_senha
from utils.auth import get_usuario_atual
from utils.audit import registrar_audit, serializar_modelo
from utils.plan_access import exigir_vaga_usuario_plano
from utils.rbac import get_clinic_user_ids, get_clinica_id, is_admin_principal, verificar_acesso_tela

router = APIRouter(prefix="/psicologos", tags=["Psicólogos"])


def obter_psicologo_db(db: Session, usuario: Usuario, psicologo_id: int) -> Psicologo:
    clinic_ids = get_clinic_user_ids(db, usuario)
    query = db.query(Psicologo).filter(
        Psicologo.id == psicologo_id,
        Psicologo.usuario_id.in_(clinic_ids),
    )
    psico = query.first()
    if not psico:
        raise HTTPException(status_code=404, detail="Psicólogo não encontrado")
    return psico


@router.get("/", response_model=list[PsicologoResponse])
def listar_psicologos(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    verificar_acesso_tela(db, usuario, "psicologos", "agenda", "prontuarios", "documentos", "testes", "financeiro")
    clinic_ids = get_clinic_user_ids(db, usuario)
    query = db.query(Psicologo).filter(Psicologo.usuario_id.in_(clinic_ids))
    return query.order_by(Psicologo.nome).all()


@router.post("/", response_model=PsicologoResponse, status_code=status.HTTP_201_CREATED)
def cadastrar_psicologo(
    dados: PsicologoCreate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    if not is_admin_principal(usuario, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador principal pode cadastrar novos psicólogos."
        )

    clinica_id = get_clinica_id(usuario, db)
    clinic_ids = get_clinic_user_ids(db, usuario)
    psico_usuario_id = usuario.id
    dados_dict = dados.model_dump()
    dados_dict.pop("senha", None)

    crp_norm = (dados.crp or "").strip()
    if crp_norm:
        crp_duplicado = (
            db.query(Psicologo)
            .filter(Psicologo.usuario_id.in_(clinic_ids), func.lower(Psicologo.crp) == crp_norm.lower())
            .first()
        )
        if crp_duplicado:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe um psicólogo cadastrado com este CRP na sua clínica.",
            )

    if dados.email:
        email_norm = dados.email.strip().lower()
        dados_dict["email"] = email_norm
        email_duplicado = (
            db.query(Psicologo)
            .filter(Psicologo.usuario_id.in_(clinic_ids), func.lower(Psicologo.email) == email_norm)
            .first()
        )
        if email_duplicado:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe um psicólogo cadastrado com este e-mail na sua clínica.",
            )
        usuario_existente = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
        if usuario_existente:
            if get_clinica_id(usuario_existente, db) != clinica_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Este e-mail já está vinculado a outra clínica.",
                )
            if not usuario_existente.ativo:
                exigir_vaga_usuario_plano(db, usuario)
                usuario_existente.ativo = True
                usuario_existente.nome = dados.nome.strip()
                if dados.senha and len(dados.senha.strip()) >= 6:
                    usuario_existente.senha = hash_senha(dados.senha)
                db.commit()
            psico_usuario_id = usuario_existente.id
        else:
            exigir_vaga_usuario_plano(db, usuario)
            senha_inicial = dados.senha if (dados.senha and len(dados.senha.strip()) >= 6) else "Psi@123456"
            novo_usuario = Usuario(
                nome=dados.nome.strip(),
                email=email_norm,
                senha=hash_senha(senha_inicial),
                papel="psicologo",
                clinica_id=clinica_id,
                ativo=True
            )
            db.add(novo_usuario)
            db.commit()
            db.refresh(novo_usuario)
            psico_usuario_id = novo_usuario.id
            registrar_audit(
                db, usuario.id, "CRIAR", "usuarios", novo_usuario.id,
                dados_novos={"email": novo_usuario.email, "nome": novo_usuario.nome, "papel": "psicologo"}
            )

    psico = Psicologo(usuario_id=psico_usuario_id, **dados_dict)
    db.add(psico)
    db.commit()
    db.refresh(psico)

    registrar_audit(db, usuario.id, "CRIAR", "psicologos", psico.id, dados_novos=dados_dict)
    return psico


@router.get("/{psicologo_id}", response_model=PsicologoResponse)
def obter_psicologo(
    psicologo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    verificar_acesso_tela(db, usuario, "psicologos", "agenda", "prontuarios", "documentos", "testes", "financeiro")
    return obter_psicologo_db(db, usuario, psicologo_id)


@router.put("/{psicologo_id}", response_model=PsicologoResponse)
def atualizar_psicologo(
    psicologo_id: int,
    dados: PsicologoUpdate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    if not is_admin_principal(usuario, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador principal pode alterar o cadastro de outros psicólogos."
        )

    psico = obter_psicologo_db(db, usuario, psicologo_id)
    dados_antigos = serializar_modelo(psico)
    clinica_id = get_clinica_id(usuario, db)
    atualizacoes = dados.model_dump(exclude_unset=True)

    if atualizacoes.get("email"):
        email_norm = atualizacoes["email"].strip().lower()
        atualizacoes["email"] = email_norm
        outro_usuario = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
        if outro_usuario and get_clinica_id(outro_usuario, db) != clinica_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este e-mail já está vinculado a outra clínica.",
            )

    novo_status = atualizacoes.get("status")
    usuario_vinculado = db.query(Usuario).filter(Usuario.id == psico.usuario_id).first()
    if usuario_vinculado and usuario_vinculado.id != clinica_id and usuario_vinculado.papel != "admin":
        if novo_status == "Inativo" and usuario_vinculado.ativo:
            usuario_vinculado.ativo = False
        elif novo_status == "Ativo" and not usuario_vinculado.ativo:
            exigir_vaga_usuario_plano(db, usuario)
            usuario_vinculado.ativo = True

    for campo, valor in atualizacoes.items():
        setattr(psico, campo, valor)

    db.commit()
    db.refresh(psico)

    registrar_audit(
        db, usuario.id, "ATUALIZAR", "psicologos", psico.id,
        dados_anteriores=dados_antigos,
        dados_novos=dados.model_dump()
    )
    return psico


@router.delete("/{psicologo_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir_psicologo(
    psicologo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    if not is_admin_principal(usuario, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o administrador principal pode excluir psicólogos."
        )

    psico = obter_psicologo_db(db, usuario, psicologo_id)
    dados_antigos = serializar_modelo(psico)
    clinica_id = get_clinica_id(usuario, db)
    linked_user_id = psico.usuario_id

    db.delete(psico)
    db.flush()

    if linked_user_id and linked_user_id != clinica_id:
        outros_perfis = (
            db.query(Psicologo)
            .filter(Psicologo.usuario_id == linked_user_id)
            .count()
        )
        if outros_perfis == 0:
            linked_user = db.query(Usuario).filter(Usuario.id == linked_user_id).first()
            if linked_user and linked_user.papel != "admin":
                linked_user.ativo = False

    db.commit()

    registrar_audit(db, usuario.id, "EXCLUIR", "psicologos", psicologo_id, dados_anteriores=dados_antigos)
    return None
