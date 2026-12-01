from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import AuditLog, Usuario
from schemas import AuditLogResponse
from utils.auth import get_usuario_atual
from utils.rbac import dependencia_tela, get_clinic_user_ids

router = APIRouter(
    prefix="/auditoria",
    tags=["Auditoria & LGPD"],
    dependencies=[Depends(dependencia_tela("auditoria"))],
)


@router.get("/", response_model=list[AuditLogResponse])
def listar_logs_auditoria(
    tabela: str | None = None,
    acao: str | None = None,
    limite: int = 100,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    query = db.query(AuditLog)
    if usuario.papel == "admin":
        clinic_ids = get_clinic_user_ids(db, usuario)
        query = query.filter(AuditLog.usuario_id.in_(clinic_ids))
    else:
        query = query.filter(AuditLog.usuario_id == usuario.id)

    if tabela:
        query = query.filter(AuditLog.tabela == tabela)
    if acao:
        query = query.filter(AuditLog.acao == acao)

    return query.order_by(AuditLog.timestamp.desc()).limit(limite).all()
