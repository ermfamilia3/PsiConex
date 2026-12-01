import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from models import Usuario
from services.usuario_service import hash_senha

# SQLite em memória para testes unitários rápidos e isolados
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine_test = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_test)

Base.metadata.create_all(bind=engine_test)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(scope="module")
def token_admin_principal():
    # Cria usuário Administrador Principal de teste no banco em memória
    db = TestingSessionLocal()
    admin = Usuario(
        id=1,
        nome="Administrador Clínica Principal",
        email="admin@clinicapsico.com.br",
        senha=hash_senha("Admin@123"),
        papel="admin",
        clinica_id=1,
        ativo=True,
    )
    db.add(admin)
    db.commit()
    db.close()

    # Faz login do Admin
    resp = client.post(
        "/usuarios/login",
        data={"username": "admin@clinicapsico.com.br", "password": "Admin@123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def token_auth():
    # Cria usuário psicólogo de teste no banco em memória
    db = TestingSessionLocal()
    user = Usuario(
        id=2,
        nome="Dra. Roberta Psicóloga",
        email="roberta@clinicapsico.com.br",
        senha=hash_senha("SenhaForte123"),
        papel="psicologo",
        clinica_id=1,
        ativo=True,
    )
    db.add(user)
    db.commit()
    db.close()

    # Faz login
    resp = client.post(
        "/usuarios/login",
        data={"username": "roberta@clinicapsico.com.br", "password": "SenhaForte123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_cadastrar_paciente(token_auth):
    dados = {
        "nome": "Carlos Drummond",
        "cpf": "123.456.789-00",
        "email": "carlos@example.com",
        "telefone": "(11) 98765-4321",
        "modalidade": "On-line",
        "status": "Ativo",
        "consentimento_lgpd": True,
    }
    response = client.post("/pacientes/", json=dados, headers=token_auth)
    assert response.status_code == 201
    res_data = response.json()
    assert res_data["nome"] == "Carlos Drummond"
    assert res_data["consentimento_lgpd"] is True


def test_listar_pacientes(token_auth):
    response = client.get("/pacientes/", headers=token_auth)
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_psicologo_nao_pode_criar_outro_psicologo(token_auth):
    dados = {
        "nome": "Dra. Juliana Psicóloga",
        "crp": "06/999888",
        "especialidade": "Psicanálise",
        "email": "juliana@clinica.com",
        "status": "Ativo"
    }
    # Tenta cadastrar psicólogo com usuário comum/psicólogo
    response = client.post("/psicologos/", json=dados, headers=token_auth)
    assert response.status_code == 403
    assert "Apenas o administrador principal pode cadastrar novos psicólogos" in response.json()["detail"]


def test_admin_principal_pode_criar_psicologo(token_admin_principal):
    dados = {
        "nome": "Dra. Roberta Silva",
        "crp": "06/123456",
        "especialidade": "Terapia Cognitivo-Comportamental",
        "email": "roberta_profissional@clinica.com",
        "status": "Ativo"
    }
    # Cadastra psicólogo com o token do administrador principal
    response = client.post("/psicologos/", json=dados, headers=token_admin_principal)
    assert response.status_code == 201
    assert response.json()["crp"] == "06/123456"


def test_agendamento_online_jitsi(token_auth):
    # Pega paciente criado
    pats = client.get("/pacientes/", headers=token_auth).json()
    paciente_id = pats[0]["id"]

    dados = {
        "paciente_id": paciente_id,
        "data": "2026-11-20",
        "hora_inicio": "14:00",
        "hora_fim": "14:50",
        "modalidade": "On-line",
        "status": "Confirmado"
    }
    response = client.post("/agenda/", json=dados, headers=token_auth)
    assert response.status_code == 201
    ag = response.json()
    assert ag["modalidade"] == "On-line"
    assert "meet.jit.si" in ag["link_sala"]  # Verifica geração automática do Jitsi Meet


def test_prontuario_com_criptografia(token_auth):
    pats = client.get("/pacientes/", headers=token_auth).json()
    paciente_id = pats[0]["id"]

    dados = {
        "paciente_id": paciente_id,
        "data": "2026-11-20",
        "tipo": "Evolução de sessão",
        "evolucao": "Paciente relatou melhora nos sintomas de ansiedade e adesão às técnicas.",
        "conduta": "Manter exercícios de respiração diafragmática."
    }
    response = client.post("/prontuarios/", json=dados, headers=token_auth)
    assert response.status_code == 201
    pr = response.json()
    assert pr["evolucao"] == "Paciente relatou melhora nos sintomas de ansiedade e adesão às técnicas."


def test_plano_1_bloqueia_financeiro_e_testes(token_admin_principal, token_auth):
    # Por padrão a clínica inicia no Plano 1 (Básico - acesso limitado): nem admin nem psicólogo acessam
    for headers in (token_admin_principal, token_auth):
        resp_fin = client.get("/financeiro/fluxo-caixa", headers=headers)
        assert resp_fin.status_code == 403
        assert "Plano 1" in resp_fin.json()["detail"]

        resp_testes = client.get("/testes/", headers=headers)
        assert resp_testes.status_code == 403
        assert "Plano 1" in resp_testes.json()["detail"]


def test_emissao_documento_e_pdf(token_auth):
    pats = client.get("/pacientes/", headers=token_auth).json()
    paciente_id = pats[0]["id"]

    dados = {
        "paciente_id": paciente_id,
        "tipo": "Declaração",
        "titulo": "Declaração de Comparecimento",
        "conteudo": "Declaro para os devidos fins que o paciente compareceu à sessão no dia de hoje.",
        "data": "2026-11-20",
        "status": "Finalizado"
    }
    resp = client.post("/documentos/", json=dados, headers=token_auth)
    assert resp.status_code == 201
    doc_id = resp.json()["id"]

    pdf_resp = client.get(f"/documentos/{doc_id}/pdf", headers=token_auth)
    assert pdf_resp.status_code == 200
    assert "pdf" in pdf_resp.headers.get("content-type", "")


def test_planos_e_checkout_mercadopago(token_admin_principal, token_auth):
    cat = client.get("/planos/catalogo")
    assert cat.status_code == 200
    assert len(cat.json()) == 2

    # Psicólogo comum não pode alterar o plano da clínica
    chk_negado = client.post("/planos/checkout?plano_nome=Premium", headers=token_auth)
    assert chk_negado.status_code == 403

    # Administrador da clínica contrata o Plano Premium
    chk = client.post("/planos/checkout?plano_nome=Premium", headers=token_admin_principal)
    assert chk.status_code == 200
    assert chk.json()["plano"] == "Premium"
    assert "checkout_url" in chk.json()


def test_plano_2_libera_financeiro_e_testes(token_auth):
    # Após contratar o Plano 2 (Premium - ilimitado), financeiro e testes ficam liberados
    dados = {
        "descricao": "Consulta de psicoterapia individual",
        "tipo": "Receita",
        "categoria": "Atendimento",
        "valor": 180.00,
        "data": "2026-11-20",
        "status": "Recebido"
    }
    resp_create = client.post("/financeiro/", json=dados, headers=token_auth)
    assert resp_create.status_code == 201

    fluxo = client.get("/financeiro/fluxo-caixa", headers=token_auth)
    assert fluxo.status_code == 200
    assert fluxo.json()["total_receitas"] >= 180.00

    resp_testes = client.get("/testes/", headers=token_auth)
    assert resp_testes.status_code == 200


def test_permissoes_telas_psicologo_pelo_admin(token_admin_principal, token_auth):
    perms = client.get("/configuracoes/permissoes-telas", headers=token_admin_principal)
    assert perms.status_code == 200
    usuarios = perms.json()["usuarios"]
    psicologo = next(u for u in usuarios if u["email"] == "roberta@clinicapsico.com.br")

    # Restringe a psicóloga apenas a dashboard, pacientes e agenda (remove documentos)
    upd = client.put(
        f"/configuracoes/permissoes-telas/{psicologo['id']}",
        json={"telas_permitidas": ["dashboard", "pacientes", "agenda"]},
        headers=token_admin_principal,
    )
    assert upd.status_code == 200
    assert "documentos" not in upd.json()["telas_permitidas"]

    # Psicóloga não acessa mais documentos
    resp_doc = client.get("/documentos/", headers=token_auth)
    assert resp_doc.status_code == 403

    # Mas continua acessando agenda
    resp_ag = client.get("/agenda/", headers=token_auth)
    assert resp_ag.status_code == 200

    # Restaura todas as telas para os demais testes
    todas = [t["id"] for t in perms.json()["catalogo_telas"]]
    client.put(
        f"/configuracoes/permissoes-telas/{psicologo['id']}",
        json={"telas_permitidas": todas},
        headers=token_admin_principal,
    )


def test_configuracao_tema_e_fonte(token_admin_principal):
    resp_save = client.post(
        "/configuracoes/",
        json={"tema_cor": "verde", "tamanho_fonte": "extra"},
        headers=token_admin_principal,
    )
    assert resp_save.status_code == 200

    aparencia = client.get("/configuracoes/aparencia")
    assert aparencia.status_code == 200
    assert aparencia.json()["tema_cor"] == "verde"
    assert aparencia.json()["tamanho_fonte"] == "extra"


def test_auditoria_logs(token_auth):
    resp = client.get("/auditoria/", headers=token_auth)
    assert resp.status_code == 200
    logs = resp.json()
    assert len(logs) > 0


def test_multi_clinicas_isolamento_permissoes_e_limite_6_pessoas():
    # Registra Clínica Alfa (inicia no Plano Básico)
    reg_a = client.post(
        "/usuarios/registrar-clinica",
        json={
            "nome_clinica": "Clínica Alfa",
            "nome_admin": "Admin Alfa",
            "email": "admin.alfa@clinica.com",
            "senha": "SenhaForte123",
        },
    )
    assert reg_a.status_code == 201
    token_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
    assert reg_a.json()["usuario"]["plano"] == "Básico"
    assert "financeiro" not in reg_a.json()["usuario"]["telas_permitidas"]
    assert "testes" not in reg_a.json()["usuario"]["telas_permitidas"]

    # Registra Clínica Beta (inicia no Plano Básico)
    reg_b = client.post(
        "/usuarios/registrar-clinica",
        json={
            "nome_clinica": "Clínica Beta",
            "nome_admin": "Admin Beta",
            "email": "admin.beta@clinica.com",
            "senha": "SenhaForte123",
        },
    )
    assert reg_b.status_code == 201
    token_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # Clínica Alfa cria paciente e agendamento próprios
    pac_a = client.post(
        "/pacientes/",
        json={"nome": "Paciente Exclusivo Alfa", "cpf": "999.888.777-66"},
        headers=token_a,
    )
    assert pac_a.status_code == 201
    pac_a_id = pac_a.json()["id"]

    # Clínica Beta NÃO vê nem acessa dados da Clínica Alfa
    assert all(p["id"] != pac_a_id for p in client.get("/pacientes/", headers=token_b).json())
    assert client.get(f"/pacientes/{pac_a_id}", headers=token_b).status_code == 404
    assert client.put(
        f"/pacientes/{pac_a_id}",
        json={"nome": "Tentativa Invasão"},
        headers=token_b,
    ).status_code == 404
    assert client.delete(f"/pacientes/{pac_a_id}", headers=token_b).status_code == 404
    assert client.post(
        "/agenda/",
        json={"paciente_id": pac_a_id, "data": "2026-12-01", "hora_inicio": "10:00"},
        headers=token_b,
    ).status_code == 404

    # Clínica Alfa no Plano Básico: admin e equipe não acessam Financeiro nem Testes
    assert client.get("/financeiro/", headers=token_a).status_code == 403
    assert client.get("/testes/", headers=token_a).status_code == 403

    # Clínica Alfa no Plano Básico: admin já conta como 1 pessoa; pode adicionar mais 5 (total 6)
    psico_ids = []
    for idx in range(1, 5):
        resp_p = client.post(
            "/psicologos/",
            json={
                "nome": f"Psico Alfa {idx}",
                "crp": f"06/1000{idx}",
                "email": f"psico{idx}@alfa.com",
                "status": "Ativo",
            },
            headers=token_a,
        )
        assert resp_p.status_code == 201
        psico_ids.append(resp_p.json()["id"])

    # 6ª pessoa via /usuarios/ (secretária) ainda entra (1 admin + 4 psicos + 1 secretária = 6)
    sec_resp = client.post(
        "/usuarios/",
        json={
            "nome": "Secretária Alfa",
            "email": "sec@alfa.com",
            "senha": "SenhaForte123",
            "papel": "secretaria",
        },
        headers=token_a,
    )
    assert sec_resp.status_code == 201
    sec_id = sec_resp.json()["id"]

    # 7ª pessoa no Plano Básico deve ser bloqueada tanto em /psicologos/ quanto em /usuarios/
    bloqueado_psico = client.post(
        "/psicologos/",
        json={
            "nome": "Psico Excedente",
            "crp": "06/999999",
            "email": "excedente@alfa.com",
            "status": "Ativo",
        },
        headers=token_a,
    )
    assert bloqueado_psico.status_code == 403
    assert "6 pessoas" in bloqueado_psico.json()["detail"]

    bloqueado_user = client.post(
        "/usuarios/",
        json={
            "nome": "Usuário Excedente",
            "email": "excedente.user@alfa.com",
            "senha": "SenhaForte123",
            "papel": "psicologo",
        },
        headers=token_a,
    )
    assert bloqueado_user.status_code == 403
    assert "6 pessoas" in bloqueado_user.json()["detail"]

    # Admin da Clínica Alfa NÃO pode autorizar Financeiro ou Testes no Plano Básico
    tentativa_perm = client.put(
        f"/configuracoes/permissoes-telas/{sec_id}",
        json={"telas_permitidas": ["dashboard", "agenda", "financeiro"]},
        headers=token_a,
    )
    assert tentativa_perm.status_code == 403

    # Admin da Clínica Beta NÃO pode alterar permissões de usuário da Clínica Alfa
    invasao_perm = client.put(
        f"/configuracoes/permissoes-telas/{sec_id}",
        json={"telas_permitidas": ["dashboard"]},
        headers=token_b,
    )
    assert invasao_perm.status_code == 403

    # Excluir 1 psicólogo libera 1 vaga no Plano Básico
    del_p = client.delete(f"/psicologos/{psico_ids[0]}", headers=token_a)
    assert del_p.status_code == 204
    reposicao = client.post(
        "/psicologos/",
        json={
            "nome": "Psico Reposição",
            "crp": "06/777777",
            "email": "reposicao@alfa.com",
            "status": "Ativo",
        },
        headers=token_a,
    )
    assert reposicao.status_code == 201

    # Upgrade da Clínica Alfa para Premium libera Financeiro, Testes, autorizações e > 6 pessoas
    up_a = client.post("/planos/checkout?plano_nome=Premium", headers=token_a)
    assert up_a.status_code == 200

    assert client.get("/financeiro/", headers=token_a).status_code == 200
    assert client.get("/testes/", headers=token_a).status_code == 200

    # Clínica Beta continua no Plano Básico e bloqueada
    assert client.get("/financeiro/", headers=token_b).status_code == 403
    assert client.get("/testes/", headers=token_b).status_code == 403

    # Agora Admin Alfa pode autorizar Financeiro e Testes para equipe e adicionar 7ª pessoa
    perm_ok = client.put(
        f"/configuracoes/permissoes-telas/{sec_id}",
        json={"telas_permitidas": ["dashboard", "agenda", "financeiro", "testes"]},
        headers=token_a,
    )
    assert perm_ok.status_code == 200
    assert "financeiro" in perm_ok.json()["telas_permitidas"]

    setima_pessoa = client.post(
        "/psicologos/",
        json={
            "nome": "Psico 7 Premium",
            "crp": "06/888888",
            "email": "psico7@alfa.com",
            "status": "Ativo",
        },
        headers=token_a,
    )
    assert setima_pessoa.status_code == 201
