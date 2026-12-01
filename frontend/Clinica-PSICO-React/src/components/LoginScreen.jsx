import React, { useState } from 'react';
import { Sparkles, Check, ShieldCheck, LockKeyhole, Mail, Eye, EyeOff, ArrowRight, ArrowLeft, Building2, User } from 'lucide-react';
import { API_URL, registrarClinica } from '../services/api';

export default function LoginScreen({ onLogin, onClinicaRegistrada, onVoltarSite }) {
  const [modo, setModo] = useState('login'); // 'login' | 'cadastro'
  const [nomeClinica, setNomeClinica] = useState('');
  const [nomeAdmin, setNomeAdmin] = useState('');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (modo === 'cadastro') {
        const res = await registrarClinica({
          nome_clinica: nomeClinica,
          nome_admin: nomeAdmin,
          email,
          senha,
        });
        if (onClinicaRegistrada) {
          await onClinicaRegistrada(res.usuario);
        }
      } else {
        await onLogin(email, senha);
      }
    } catch (err) {
      setError(err.message || 'Não foi possível acessar. Verifique seus dados.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-layout">
      <section className="login-visual" style={{ background: 'linear-gradient(145deg, var(--blue-deeper) 0%, var(--blue-primary) 100%)' }}>
        <div className="brand" style={{ gap: 16, alignItems: 'center' }}>
          <img
            src="/logo-simbolo.png"
            alt="PsiConex"
            style={{
              width: 58,
              height: 58,
              borderRadius: 14,
              background: 'white',
              padding: 5,
              border: '2px solid rgba(255, 255, 255, 0.4)',
              boxShadow: '0 8px 24px rgba(0, 0, 0, 0.22)'
            }}
          />
          <div>
            <b style={{ fontSize: '1.5rem', color: 'white', letterSpacing: '-0.5px' }}>PsiConex</b>
            <div style={{ color: '#d0e3f7', fontSize: '0.74rem', letterSpacing: '1px', fontWeight: 700, marginTop: 2 }}>
              SISTEMA PARA PSICÓLOGOS
            </div>
          </div>
        </div>
        <div className="visual-copy">
          <span className="eyebrow light">
            <Sparkles size={14} /> PRATICIDADE INTEGRADA EM UM SÓ LUGAR
          </span>
          <h1>
            Mais tempo para cuidar.
            <br />
            <em>Mais leveza</em> para gerir.
          </h1>
          <p>
            Plataforma multi-clínicas com dados isolados por clínica: agendamentos com videochamada Jitsi Meet, prontuários com criptografia,
            documentos em PDF e controle de acesso por plano.
          </p>
          <div className="visual-points">
            <span>
              <Check size={16} /> Cada clínica com ambiente 100% isolado e privado
            </span>
            <span>
              <Check size={16} /> Prontuário com evolução e histórico clínico
            </span>
            <span>
              <Check size={16} /> Adequação às normas do CFP e LGPD
            </span>
          </div>
        </div>
        <div className="visual-footer">
          <ShieldCheck size={16} /> Ambiente seguro com criptografia e auditoria
        </div>
        <div className="decor decor-a" />
        <div className="decor decor-b" />
      </section>

      <section className="login-panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
          {onVoltarSite ? (
            <button
              type="button"
              className="text-button"
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: 'var(--accent-text, var(--blue-primary))', fontSize: '0.86rem', fontWeight: 700 }}
              onClick={onVoltarSite}
            >
              <ArrowLeft size={15} /> Voltar para o Site
            </button>
          ) : <div />}

          <div className="secure-label" style={{ margin: 0 }}>
            <LockKeyhole size={14} /> Acesso seguro JWT
          </div>
        </div>

        <form className="login-form" onSubmit={submit} style={{ marginTop: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
            <img
              src="/logo-simbolo.png"
              alt="PsiConex"
              style={{
                width: 48,
                height: 48,
                objectFit: 'contain',
                borderRadius: 10,
                background: 'white',
                border: '1.5px solid var(--blue-border)',
                padding: 3,
                boxShadow: '0 4px 12px rgba(0, 0, 0, 0.08)'
              }}
            />
            <div>
              <div style={{ font: '800 1.4rem Manrope, sans-serif', color: 'var(--accent-text, var(--blue-primary))', lineHeight: 1.1 }}>PsiConex</div>
              <small style={{ color: 'var(--muted, #64748b)', fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.8px' }}>
                SISTEMA PARA PSICÓLOGOS
              </small>
            </div>
          </div>

          <div
            className="tabs-bar"
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: 6,
              padding: 4,
              borderRadius: 10,
              border: '1px solid var(--line)',
              background: 'var(--surface-soft, #f4f7fa)',
              marginBottom: 18,
            }}
          >
            <button
              type="button"
              className={`tab-btn ${modo === 'login' ? 'active' : ''}`}
              style={{ textAlign: 'center' }}
              onClick={() => { setModo('login'); setError(''); }}
            >
              Entrar na conta
            </button>
            <button
              type="button"
              className={`tab-btn ${modo === 'cadastro' ? 'active' : ''}`}
              style={{ textAlign: 'center' }}
              onClick={() => { setModo('cadastro'); setError(''); }}
            >
              Cadastrar nova clínica
            </button>
          </div>

          <div className="form-heading">
            <span className="eyebrow">PSICONEX · PLATAFORMA</span>
            <h2>{modo === 'cadastro' ? 'Cadastre sua clínica' : 'Entre no seu painel'}</h2>
            <p>
              {modo === 'cadastro'
                ? 'Crie o ambiente isolado da sua clínica com plano Básico inicial.'
                : 'Acesse seu espaço de cuidado, prontuários e gestão clínica.'}
            </p>
          </div>

          {error && <div className="alert-error">{error}</div>}

          {modo === 'cadastro' && (
            <>
              <label className="field-label">
                Nome da Clínica
                <div className="input-wrap">
                  <Building2 size={18} />
                  <input
                    type="text"
                    value={nomeClinica}
                    onChange={(e) => setNomeClinica(e.target.value)}
                    placeholder="Ex: Clínica Mente Saudável"
                    required
                    minLength={2}
                  />
                </div>
              </label>

              <label className="field-label">
                Nome do Administrador(a)
                <div className="input-wrap">
                  <User size={18} />
                  <input
                    type="text"
                    value={nomeAdmin}
                    onChange={(e) => setNomeAdmin(e.target.value)}
                    placeholder="Seu nome completo"
                    required
                    minLength={2}
                  />
                </div>
              </label>
            </>
          )}

          <label className="field-label">
            E-mail profissional
            <div className="input-wrap">
              <Mail size={18} />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="voce@suaclinica.com.br"
                autoComplete="username"
                required
              />
            </div>
          </label>

          <label className="field-label">
            Senha {modo === 'cadastro' && '(mínimo 8 caracteres)'}
            <div className="input-wrap">
              <LockKeyhole size={18} />
              <input
                type={showPassword ? 'text' : 'password'}
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                placeholder="Digite sua senha"
                autoComplete={modo === 'cadastro' ? 'new-password' : 'current-password'}
                minLength={modo === 'cadastro' ? 8 : 1}
                required
              />
              <button
                className="icon-button"
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label="Mostrar ou ocultar senha"
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
          </label>

          <button className="primary-button full" disabled={busy}>
            {busy
              ? (modo === 'cadastro' ? 'Criando clínica...' : 'Autenticando...')
              : (modo === 'cadastro' ? 'Criar conta da clínica' : 'Entrar na plataforma')}{' '}
            <ArrowRight size={17} />
          </button>

          <div style={{
            marginTop: 22,
            padding: '12px 14px',
            background: 'var(--blue-light)',
            border: '1px solid var(--blue-border)',
            borderRadius: 9,
            fontSize: '0.82rem',
            color: 'var(--accent-soft-text, var(--blue-dark))',
            lineHeight: 1.5,
            display: 'flex',
            alignItems: 'center',
            gap: 10
          }}>
            <ShieldCheck size={20} style={{ flexShrink: 0, color: 'var(--accent-text, var(--blue-primary))' }} />
            <span>
              <strong>Isolamento Multi-Clínicas:</strong> Cada clínica possui seu próprio ambiente privado. Psicólogos são cadastrados pelo Administrador da clínica.
            </span>
          </div>

          <div className="api-note">
            <span className="status-dot" /> Backend conectado: <code>{API_URL}</code>
          </div>
        </form>
      </section>
    </div>
  );
}
