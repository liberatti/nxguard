import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCardModule } from '@angular/material/card';
import { MatTabsModule } from '@angular/material/tabs';
import { MatDividerModule } from '@angular/material/divider';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatMenuModule } from '@angular/material/menu';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import packageJson from '../../package.json';

interface FeatureItem {
  icon: string;
  titleKey: string;
  badgeKey: string;
  descriptionKey: string;
}

interface ScreenshotItem {
  id: string;
  icon: string;
  routePath: string;
  titleKey: string;
  subtitleKey: string;
  image: string;
  descriptionKey: string;
}

interface MetricItem {
  icon: string;
  labelKey: string;
  valueKey: string;
  captionKey: string;
}

interface LanguageOption {
  code: string;
  labelKey: string;
  short: string;
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    MatButtonModule,
    MatIconModule,
    MatCardModule,
    MatTabsModule,
    MatDividerModule,
    MatTooltipModule,
    MatMenuModule,
    TranslatePipe,
    TranslateDirective
  ],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css'
})
export class AppComponent {
  private readonly translate = inject(TranslateService);

  readonly title = 'NXGuard';
  readonly version = `${packageJson.version}`;
  readonly currentYear = new Date().getFullYear();

  readonly supportedLanguages: LanguageOption[] = [
    { code: 'en_US', labelKey: 'PAGES.NAV.LANG_EN', short: 'EN' },
    { code: 'pt_BR', labelKey: 'PAGES.NAV.LANG_PT', short: 'PT' }
  ];

  get currentLang(): string {
    return this.translate.currentLang() || (typeof window !== 'undefined' && localStorage.getItem('lang')) || 'en_US';
  }

  get currentLanguageOption(): LanguageOption {
    return this.supportedLanguages.find(l => l.code === this.currentLang) || this.supportedLanguages[0];
  }

  switchLanguage(langCode: string): void {
    this.translate.use(langCode);
    if (typeof window !== 'undefined') {
      localStorage.setItem('lang', langCode);
    }
  }

  readonly heroChips: string[] = [
    'PAGES.HERO.CHIP_LICENSE',
    'PAGES.HERO.CHIP_DOCKER',
    'PAGES.HERO.CHIP_RPM',
    'PAGES.HERO.CHIP_OWASP',
    'PAGES.HERO.CHIP_AI'
  ];

  readonly metrics: MetricItem[] = [
    {
      icon: 'policy',
      labelKey: 'PAGES.METRICS.CRS.LABEL',
      valueKey: 'PAGES.METRICS.CRS.VALUE',
      captionKey: 'PAGES.METRICS.CRS.CAPTION'
    },
    {
      icon: 'speed',
      labelKey: 'PAGES.METRICS.LATENCY.LABEL',
      valueKey: 'PAGES.METRICS.LATENCY.VALUE',
      captionKey: 'PAGES.METRICS.LATENCY.CAPTION'
    },
    {
      icon: 'memory',
      labelKey: 'PAGES.METRICS.ENGINE.LABEL',
      valueKey: 'PAGES.METRICS.ENGINE.VALUE',
      captionKey: 'PAGES.METRICS.ENGINE.CAPTION'
    },
    {
      icon: 'database',
      labelKey: 'PAGES.METRICS.ANALYTICS.LABEL',
      valueKey: 'PAGES.METRICS.ANALYTICS.VALUE',
      captionKey: 'PAGES.METRICS.ANALYTICS.CAPTION'
    }
  ];

  readonly features: FeatureItem[] = [
    {
      icon: 'shield',
      titleKey: 'PAGES.FEATURES.MODSECURITY.TITLE',
      badgeKey: 'PAGES.FEATURES.MODSECURITY.BADGE',
      descriptionKey: 'PAGES.FEATURES.MODSECURITY.DESCRIPTION'
    },
    {
      icon: 'bolt',
      titleKey: 'PAGES.FEATURES.LUAJIT.TITLE',
      badgeKey: 'PAGES.FEATURES.LUAJIT.BADGE',
      descriptionKey: 'PAGES.FEATURES.LUAJIT.DESCRIPTION'
    },
    {
      icon: 'hub',
      titleKey: 'PAGES.FEATURES.IPXA.TITLE',
      badgeKey: 'PAGES.FEATURES.IPXA.BADGE',
      descriptionKey: 'PAGES.FEATURES.IPXA.DESCRIPTION'
    },
    {
      icon: 'auto_awesome',
      titleKey: 'PAGES.FEATURES.AI.TITLE',
      badgeKey: 'PAGES.FEATURES.AI.BADGE',
      descriptionKey: 'PAGES.FEATURES.AI.DESCRIPTION'
    },
    {
      icon: 'history',
      titleKey: 'PAGES.FEATURES.AUDIT.TITLE',
      badgeKey: 'PAGES.FEATURES.AUDIT.BADGE',
      descriptionKey: 'PAGES.FEATURES.AUDIT.DESCRIPTION'
    },
    {
      icon: 'analytics',
      titleKey: 'PAGES.FEATURES.DUCKDB.TITLE',
      badgeKey: 'PAGES.FEATURES.DUCKDB.BADGE',
      descriptionKey: 'PAGES.FEATURES.DUCKDB.DESCRIPTION'
    },
    {
      icon: 'cloud_sync',
      titleKey: 'PAGES.FEATURES.ELASTICSEARCH.TITLE',
      badgeKey: 'PAGES.FEATURES.ELASTICSEARCH.BADGE',
      descriptionKey: 'PAGES.FEATURES.ELASTICSEARCH.DESCRIPTION'
    },
    {
      icon: 'verified_user',
      titleKey: 'PAGES.FEATURES.ACME.TITLE',
      badgeKey: 'PAGES.FEATURES.ACME.BADGE',
      descriptionKey: 'PAGES.FEATURES.ACME.DESCRIPTION'
    },
    {
      icon: 'alt_route',
      titleKey: 'PAGES.FEATURES.ROUTING.TITLE',
      badgeKey: 'PAGES.FEATURES.ROUTING.BADGE',
      descriptionKey: 'PAGES.FEATURES.ROUTING.DESCRIPTION'
    }
  ];

  readonly screenshots: ScreenshotItem[] = [
    {
      id: 'dashboard',
      icon: 'space_dashboard',
      routePath: '/nxg/dashboard',
      titleKey: 'PAGES.SCREENSHOTS.DASHBOARD.TITLE',
      subtitleKey: 'PAGES.SCREENSHOTS.DASHBOARD.SUBTITLE',
      image: 'assets/dashboard.png',
      descriptionKey: 'PAGES.SCREENSHOTS.DASHBOARD.DESCRIPTION'
    },
    {
      id: 'transactions',
      icon: 'receipt_long',
      routePath: '/nxg/transaction',
      titleKey: 'PAGES.SCREENSHOTS.TRANSACTIONS.TITLE',
      subtitleKey: 'PAGES.SCREENSHOTS.TRANSACTIONS.SUBTITLE',
      image: 'assets/transactions.png',
      descriptionKey: 'PAGES.SCREENSHOTS.TRANSACTIONS.DESCRIPTION'
    },
    {
      id: 'raw-inspection',
      icon: 'data_object',
      routePath: '/nxg/transaction/inspect/raw',
      titleKey: 'PAGES.SCREENSHOTS.RAW_INSPECTION.TITLE',
      subtitleKey: 'PAGES.SCREENSHOTS.RAW_INSPECTION.SUBTITLE',
      image: 'assets/transaction-raw.png',
      descriptionKey: 'PAGES.SCREENSHOTS.RAW_INSPECTION.DESCRIPTION'
    },
    {
      id: 'rule-details',
      icon: 'gpp_maybe',
      routePath: '/nxg/transaction/inspect/rules',
      titleKey: 'PAGES.SCREENSHOTS.RULE_DETAILS.TITLE',
      subtitleKey: 'PAGES.SCREENSHOTS.RULE_DETAILS.SUBTITLE',
      image: 'assets/transaction-rule-raw.png',
      descriptionKey: 'PAGES.SCREENSHOTS.RULE_DETAILS.DESCRIPTION'
    }
  ];

  readonly composeCode = `services:
  nxguard:
    image: liberatti/nxguard:latest
    restart: unless-stopped
    depends_on:
      - ipxa
    environment:
      NXGUARD_ROLE: "main"
      NGINX_WORKER_PROCESSES: "auto"
      JWT_SECRET_KEY: "replace-with-a-strong-random-secret"
      TZ: "UTC"
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
    tmpfs:
      - /opt/nxguard/temp:rw,noexec,nosuid,size=64m,mode=1777
      - /opt/nxguard/logs:rw,noexec,nosuid,size=128m,mode=1777
    ports:
      - "5000:5000"     # Management Console & API
      - "80:80"         # HTTP Gateway
      - "443:443"       # HTTPS Gateway
    volumes:
      - nxguard_data:/data
    deploy:
      resources:
        limits:
          memory: 2G

  ipxa:
    image: liberatti/ipxa:latest
    restart: unless-stopped
    environment:
      LOGLEVEL: "INFO"
      TZ: "UTC"
    volumes:
      - ipxa_data:/data
    deploy:
      resources:
        limits:
          memory: 512M

volumes:
  nxguard_data:
  ipxa_data:`;

  readonly gotestwafCode = `docker run --rm \\
  --shm-size=2g \\
  --add-host localhost:host-gateway \\
  -v "\${PWD}:/app/reports" \\
  wallarm/gotestwaf \\
  --addDebugHeader \\
  --url=http://localhost:8080/ipxa/ \\
  --blockStatusCodes=403 \\
  --reportFormat=html \\
  --noEmailReport \\
  --nonBlockedAsPassed`;

  copiedCompose = false;
  copiedGotestwaf = false;

  copyCompose(): void {
    navigator.clipboard.writeText(this.composeCode).then(() => {
      this.copiedCompose = true;
      setTimeout(() => (this.copiedCompose = false), 2000);
    });
  }

  copyGotestwaf(): void {
    navigator.clipboard.writeText(this.gotestwafCode).then(() => {
      this.copiedGotestwaf = true;
      setTimeout(() => (this.copiedGotestwaf = false), 2000);
    });
  }
}
