import React, { useEffect, useState } from 'react';
import { Save, ShieldCheck, Palette, Type, Lock, Users, X, Sun, Moon } from 'lucide-react';
import { Heading, Badge } from '../components/UI';
import {
  atualizarPermissoesTelas,
  listarPermissoesTelas,
  obterConfiguracoes,
  salvarConfiguracoes,
} from '../services/api';
import { COLOR_MODES, FONT_SIZES, THEMES, aplicarAparencia } from '../utils/themes';

const TELAS_ESSENCIAIS = ['dashboard', 'pacientes', 'agenda', 'online', 'prontuarios', 'documentos'];

export default function ConfiguracoesPage({ user }) {
  const isAdmin = user?.papel === 'admin';

  const [configs, setConfigs] = useState({
    nome_clinica: '',
    email_contato: '',
    telefone: '',
    endereco: '',
    modalidade_padrao: 'Híbrido',
    termo_lgpd: 'Autorizo o tratamento de dados pessoais sensíveis estritamente para a finalidade de acompanhamento psicológico.',
    tema_cor: 'azul',
    tamanho_fonte: 'grande',
    modo_cor: 'claro',
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingAparencia, setSavingAparencia] = useState(false);

  // Estado das permissões de telas dos psicólogos (somente Admin)
  const [planoClinicaPerms, setPlanoClinicaPerms] = useState('Básico');
  const [usuariosAtivosPerms, setUsuariosAtivosPerms] = useState(null);
  const [limiteUsuariosPerms, setLimiteUsuariosPerms] = useState(null);
  const [catalogoTelas, setCatalogoTelas] = useState([]);
  const [psicologosUsuarios, setPsicologosUsuarios] = useState([]);
  const [usuarioSelecionadoId, setUsuarioSelecionadoId] = useState('');
  const [telasEditadas, setTelasEditadas] = useState([]);
  const [savingPerms, setSavingPerms] = useState(false);

  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    async function load() {
      try {
        const c = await obterConfiguracoes();
        const atualizado = {
          ...configs,
          ...c,
          tema_cor: c.tema_cor || 'azul',
          tamanho_fonte: c.tamanho_fonte || 'grande',
          modo_cor: c.modo_cor || 'claro',
        };
        setConfigs(atualizado);
        aplicarAparencia(atualizado.tema_cor, atualizado.tamanho_fonte, atualizado.modo_cor);

        if (isAdmin) {
          const perms = await listarPermissoesTelas();
          setPlanoClinicaPerms(perms.plano_clinica || 'Básico');
          setUsuariosAtivosPerms(perms.usuarios_ativos ?? null);
          setLimiteUsuariosPerms(perms.limite_usuarios ?? null);
          setCatalogoTelas(perms.catalogo_telas || []);
          const lista = perms.usuarios || [];
          setPsicologosUsuarios(lista);
          if (lista.length > 0) {
            setUsuarioSelecionadoId(String(lista[0].id));
            setTelasEditadas(lista[0].telas_permitidas || []);
          }
        }
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [isAdmin]);

  function selecionarPsicologo(idStr) {
    setUsuarioSelecionadoId(idStr);
    const encontrado = psicologosUsuarios.find((u) => String(u.id) === String(idStr));
    setTelasEditadas(encontrado?.telas_permitidas || []);
  }

  function alternarTela(tela) {
    if (tela.sempre_ativo || tela.disponivel_no_plano === false) return;
    setTelasEditadas((prev) =>
      prev.includes(tela.id) ? prev.filter((t) => t !== tela.id) : [...prev, tela.id]
    );
  }

  function aplicarTemaPreview(temaId) {
    setConfigs((prev) => ({ ...prev, tema_cor: temaId }));
    aplicarAparencia(temaId, configs.tamanho_fonte || 'grande', configs.modo_cor || 'claro');
  }

  function aplicarFontePreview(fonteId) {
    setConfigs((prev) => ({ ...prev, tamanho_fonte: fonteId }));
    aplicarAparencia(configs.tema_cor || 'azul', fonteId, configs.modo_cor || 'claro');
  }

  function aplicarModoPreview(modoId) {
    setConfigs((prev) => ({ ...prev, modo_cor: modoId }));
    aplicarAparencia(configs.tema_cor || 'azul', configs.tamanho_fonte || 'grande', modoId);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await salvarConfiguracoes(configs);
      aplicarAparencia(configs.tema_cor, configs.tamanho_fonte, configs.modo_cor);
      setNotice('Configurações da clínica salvas com sucesso!');
    } catch (err) {
      setError(err.message || 'Erro ao salvar configurações.');
    } finally {
      setSaving(false);
    }
  }

  async function handleSalvarAparencia() {
    setSavingAparencia(true);
    setError('');
    try {
      await salvarConfiguracoes({
        tema_cor: configs.tema_cor || 'azul',
        tamanho_fonte: configs.tamanho_fonte || 'grande',
        modo_cor: configs.modo_cor || 'claro',
      });
      aplicarAparencia(configs.tema_cor, configs.tamanho_fonte, configs.modo_cor);
      setNotice('Tema de cores, modo claro/escuro e tamanho das letras salvos!');
    } catch (err) {
      setError(err.message || 'Erro ao salvar aparência.');
    } finally {
      setSavingAparencia(false);
    }
  }

  async function handleSalvarPermissoes() {
    if (!usuarioSelecionadoId) return;
    setSavingPerms(true);
    setError('');
    try {
      const res = await atualizarPermissoesTelas(Number(usuarioSelecionadoId), telasEditadas);
      setPsicologosUsuarios((prev) =>
        prev.map((u) =>
          String(u.id) === String(usuarioSelecionadoId)
            ? { ...u, telas_permitidas: res.telas_permitidas }
            : u
        )
      );
      setTelasEditadas(res.telas_permitidas);
      setNotice(res.mensagem || 'Autorizações de telas salvas com sucesso!');
    } catch (err) {
      setError(err.message || 'Erro ao salvar autorizações de telas.');
    } finally {
      setSavingPerms(false);
    }
  }

  const usuarioSelecionado = psicologosUsuarios.find((u) => String(u.id) === String(usuarioSelecionadoId));

  return (
    <div className="page-content">
      <Heading
        title="Configurações da Clínica"
        subtitle="Gerencie dados institucionais, tema de cores do site, tamanho das letras e autorizações de telas."
      />

      {notice && (
        <div className="notice inline-notice">
          {notice}
          <button onClick={() => setNotice('')}>
            <X size={16} />
          </button>
        </div>
      )}
      {error && <div className="alert-error">{error}</div>}

      <div className="dashboard-columns" style={{ marginBottom: 20 }}>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Dados da Clínica / Consultório</h3>
              <p>Informações exibidas no cabeçalho dos documentos e recibos em PDF</p>
            </div>
          </div>

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <label className="field-label">
              Nome da Clínica / Consultório
              <input
                className="plain-input"
                value={configs.nome_clinica || ''}
                onChange={(e) => setConfigs({ ...configs, nome_clinica: e.target.value })}
                placeholder="Ex: Clínica PSICO — Psicologia Integrada"
                required
              />
            </label>

            <div className="form-grid">
              <label className="field-label">
                E-mail institucional
                <input
                  className="plain-input"
                  type="email"
                  value={configs.email_contato || ''}
                  onChange={(e) => setConfigs({ ...configs, email_contato: e.target.value })}
                />
              </label>
              <label className="field-label">
                Telefone de contato / WhatsApp
                <input
                  className="plain-input"
                  value={configs.telefone || ''}
                  onChange={(e) => setConfigs({ ...configs, telefone: e.target.value })}
                />
              </label>
            </div>

            <label className="field-label">
              Endereço físico
              <input
                className="plain-input"
                value={configs.endereco || ''}
                onChange={(e) => setConfigs({ ...configs, endereco: e.target.value })}
                placeholder="Av. Paulista, 1000, cj. 52 - Bela Vista, São Paulo - SP"
              />
            </label>

            <label className="field-label">
              Modalidade principal de atendimento
              <select
                className="plain-input"
                value={configs.modalidade_padrao || 'Híbrido'}
                onChange={(e) => setConfigs({ ...configs, modalidade_padrao: e.target.value })}
              >
                <option>Híbrido (Presencial e On-line)</option>
                <option>Exclusivamente On-line</option>
                <option>Exclusivamente Presencial</option>
              </select>
            </label>

            <label className="field-label">
              Texto padrão do Termo de Consentimento LGPD
              <textarea
                className="plain-input"
                rows="3"
                value={configs.termo_lgpd || ''}
                onChange={(e) => setConfigs({ ...configs, termo_lgpd: e.target.value })}
              />
            </label>

            <div style={{ marginTop: 10 }}>
              <button className="primary-button" disabled={saving || loading}>
                <Save size={16} /> {saving ? 'Salvando...' : 'Salvar Configurações'}
              </button>
            </div>
          </form>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Aparência, Tema do Site & Letras</h3>
              <p>Escolha a paleta de cores do site e o tamanho das letras</p>
            </div>
            <Palette size={20} color="var(--blue-primary)" />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div>
              <span className="field-label" style={{ marginBottom: 8 }}>
                Tema de cores do site e painel
              </span>
              <div className="theme-grid">
                {THEMES.map((tema) => {
                  const ativo = (configs.tema_cor || 'azul') === tema.id;
                  return (
                    <button
                      type="button"
                      key={tema.id}
                      className={`theme-card ${ativo ? 'active' : ''}`}
                      onClick={() => aplicarTemaPreview(tema.id)}
                    >
                      <div className="theme-swatches">
                        <span className="theme-swatch-dot" style={{ background: tema.primary }} />
                        <span className="theme-swatch-dot" style={{ background: tema.deeper }} />
                        <span className="theme-swatch-dot" style={{ background: tema.light }} />
                      </div>
                      <b>{tema.nome}</b>
                      <small>{tema.descricao}</small>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <span className="field-label" style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center' }}>
                <Type size={15} /> Tamanho das letras
              </span>
              <div className="font-size-options">
                {FONT_SIZES.map((f) => {
                  const ativo = (configs.tamanho_fonte || 'grande') === f.id;
                  return (
                    <button
                      type="button"
                      key={f.id}
                      className={`font-size-btn ${ativo ? 'active' : ''}`}
                      onClick={() => aplicarFontePreview(f.id)}
                    >
                      <b>{f.nome}</b>
                      <small>{f.descricao}</small>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <span className="field-label" style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center' }}>
                <Moon size={15} /> Modo de exibição (Claro / Escuro)
              </span>
              <div className="font-size-options">
                {COLOR_MODES.map((m) => {
                  const ativo = (configs.modo_cor || 'claro') === m.id;
                  return (
                    <button
                      type="button"
                      key={m.id}
                      className={`font-size-btn ${ativo ? 'active' : ''}`}
                      onClick={() => aplicarModoPreview(m.id)}
                    >
                      <b style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                        {m.id === 'escuro' ? <Moon size={14} /> : <Sun size={14} />}
                        {m.nome}
                      </b>
                      <small>{m.descricao}</small>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <button
                type="button"
                className="primary-button"
                disabled={savingAparencia || loading}
                onClick={handleSalvarAparencia}
              >
                <Save size={16} /> {savingAparencia ? 'Salvando...' : 'Salvar Aparência'}
              </button>
            </div>

            <div style={{ padding: 14, background: 'var(--surface-soft, #f8faf9)', borderRadius: 10, border: '1px solid var(--line)' }}>
              <b style={{ fontSize: '0.82rem', color: 'var(--muted)', display: 'block' }}>Usuário Conectado</b>
              <span style={{ fontSize: '0.94rem', fontWeight: 700, color: 'var(--text-main, #1f2e26)' }}>{user?.nome}</span>
              <small style={{ display: 'block', color: 'var(--muted)', fontSize: '0.82rem' }}>{user?.email}</small>
              <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <span className="audit-badge" style={{ textTransform: 'uppercase' }}>
                  Perfil: {user?.papel}
                </span>
                <span className="audit-badge">
                  {user?.recursos_plano?.rotulo || 'Plano 1 · Acesso Limitado'}
                </span>
              </div>
            </div>
          </div>
        </section>
      </div>

      {isAdmin && (
        <section className="panel" style={{ marginBottom: 20 }}>
          <div className="panel-heading">
            <div>
              <h3>Autorização de Telas por Profissional</h3>
              <p>
                Plano atual da clínica: <strong>{planoClinicaPerms}</strong>. Você só pode autorizar para sua equipe as telas incluídas no plano atual da sua clínica.
                {usuariosAtivosPerms !== null && (
                  <>
                    {' '}
                    ({limiteUsuariosPerms
                      ? `${usuariosAtivosPerms}/${limiteUsuariosPerms} pessoas com acesso no Plano Básico`
                      : `${usuariosAtivosPerms} pessoas com acesso (Ilimitado)`})
                  </>
                )}
              </p>
            </div>
            <Users size={20} color="var(--blue-primary)" />
          </div>

          {planoClinicaPerms !== 'Premium' && (
            <div className="notice" style={{ marginTop: 0, marginBottom: 14 }}>
              <Lock size={17} />
              <span>
                <b>Plano Básico ativo:</b> Os módulos <b>Financeiro & Caixa</b> e <b>Correção de Testes</b> não estão incluídos neste plano e ficam bloqueados para toda a clínica até o upgrade para o Plano Premium.
              </span>
            </div>
          )}

          {psicologosUsuarios.length === 0 ? (
            <div className="empty">
              Nenhum psicólogo cadastrado ainda na sua clínica. Cadastre profissionais na aba <b>Psicólogos</b> para gerenciar suas autorizações de telas.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
                <label className="field-label" style={{ minWidth: 280, flex: 1 }}>
                  Selecione o(a) Psicólogo(a)
                  <select
                    className="plain-input"
                    value={usuarioSelecionadoId}
                    onChange={(e) => selecionarPsicologo(e.target.value)}
                  >
                    {psicologosUsuarios.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.nome} ({u.email}) — {u.papel}
                      </option>
                    ))}
                  </select>
                </label>

                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() =>
                      setTelasEditadas(
                        catalogoTelas
                          .filter((t) => t.disponivel_no_plano !== false)
                          .map((t) => t.id)
                      )
                    }
                  >
                    Autorizar Todas do Plano
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => setTelasEditadas([...TELAS_ESSENCIAIS])}
                  >
                    Apenas Clínico Essencial
                  </button>
                </div>
              </div>

              {usuarioSelecionado && (
                <>
                  <div className="permissions-grid">
                    {catalogoTelas.map((tela) => {
                      const disponivel = tela.disponivel_no_plano !== false;
                      const habilitada = disponivel && telasEditadas.includes(tela.id);
                      return (
                        <div
                          key={tela.id}
                          className={`permission-item ${habilitada ? 'enabled' : ''}`}
                          style={!disponivel ? { opacity: 0.58, cursor: 'not-allowed', background: 'var(--surface-soft, #f5f6f7)' } : undefined}
                          onClick={() => alternarTela(tela)}
                        >
                          <label
                            onClick={(e) => e.stopPropagation()}
                            style={!disponivel ? { cursor: 'not-allowed' } : undefined}
                          >
                            <input
                              type="checkbox"
                              checked={habilitada}
                              disabled={!disponivel || tela.sempre_ativo}
                              onChange={() => alternarTela(tela)}
                            />
                            <span>{tela.label}</span>
                          </label>
                          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                            {!disponivel && (
                              <Badge tone="warning">
                                <Lock size={11} style={{ marginRight: 4 }} /> Requer Premium
                              </Badge>
                            )}
                            {disponivel && tela.requer_plano_2 && (
                              <Badge tone="success">Premium Liberado</Badge>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginTop: 6 }}>
                    <small style={{ color: 'var(--muted)', fontSize: '0.82rem' }}>
                      <ShieldCheck size={14} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                      Psicólogos sem permissão não visualizarão as telas bloqueadas no menu nem poderão acessá-las via API.
                    </small>
                    <button
                      type="button"
                      className="primary-button"
                      disabled={savingPerms}
                      onClick={handleSalvarPermissoes}
                    >
                      <Save size={16} /> {savingPerms ? 'Salvando...' : `Salvar Autorizações de ${usuarioSelecionado.nome.split(' ')[0]}`}
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
