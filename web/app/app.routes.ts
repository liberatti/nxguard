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
            { path: '', redirectTo: 'security-insights', pathMatch: 'full' },
            {
                path: 'security-insights',
                loadComponent: () =>
                    import('./features/security-insights/security-insights.component').then(
                        m => m.SecurityInsightsComponent
                    ),
            },
            {
                path: 'transactions',
                loadComponent: () =>
                    import('./features/transactions/transaction-list/transaction-list.component').then(
                        m => m.TransactionListComponent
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
                path: 'config',
                loadComponent: () =>
                    import('./features/config/config-form/config-form.component').then(
                        m => m.ConfigFormComponent
                    ),
            },
            {
                path: 'config/audit',
                loadComponent: () =>
                    import('./features/config/config-audit/config-audit.component').then(
                        m => m.ConfigAuditComponent
                    ),
            },

            // Legacy route redirects for backwards compatibility
            { path: 'trn', redirectTo: 'transactions', pathMatch: 'full' },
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
