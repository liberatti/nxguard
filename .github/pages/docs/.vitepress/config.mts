import { defineConfig } from 'vitepress';

const SITE_URL = 'https://liberatti.github.io/nxguard/';

const JSON_LD = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'SoftwareApplication',
      '@id': `${SITE_URL}#software`,
      name: 'NXGuard',
      applicationCategory: 'SecurityApplication',
      operatingSystem: 'Rocky Linux 10, Linux, Docker',
      description: 'High-performance API Gateway and Web Application Firewall (WAF) powered by NGINX, ModSecurity v3, LuaJIT, OWASP Core Rule Set, and DuckDB / Elasticsearch telemetry.',
      url: SITE_URL,
      image: `${SITE_URL}assets/dashboard.png`,
      license: 'https://opensource.org/licenses/Apache-2.0',
      softwareVersion: 'v1.0.8',
      author: {
        '@type': 'Person',
        name: 'Gustavo Liberatti',
        url: 'https://github.com/liberatti'
      },
      offers: {
        '@type': 'Offer',
        price: '0',
        priceCurrency: 'USD'
      }
    },
    {
      '@type': 'WebSite',
      '@id': `${SITE_URL}#website`,
      url: SITE_URL,
      name: 'NXGuard',
      description: 'Next-Generation Web Application Firewall & Security Gateway Documentation and User Guide.',
      inLanguage: ['en-US', 'pt-BR'],
      publisher: {
        '@type': 'Person',
        name: 'Gustavo Liberatti'
      }
    }
  ]
};

export default defineConfig({
  base: '/nxguard/',
  outDir: '../dist',
  cleanUrls: true,
  lastUpdated: false,
  sitemap: {
    hostname: SITE_URL
  },

  head: [
    ['link', { rel: 'icon', type: 'image/x-icon', href: '/nxguard/favicon.ico' }],
    ['link', { rel: 'icon', type: 'image/png', sizes: '32x32', href: '/nxguard/assets/icon-32x32.png' }],
    ['link', { rel: 'icon', type: 'image/png', sizes: '192x192', href: '/nxguard/assets/icon-192x192.png' }],
    ['link', { rel: 'apple-touch-icon', sizes: '180x180', href: '/nxguard/assets/icon-180x180.png' }],
    ['meta', { name: 'theme-color', content: '#001b2e' }],
    ['meta', { name: 'robots', content: 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1' }],
    ['meta', { name: 'google-site-verification', content: 'LLhkyFmThhjOw4GsRmUomfeNg0bQkyuB3e0rt-XeME0' }],
    ['meta', { name: 'msvalidate.01', content: '7C35FAEB7CD8D1EBD49D73A578A22C1C' }],
    ['meta', { property: 'og:type', content: 'website' }],
    ['meta', { property: 'og:site_name', content: 'NXGuard' }],
    ['meta', { property: 'og:image', content: `${SITE_URL}assets/dashboard.png` }],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:image', content: `${SITE_URL}assets/dashboard.png` }],
    ['script', { type: 'application/ld+json' }, JSON.stringify(JSON_LD)],
    ['script', { async: '', src: 'https://www.googletagmanager.com/gtag/js?id=G-2KB9L1T2KK' }],
    ['script', {}, "window.dataLayer = window.dataLayer || []; function gtag(){dataLayer.push(arguments);} gtag('js', new Date()); gtag('config', 'G-2KB9L1T2KK');"]
  ],

  transformPageData(pageData) {
    const canonicalPath = pageData.relativePath
      .replace(/(^|\/)index\.md$/, '$1')
      .replace(/\.md$/, '');
    const pageUrl = `${SITE_URL}${canonicalPath}`;
    const baseRel = canonicalPath.replace(/^pt\/?/, '');
    const enUrl = `${SITE_URL}${baseRel}`;
    const ptUrl = `${SITE_URL}pt/${baseRel}`;
    const isPt = pageData.relativePath.startsWith('pt/');
    const defaultTitle = 'NXGuard — Enterprise API Gateway & Web Application Firewall';
    const defaultDesc = isPt
      ? 'API Gateway Corporativo, Proxy Reverso e Web Application Firewall com NGINX, ModSecurity v3, LuaJIT, IPXA e DuckDB / Elasticsearch.'
      : 'Enterprise API Gateway, Reverse Proxy and Web Application Firewall with NGINX, ModSecurity v3, LuaJIT, IPXA and DuckDB / Elasticsearch.';

    const pageTitle = pageData.title ? `${pageData.title} | NXGuard` : defaultTitle;
    const pageDesc = pageData.description || defaultDesc;

    pageData.frontmatter.head ??= [];
    pageData.frontmatter.head.push(
      ['link', { rel: 'canonical', href: pageUrl }],
      ['link', { rel: 'alternate', hreflang: 'en', href: enUrl }],
      ['link', { rel: 'alternate', hreflang: 'pt-BR', href: ptUrl }],
      ['link', { rel: 'alternate', hreflang: 'x-default', href: enUrl }],
      ['meta', { property: 'og:url', content: pageUrl }],
      ['meta', { property: 'og:title', content: pageTitle }],
      ['meta', { property: 'og:description', content: pageDesc }],
      ['meta', { property: 'og:locale', content: isPt ? 'pt_BR' : 'en_US' }],
      ['meta', { property: 'og:locale:alternate', content: isPt ? 'en_US' : 'pt_BR' }],
      ['meta', { name: 'twitter:title', content: pageTitle }],
      ['meta', { name: 'twitter:description', content: pageDesc }]
    );
  },

  themeConfig: {
    logo: { src: '/assets/logo.png', alt: 'NXGuard Logo' },
    siteTitle: 'NXGuard',
    search: {
      provider: 'local'
    },
    socialLinks: [
      { icon: 'github', link: 'https://github.com/liberatti/nxguard' }
    ]
  },

  locales: {
    root: {
      label: 'English',
      lang: 'en-US',
      title: 'NXGuard',
      description: 'Enterprise API Gateway, Reverse Proxy & Web Application Firewall',
      themeConfig: {
        nav: [
          { text: 'Home', link: '/' },
          { text: 'User Guide', link: '/guide/getting-started' },
          { text: 'Releases', link: 'https://github.com/liberatti/nxguard/releases' },
          { text: 'Sponsor', link: 'https://github.com/sponsors/liberatti' }
        ],
        sidebar: {
          '/guide/': [
            {
              text: 'Getting Started',
              items: [
                { text: 'Introduction & Quick Start', link: '/guide/getting-started' },
                { text: 'System Overview & Cluster', link: '/guide/cluster-overview' }
              ]
            },
            {
              text: 'Traffic & Gateway',
              items: [
                { text: 'Services & Routing', link: '/guide/services' },
                { text: 'Upstreams & Certificates', link: '/guide/upstreams-certificates' }
              ]
            },
            {
              text: 'Security & WAF',
              items: [
                { text: 'Sensors & Threat Policies', link: '/guide/sensors' },
                { text: 'Rule Categories & AI Review', link: '/guide/rule-categories' }
              ]
            },
            {
              text: 'Observability & Admin',
              items: [
                { text: 'Observability & Kibana SIEM', link: '/guide/observability-siem' },
                { text: 'Settings, Audit & Rollback', link: '/guide/settings-audit' },
                { text: 'Benchmarks & Validation', link: '/guide/benchmarks' }
              ]
            }
          ]
        },
        footer: {
          message: 'Released under the Apache-2.0 License.',
          copyright: 'Copyright © 2026 NXGuard — Gustavo Liberatti'
        }
      }
    },

    pt: {
      label: 'Português',
      lang: 'pt-BR',
      link: '/pt/',
      title: 'NXGuard',
      description: 'API Gateway Corporativo, Proxy Reverso & Web Application Firewall',
      themeConfig: {
        nav: [
          { text: 'Início', link: '/pt/' },
          { text: 'Guia do Usuário', link: '/pt/guide/getting-started' },
          { text: 'Releases', link: 'https://github.com/liberatti/nxguard/releases' },
          { text: 'Patrocinar', link: 'https://github.com/sponsors/liberatti' }
        ],
        sidebar: {
          '/pt/guide/': [
            {
              text: 'Primeiros Passos',
              items: [
                { text: 'Introdução & Início Rápido', link: '/pt/guide/getting-started' },
                { text: 'System Overview & Cluster', link: '/pt/guide/cluster-overview' }
              ]
            },
            {
              text: 'Tráfego & Gateway',
              items: [
                { text: 'Serviços & Roteamento', link: '/pt/guide/services' },
                { text: 'Upstreams & Certificados', link: '/pt/guide/upstreams-certificates' }
              ]
            },
            {
              text: 'Segurança & WAF',
              items: [
                { text: 'Sensores & Políticas', link: '/pt/guide/sensors' },
                { text: 'Categorias de Regras & IA', link: '/pt/guide/rule-categories' }
              ]
            },
            {
              text: 'Observabilidade & Admin',
              items: [
                { text: 'Observabilidade & Kibana SIEM', link: '/pt/guide/observability-siem' },
                { text: 'Configurações, Auditoria & Rollback', link: '/pt/guide/settings-audit' },
                { text: 'Benchmarks & Validação', link: '/pt/guide/benchmarks' }
              ]
            }
          ]
        },
        outlineTitle: 'Nesta página',
        docFooter: {
          prev: 'Anterior',
          next: 'Próximo'
        },
        returnToTopLabel: 'Voltar ao topo',
        sidebarMenuLabel: 'Menu',
        darkModeSwitchLabel: 'Tema',
        langMenuLabel: 'Idioma',
        footer: {
          message: 'Distribuído sob a licença Apache-2.0.',
          copyright: 'Copyright © 2026 NXGuard — Gustavo Liberatti'
        }
      }
    }
  }
});
