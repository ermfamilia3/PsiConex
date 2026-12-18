export const THEMES = [
  {
    id: 'azul',
    nome: 'Azul Clássico',
    descricao: 'Identidade original PsiConex',
    primary: '#335b8c',
    dark: '#244368',
    deeper: '#1d4573',
    light: '#e8f1fa',
    soft: '#f4f8fc',
    border: '#c2d9ee',
    bg: '#f7f9fc',
    accentDark: '#7cb8ff',
  },
  {
    id: 'verde',
    nome: 'Verde Sálvia',
    descricao: 'Calma e equilíbrio clínico',
    primary: '#2e6f5e',
    dark: '#1f5144',
    deeper: '#163d33',
    light: '#e6f4ef',
    soft: '#f3faf7',
    border: '#baded1',
    bg: '#f6faf8',
    accentDark: '#6ee7b7',
  },
  {
    id: 'lavanda',
    nome: 'Lavanda Suave',
    descricao: 'Acolhimento e bem-estar',
    primary: '#635299',
    dark: '#4a3b7a',
    deeper: '#36295e',
    light: '#efeafd',
    soft: '#f7f5fe',
    border: '#d3c8f5',
    bg: '#f8f7fc',
    accentDark: '#c4b5fd',
  },
  {
    id: 'terracota',
    nome: 'Terracota',
    descricao: 'Calor humano e proximidade',
    primary: '#a8553e',
    dark: '#803d2b',
    deeper: '#612c1e',
    light: '#fceee9',
    soft: '#fef6f3',
    border: '#efc8bc',
    bg: '#fcf8f6',
    accentDark: '#fda4af',
  },
  {
    id: 'petroleo',
    nome: 'Petróleo & Turquesa',
    descricao: 'Modernidade e clareza',
    primary: '#186b78',
    dark: '#114e58',
    deeper: '#0b3940',
    light: '#e4f5f7',
    soft: '#f2fafb',
    border: '#b7dfe4',
    bg: '#f5fafb',
    accentDark: '#5eead4',
  },
  {
    id: 'grafite',
    nome: 'Grafite Executivo',
    descricao: 'Sobriedade e contraste',
    primary: '#334155',
    dark: '#1e293b',
    deeper: '#0f172a',
    light: '#edf2f7',
    soft: '#f8fafc',
    border: '#cbd5e1',
    bg: '#f8fafc',
    accentDark: '#cbd5e1',
  },
];

export const FONT_SIZES = [
  { id: 'normal', nome: 'Padrão', descricao: 'Leitura equilibrada', rootPx: '15px' },
  { id: 'grande', nome: 'Grande (Recomendado)', descricao: 'Letras maiores e mais confortáveis', rootPx: '16.5px' },
  { id: 'extra', nome: 'Extra Grande', descricao: 'Máxima legibilidade', rootPx: '18px' },
];

export const COLOR_MODES = [
  { id: 'claro', nome: 'Modo Claro', descricao: 'Visual iluminado para o dia' },
  { id: 'escuro', nome: 'Modo Escuro', descricao: 'Conforto visual noturno' },
];

export function aplicarAparencia(temaCor = 'azul', tamanhoFonte = 'grande', modoCor = null) {
  const tema = THEMES.find((t) => t.id === temaCor) || THEMES[0];
  const fonte = FONT_SIZES.find((f) => f.id === tamanhoFonte) || FONT_SIZES[1];
  let modoSalvo = 'claro';
  try {
    modoSalvo = localStorage.getItem('psiconex_modo_cor') || 'claro';
  } catch {
    modoSalvo = 'claro';
  }
  const modo = (modoCor || modoSalvo) === 'escuro' ? 'escuro' : 'claro';

  const root = document.documentElement;
  root.setAttribute('data-theme', modo === 'escuro' ? 'dark' : 'light');
  root.style.setProperty('--blue-primary', tema.primary);
  root.style.setProperty('--blue-dark', tema.dark);
  root.style.setProperty('--blue-deeper', tema.deeper);
  root.style.setProperty('--blue-light', modo === 'escuro' ? '#1e293b' : tema.light);
  root.style.setProperty('--blue-soft', modo === 'escuro' ? '#172033' : tema.soft);
  root.style.setProperty('--blue-border', modo === 'escuro' ? '#334155' : tema.border);
  root.style.setProperty('--blue', tema.primary);
  root.style.setProperty('--green', tema.primary);
  root.style.setProperty('--app-bg', modo === 'escuro' ? '#0b1220' : tema.bg);
  root.style.setProperty('--surface', modo === 'escuro' ? '#131e33' : '#ffffff');
  root.style.setProperty('--surface-soft', modo === 'escuro' ? '#172338' : '#f8faf9');
  root.style.setProperty('--text-main', modo === 'escuro' ? '#e2e8f0' : '#26372f');
  root.style.setProperty('--accent-text', modo === 'escuro' ? (tema.accentDark || '#93c5fd') : tema.primary);
  root.style.setProperty('--accent-soft-text', modo === 'escuro' ? '#e2e8f0' : tema.dark);
  root.style.setProperty('--line', modo === 'escuro' ? '#243247' : '#e7eeea');
  root.style.setProperty('--muted', modo === 'escuro' ? '#94a3b8' : '#6c7973');
  root.style.fontSize = fonte.rootPx;

  try {
    localStorage.setItem('psiconex_tema_cor', tema.id);
    localStorage.setItem('psiconex_tamanho_fonte', fonte.id);
    localStorage.setItem('psiconex_modo_cor', modo);
  } catch {
    // ignora erro de storage
  }
}

export function resetarAparenciaPadrao() {
  const tema = THEMES[0];
  const root = document.documentElement;
  root.setAttribute('data-theme', 'light');
  root.style.setProperty('--blue-primary', tema.primary);
  root.style.setProperty('--blue-dark', tema.dark);
  root.style.setProperty('--blue-deeper', tema.deeper);
  root.style.setProperty('--blue-light', tema.light);
  root.style.setProperty('--blue-soft', tema.soft);
  root.style.setProperty('--blue-border', tema.border);
  root.style.setProperty('--blue', tema.primary);
  root.style.setProperty('--green', tema.primary);
  root.style.setProperty('--app-bg', tema.bg);
  root.style.setProperty('--surface', '#ffffff');
  root.style.setProperty('--surface-soft', '#f8faf9');
  root.style.setProperty('--text-main', '#26372f');
  root.style.setProperty('--accent-text', tema.primary);
  root.style.setProperty('--accent-soft-text', tema.dark);
  root.style.setProperty('--line', '#e7eeea');
  root.style.setProperty('--muted', '#6c7973');
  root.style.fontSize = '';
}

export function carregarAparenciaLocal() {
  try {
    const tema = localStorage.getItem('psiconex_tema_cor') || 'azul';
    const fonte = localStorage.getItem('psiconex_tamanho_fonte') || 'grande';
    const modo = localStorage.getItem('psiconex_modo_cor') || 'claro';
    aplicarAparencia(tema, fonte, modo);
    return { tema_cor: tema, tamanho_fonte: fonte, modo_cor: modo };
  } catch {
    aplicarAparencia('azul', 'grande', 'claro');
    return { tema_cor: 'azul', tamanho_fonte: 'grande', modo_cor: 'claro' };
  }
}
