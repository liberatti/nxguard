import { Routes } from '@angular/router';
import { AdminLayoutComponent } from './layouts/admin-layout/admin-layout.component';
import { PublicLayoutComponent } from './layouts/public-layout/public-layout.component';

export const routes: Routes = [
    {
        path: 'signin',
        component: PublicLayoutComponent,
        children: [
            {
                path: '',
                loadComponent: () =>
                    import('./features/auth/sign-in/sign-in.component').then(m => m.SignInComponent),
            },
        ],
    },
    {
        path: '',
        component: AdminLayoutComponent,
        children: [
            { path: '', redirectTo: 'system-overview', pathMatch: 'full' },
            {
                path: 'system-overview',
                loadComponent: () =>
                    import('./features/system-overview/system-overview.component').then(
                        m => m.SystemOverviewComponent
                    ),
            },
            {
                path: 'security-insights',
                loadComponent: () =>
                    import('./features/security-insights/security-insights.component').then(
                        m => m.SecurityInsightsComponent
                    ),
            },
            {
                path: 'threat-detection',
                loadComponent: () =>
                    import('./features/threat-detection/threat-detection-log/threat-detection-log.component').then(
                        m => m.ThreatDetectionLogComponent
                    ),
            },
            {
                path: 'services',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/services/service-list/service-list.component').then(
                                m => m.ServiceListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/services/service-form/service-form.component').then(
                                m => m.ServiceFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/services/service-form/service-form.component').then(
                                m => m.ServiceFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'users',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/users/user-list/user-list.component').then(
                                m => m.UserListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/users/user-form/user-form.component').then(
                                m => m.UserFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/users/user-form/user-form.component').then(
                                m => m.UserFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'upstreams',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/upstreams/upstream-list/upstream-list.component').then(
                                m => m.UpstreamListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/upstreams/upstream-form/upstream-form.component').then(
                                m => m.UpstreamFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/upstreams/upstream-form/upstream-form.component').then(
                                m => m.UpstreamFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'sensors',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/sensors/sensor-list/sensor-list.component').then(
                                m => m.SensorListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/sensors/sensor-form/sensor-form.component').then(
                                m => m.SensorFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/sensors/sensor-form/sensor-form.component').then(
                                m => m.SensorFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'certificates',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/certificates/certificate-list/certificate-list.component').then(
                                m => m.CertificateListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/certificates/certificate-form/certificate-form.component').then(
                                m => m.CertificateFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/certificates/certificate-form/certificate-form.component').then(
                                m => m.CertificateFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'tls-profiles',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/tls-profiles/tls-profile-list/tls-profile-list.component').then(
                                m => m.TlsProfileListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/tls-profiles/tls-profile-form/tls-profile-form.component').then(
                                m => m.TlsProfileFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/tls-profiles/tls-profile-form/tls-profile-form.component').then(
                                m => m.TlsProfileFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'rule-categories',
                children: [
                    {
                        path: '',
                        loadComponent: () =>
                            import('./features/rule-categories/rule-category-list/rule-category-list.component').then(
                                m => m.RuleCategoryListComponent
                            ),
                    },
                    {
                        path: 'add',
                        loadComponent: () =>
                            import('./features/rule-categories/rule-category-form/rule-category-form.component').then(
                                m => m.RuleCategoryFormComponent
                            ),
                    },
                    {
                        path: 'edit/:id',
                        loadComponent: () =>
                            import('./features/rule-categories/rule-category-form/rule-category-form.component').then(
                                m => m.RuleCategoryFormComponent
                            ),
                    },
                ],
            },
            {
                path: 'account',
                loadComponent: () =>
                    import('./features/account/account-form/account-form.component').then(
                        m => m.AccountFormComponent
                    ),
            },
            {
                path: 'settings',
                loadComponent: () =>
                    import('./features/settings/settings-form/settings-form.component').then(
                        m => m.SettingsFormComponent
                    ),
            },
            {
                path: 'settings/audit',
                loadComponent: () =>
                    import('./features/settings/settings-audit/settings-audit.component').then(
                        m => m.SettingsAuditComponent
                    ),
            },

            // Legacy route redirects for backwards compatibility
            { path: 'trn', redirectTo: 'threat-detection', pathMatch: 'full' },
            { path: 'transactions', redirectTo: 'threat-detection', pathMatch: 'full' },
            { path: 'config', redirectTo: 'settings', pathMatch: 'full' },
            { path: 'config/audit', redirectTo: 'settings/audit', pathMatch: 'full' },
            {
                path: 'service',
                children: [
                    { path: '', redirectTo: '/services', pathMatch: 'full' },
                    { path: 'add', redirectTo: '/services/add', pathMatch: 'full' },
                    { path: 'edit/:id', redirectTo: '/services/edit/:id', pathMatch: 'full' },
                ],
            },
            {
                path: 'ups',
                children: [
                    { path: '', redirectTo: '/upstreams', pathMatch: 'full' },
                    { path: 'add', redirectTo: '/upstreams/add', pathMatch: 'full' },
                    { path: 'edit/:id', redirectTo: '/upstreams/edit/:id', pathMatch: 'full' },
                ],
            },
            {
                path: 'sensor',
                children: [
                    { path: '', redirectTo: '/sensors', pathMatch: 'full' },
                    { path: 'add', redirectTo: '/sensors/add', pathMatch: 'full' },
                    { path: 'edit/:id', redirectTo: '/sensors/edit/:id', pathMatch: 'full' },
                ],
            },
            {
                path: 'certificate',
                children: [
                    { path: '', redirectTo: '/certificates', pathMatch: 'full' },
                    { path: 'add', redirectTo: '/certificates/add', pathMatch: 'full' },
                    { path: 'edit/:id', redirectTo: '/certificates/edit/:id', pathMatch: 'full' },
                ],
            },
            {
                path: 'rulecat',
                children: [
                    { path: '', redirectTo: '/rule-categories', pathMatch: 'full' },
                    { path: 'add', redirectTo: '/rule-categories/add', pathMatch: 'full' },
                    { path: 'edit/:id', redirectTo: '/rule-categories/edit/:id', pathMatch: 'full' },
                ],
            },
        ],
    },
    {
        path: '**',
        redirectTo: 'security-insights',
        pathMatch: 'full',
    },
];
