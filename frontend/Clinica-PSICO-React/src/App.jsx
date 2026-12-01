import React, { useEffect, useState } from 'react';
import { Lock, ShieldAlert, ArrowRight } from 'lucide-react';

import { login, logout, obterAparenciaPublica, obterConfiguracoes, obterUsuarioAtual, temToken } from './services/api';
import { aplicarAparencia, carregarAparenciaLocal } from './utils/themes';

import Sidebar from './components/Sidebar';
import Header from './components/Header';
import LoginScreen from './components/LoginScreen';

import LandingPage from './pages/LandingPage';
import Dashboard from './pages/Dashboard';
import PatientsPage from './pages/Pacientes';
import PsicologosPage from './pages/Psicologos';
import AgendaPage from './pages/Agenda';
import AtendimentoOnlinePage from './pages/AtendimentoOnline';
import ProntuariosPage from './pages/Prontuarios';
import DocumentosPage from './pages/Documentos';
import TestesPage from './pages/Testes';
import FinanceiroPage from './pages/Financeiro';
import PlanosPage from './pages/Planos';
import RelatoriosPage from './pages/Relatorios';
import AuditoriaPage from './pages/Auditoria';
import ConfiguracoesPage from './pages/Configuracoes';

const titulosPaginas = {
  landing: 'Página Inicial (Site)',
  dashboard: 'Visão Geral',
  pacientes: 'Pacientes',
  agenda: 'Agenda & Calendário',
  online: 'Atendimento On-line',
  psicologos: 'Psicólogos',
  prontuarios: 'Prontuários Clínicos',
  documentos: 'Documentos e Laudos',
  testes: 'Correção de Testes',
  financeiro: 'Financeiro & Caixa',
  planos: 'Planos & Assinaturas',
  relatorios: 'Relatórios Gerenciais',
  auditoria: 'Auditoria & LGPD',
  configuracoes: 'Configurações'
};

const TELAS_PLANO_2 = new Set(['testes', 'financeiro']);

export function temAcessoTela(user, pageId) {
  if (!user || user.papel === 'admin') return true;
  if (!Array.isArray(user.telas_permitidas)) return true;
  return user.telas_permitidas.includes(pageId);
}

export function isPlanoIlimitado(user) {
  if (!user) return false;
  if (user.recursos_plano && typeof user.recursos_plano.acesso_ilimitado === 'boolean') {
    return user.recursos_plano.acesso_ilimitado;
  }
  return (user.plano || '').toLowerCase() === 'premium';
}

export function isBloqueadoPorPlano(user, pageId) {
  return TELAS_PLANO_2.has(pageId) && !isPlanoIlimitado(user);
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(temToken());
  const [user, setUser] = useState(null);
  // A tela inicial agora é a Landing Page conforme solicitado
  const [page, setPage] = useState('landing');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loading, setLoading] = useState(temToken());
  const [agendamentoAtivoVideo, setAgendamentoAtivoVideo] = useState(null);

  async function refreshUser() {
    if (!temToken()) return null;
    const current = await obterUsuarioAtual();
    setUser(current);
    return current;
  }

  useEffect(() => {
    let active = true;
    carregarAparenciaLocal();
    obterAparenciaPublica()
      .then((ap) => {
        if (active && ap) {
          aplicarAparencia(ap.tema_cor, ap.tamanho_fonte, ap.modo_cor);
        }
      })
      .catch(() => {
        // Mantém configuração local se a API ainda não respondeu
      });

    if (!temToken()) {
      setLoading(false);
      return () => {
        active = false;
      };
    }
    obterUsuarioAtual()
      .then((u) => {
        if (active) {
          setUser(u);
          setAuthenticated(true);
        }
      })
      .catch(() => {
        logout();
        if (active) {
          setAuthenticated(false);
          setUser(null);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function aplicarConfigClinica(current) {
    try {
      const cfg = await obterConfiguracoes();
      if (cfg) {
        aplicarAparencia(cfg.tema_cor || 'azul', cfg.tamanho_fonte || 'grande', cfg.modo_cor || 'claro');
      }
    } catch {
      // ignora se configurações não estiverem disponíveis
    }
    const permitidas = current?.telas_permitidas;
    if (Array.isArray(permitidas) && permitidas.length > 0 && !permitidas.includes('dashboard')) {
      setPage(permitidas[0]);
    } else {
      setPage('dashboard');
    }
  }

  async function handleLogin(email, senha) {
    await login(email, senha);
    const current = await obterUsuarioAtual();
    setUser(current);
    setAuthenticated(true);
    await aplicarConfigClinica(current);
  }

  async function handleClinicaRegistrada(usuarioCriado) {
    const current = usuarioCriado || (await obterUsuarioAtual());
    setUser(current);
    setAuthenticated(true);
    await aplicarConfigClinica(current);
  }

  function handleLogout() {
    logout();
    setAuthenticated(false);
    setUser(null);
    setPage('landing');
  }

  function entrarNaSalaVideo(agendamento) {
    setAgendamentoAtivoVideo(agendamento);
    setPage('online');
  }

  if (loading) {
    return (
      <div className="loading">
        <img
          src="/logo-simbolo.png"
          alt="PsiConex"
          style={{
            width: 76,
            height: 76,
            borderRadius: 18,
            background: 'white',
            padding: 8,
            border: '2px solid var(--blue-border)',
            boxShadow: '0 8px 24px rgba(0, 0, 0, 0.12)'
          }}
        />
        <b style={{ color: 'var(--blue-primary)', fontSize: '1.35rem', marginTop: 10 }}>PsiConex</b>
        <span style={{ color: '#64748b', fontSize: '0.9rem' }}>Carregando sua clínica segura...</span>
      </div>
    );
  }

  // 1. TELA INICIAL (LANDING PAGE)
  if (page === 'landing') {
    return (
      <LandingPage
        onEntrar={() => setPage('login')}
        onComecar={() => setPage('login')}
        authenticated={authenticated}
        user={user}
        onIrPainel={() => {
          const permitidas = user?.telas_permitidas;
          if (Array.isArray(permitidas) && permitidas.length > 0 && !permitidas.includes('dashboard')) {
            setPage(permitidas[0]);
          } else {
            setPage('dashboard');
          }
        }}
      />
    );
  }

  // 2. TELA DE LOGIN (se não autenticado ou se clicou em Entrar)
  if (!authenticated || page === 'login') {
    return (
      <LoginScreen
        onLogin={handleLogin}
        onClinicaRegistrada={handleClinicaRegistrada}
        onVoltarSite={() => setPage('landing')}
      />
    );
  }

  const acessoAutorizado = temAcessoTela(user, page);
  const bloqueadoPlano = isBloqueadoPorPlano(user, page);
  const paginaFallback = (Array.isArray(user?.telas_permitidas) && user.telas_permitidas[0]) || 'dashboard';

  // 3. AMBIENTE INTERNO DA PLATAFORMA (DASHBOARD E DEMAIS MÓDULOS)
  return (
    <div className="app-shell">
      <Sidebar
        page={page}
        setPage={setPage}
        user={user}
        onLogout={handleLogout}
        mobileOpen={mobileOpen}
        closeMobile={() => setMobileOpen(false)}
      />

      <main className="main-area">
        <Header
          pageTitle={titulosPaginas[page] || 'PsiConex'}
          user={user}
          onMenu={() => setMobileOpen(true)}
        />

        <div className="content-wrap">
          {bloqueadoPlano ? (
            <div className="plan-lock-card">
              <div className="plan-lock-icon">
                <Lock size={28} />
              </div>
              <h2>Módulo exclusivo do Plano Premium</h2>
              <p>
                Sua clínica está atualmente no <strong>Plano Básico</strong>. Ninguém da clínica tem acesso à aba{' '}
                <strong>Financeiro & Caixa</strong> ou à <strong>Correção de Testes Psicológicos</strong> neste plano.
                {user?.papel === 'admin'
                  ? ' Atualize o plano da sua clínica para o Premium para liberar todos os módulos.'
                  : ' Solicite ao administrador da sua clínica o upgrade para o Plano Premium.'}
              </p>
              <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
                {user?.papel === 'admin' && temAcessoTela(user, 'planos') && (
                  <button className="primary-button" onClick={() => setPage('planos')}>
                    Ver Plano Premium (Ilimitado) <ArrowRight size={16} />
                  </button>
                )}
                <button className="secondary-button" onClick={() => setPage(paginaFallback)}>
                  Voltar ao início
                </button>
              </div>
            </div>
          ) : !acessoAutorizado ? (
            <div className="plan-lock-card">
              <div className="plan-lock-icon">
                <ShieldAlert size={28} />
              </div>
              <h2>Acesso não autorizado</h2>
              <p>
                Esta tela não está liberada para o seu perfil de psicólogo. Solicite ao administrador da clínica
                a autorização deste módulo em Configurações.
              </p>
              <button className="primary-button" onClick={() => setPage(paginaFallback)}>
                Voltar <ArrowRight size={16} />
              </button>
            </div>
          ) : (
            <>
              {page === 'dashboard' && <Dashboard user={user} go={setPage} />}
              {page === 'pacientes' && <PatientsPage />}
              {page === 'agenda' && <AgendaPage onEntrarVideo={entrarNaSalaVideo} />}
              {page === 'online' && <AtendimentoOnlinePage agendamentoAtivo={agendamentoAtivoVideo} />}
              {page === 'psicologos' && <PsicologosPage user={user} />}
              {page === 'prontuarios' && <ProntuariosPage />}
              {page === 'documentos' && <DocumentosPage />}
              {page === 'testes' && <TestesPage />}
              {page === 'financeiro' && <FinanceiroPage />}
              {page === 'planos' && <PlanosPage user={user} onPlanoAtualizado={refreshUser} />}
              {page === 'relatorios' && <RelatoriosPage user={user} />}
              {page === 'auditoria' && <AuditoriaPage />}
              {page === 'configuracoes' && <ConfiguracoesPage user={user} />}
            </>
          )}
        </div>

        <footer className="app-footer">
          <span>© 2026 PsiConex — Praticidade integrada em um só lugar.</span>
          <span>
            <i className="status-dot" /> Sistema para Psicólogos · React + FastAPI + Supabase (PostgreSQL)
          </span>
        </footer>
      </main>
    </div>
  );
}
