import os
from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.orm import Session
from models import Usuario
from schemas import UsuarioCreate, UsuarioUpdate

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_senha(senha: str) -> str:
    return pwd_context.hash(senha)

def verificar_senha(senha: str, hash_salvo: str) -> bool:
    return pwd_context.verify(senha, hash_salvo)

def criar_usuario(db: Session, usuario_dados: UsuarioCreate, clinica_id: int | None = None) -> Usuario | None:
    email_norm = usuario_dados.email.strip().lower()
    usuario_existente = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
    if usuario_existente:
        return None
    novo_usuario = Usuario(
        nome=usuario_dados.nome.strip(),
        email=email_norm,
        senha=hash_senha(usuario_dados.senha),
        papel=usuario_dados.papel or "psicologo",
        clinica_id=clinica_id,
        ativo=True
    )
    db.add(novo_usuario)
    db.commit()
    db.refresh(novo_usuario)
    return novo_usuario

def autenticar_usuario(db: Session, email: str, senha: str) -> Usuario | None:
    email_norm = (email or "").strip().lower()
    usuario = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
    if not usuario or not verificar_senha(senha, usuario.senha):
        return None
    return usuario

def atualizar_usuario(db: Session, usuario_id: int, dados: UsuarioUpdate) -> Usuario | str | None:
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        return None
    email_norm = dados.email.strip().lower()
    if email_norm != (usuario.email or "").strip().lower():
        existente = db.query(Usuario).filter(func.lower(Usuario.email) == email_norm).first()
        if existente:
            return "email_duplicado"
    usuario.nome = dados.nome.strip()
    usuario.email = email_norm
    db.commit()
    db.refresh(usuario)
    return usuario

def excluir_usuario(db: Session, usuario_id: int) -> Usuario | None:
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        return None
    db.delete(usuario)
    db.commit()
    return usuario
