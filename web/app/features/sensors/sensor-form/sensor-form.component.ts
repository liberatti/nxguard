import { Component, OnInit, ViewChild, AfterViewInit, ChangeDetectorRef } from '@angular/core';
import { FormControl, FormGroup, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginator, MatPaginatorModule } from '@angular/material/paginator';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { RuleCategory, SecRule, Sensor } from 'app/models/sensor';
import { Feed } from 'app/models/feed';
import { NotificationService } from 'app/services/notification.service';
import { OAuthService } from 'app/services/oauth.service';
import { FeedService } from 'app/services/feed.service';
import { ConfigService } from 'app/services/config.service';
import { RuleCategoryService, SensorService } from 'app/services/sensor.service';
import { CommonModule } from '@angular/common';
import { MatStepperModule } from '@angular/material/stepper';
import { MatExpansionModule } from '@angular/material/expansion';
import { RuleFormDialogComponent } from 'app/shared/components/rule-form-dialog/rule-form-dialog.component';
import { SensorGeoipDialogComponent } from 'app/features/sensors/dialogs/sensor-geoip-dialog/sensor-geoip-dialog.component';
import { SensorRblDialogComponent } from 'app/features/sensors/dialogs/sensor-rbl-dialog/sensor-rbl-dialog.component';
import { SensorBypassDialogComponent } from 'app/features/sensors/dialogs/sensor-bypass-dialog/sensor-bypass-dialog.component';
import { RblThreatService, RblProviderInfo } from 'app/services/rbl-threat.service';
import { BypassFeedService, BypassFeedInfo } from 'app/services/bypass-feed.service';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';

@Component({
    selector: 'app-sensor-form',
    standalone: true,
    imports: [
        RouterModule,
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        TranslatePipe,
        MatIconModule,
        MatButtonModule,
        MatCardModule,
        MatInputModule,
        MatTableModule,
        MatSortModule,
        MatTooltipModule,
        MatSelectModule,
        MatPaginatorModule,
        MatSlideToggleModule,
        MatCheckboxModule,
        MatFormFieldModule,
        MatChipsModule,
        MatExpansionModule,
        MatDialogModule,
        MatStepperModule
    ],
    templateUrl: './sensor-form.component.html',
    styleUrl: './sensor-form.component.css'
})
export class SensorFormComponent implements OnInit, AfterViewInit {
    isAddMode: boolean;
    submitted = false;
    _categories: RuleCategory[] = [];
    _rbl_feeds: Feed[] = [];
    _bypass_feeds: Feed[] = [];
    ipxaEnabled = false;
    _allowed_http_versions: string[] = [
        'HTTP/1.0', 'HTTP/1.1', 'HTTP/2', 'HTTP/2.0'
    ];
    ruleDC: string[] = ['code', 'severity', 'msg', 'actionSummary', 'action'];
    ruleDS: MatTableDataSource<SecRule>;
    ruleCH: number[] = [];
    selectedCategory: string | null = null;
    ruleSearchQuery: string = '';
    geoSearchQuery: string = '';
    pageSizeOptions: number[] = [10, 15, 25, 50, 100];

    @ViewChild(MatPaginator) paginator!: MatPaginator;
    @ViewChild(MatSort) sort!: MatSort;

    form = new FormGroup({
        _id: new FormControl<string>(''),
        name: new FormControl<string>('', {
            validators: [
                Validators.required,
                Validators.minLength(4),
            ],
        }),
        description: new FormControl<string>(''),
        categories: new FormControl<Array<string>>([]),
        exclusions: new FormControl<Array<number>>([]),
        security: new FormGroup({
            geo_codes: new FormControl<string[]>([]),
            reputation: new FormControl<string[]>([]),
            trusted: new FormControl<string[]>([])
        }),
        inspection: new FormGroup({
            level: new FormControl<number>(1),
            score: new FormGroup({
                inbound: new FormControl<number>(5),
                outbound: new FormControl<number>(4)
            }),
            variables: new FormGroup({
                allowed_http_versions: new FormControl<string[] | string>([
                    'HTTP/1.0', 'HTTP/1.1', 'HTTP/2', 'HTTP/2.0'
                ]),
                max_file_size: new FormControl<number>(26214400),
                restricted_extensions: new FormControl<string[] | string>([
                    '.asa/', '.asax/', '.ascx/', '.axd/', '.backup/', '.bak/', '.bat/', '.cdx/', '.cer/',
                    '.cfg/', '.cmd/', '.com/', '.config/', '.conf/', '.cs/', '.csproj/', '.csr/', '.dat/',
                    '.db/', '.dbf/', '.dll/', '.dos/', '.htr/', '.htw/', '.ida/', '.idc/', '.idq/',
                    '.inc/', '.ini/', '.key/', '.licx/', '.lnk/', '.log/', '.mdb/', '.old/', '.pass/',
                    '.pdb/', '.pol/', '.printer/', '.pwd/', '.rdb/', '.resources/', '.resx/', '.sql/',
                    '.swp/', '.sys/', '.vb/', '.vbs/', '.vbproj/', '.vsdisco/', '.webinfo/', '.xsd/', '.xsx/'
                ]),
                max_num_args: new FormControl<number>(255),
                arg_name_length: new FormControl<number>(100),
                arg_length: new FormControl<number>(2000),
                json_depth_limit: new FormControl<number>(512)
            })
        })
    });

    constructor(
        private notificationService: NotificationService,
        private route: ActivatedRoute,
        private router: Router,
        private sensorService: SensorService,
        private configService: ConfigService,
        private ruleCatService: RuleCategoryService,
        private feedService: FeedService,
        private dialog: MatDialog,
        private rblThreatService: RblThreatService,
        private bypassFeedService: BypassFeedService,
        private translate: TranslateService,
        private cdr: ChangeDetectorRef,
        protected oauth: OAuthService
    ) {
        this.isAddMode = false;
        this.ruleDS = new MatTableDataSource<SecRule>;
    }

    ngOnInit(): void {
        const { id } = this.route.snapshot.params;
        const cloneId = this.route.snapshot.queryParams['clone'] || null;
        this.isAddMode = !id;

        if (!this.oauth.isRole('superuser')) {
            this.form.disable();
        }

        const loadId = id || cloneId;
        if (loadId) {
            this.sensorService.getById(String(loadId)).subscribe((data: Sensor) => {
                if (data.categories && Array.isArray(data.categories)) {
                    data.categories = data.categories.map(c => this.getCategoryName(c)).filter(Boolean);
                }
                const isCloning = !id && !!cloneId;
                this.form.patchValue({
                    ...data,
                    _id: isCloning ? '' : data._id,
                    name: isCloning ? `${data.name}-custom` : data.name,
                });
                if (data.categories && data.categories.length > 0) {
                    this.onSelectCategory(data.categories[0]);
                }
            });
        }

        this.getCategories(null);
        this.loadIpxaIntegrationStatus();
        this.feedService.get_by_type('reputation').subscribe((data: any) => {
            this._rbl_feeds = Array.isArray(data) ? data : (data?.data || []);
        });
        this.feedService.get_by_type('bypass').subscribe((data: any) => {
            this._bypass_feeds = Array.isArray(data) ? data : (data?.data || []);
        });
    }

    private loadIpxaIntegrationStatus(): void {
        this.configService.isIpxaEnabled(this.oauth.isRole('superuser')).subscribe(enabled => {
            this.ipxaEnabled = enabled;
            this.cdr.markForCheck();
        });
    }

    ngAfterViewInit(): void {
        this.ruleDS.paginator = this.paginator;
        this.ruleDS.sort = this.sort;
    }

    getGeoCodes(): string[] {
        return (this.form.get('security.geo_codes')?.value as string[]) || [];
    }

    getFilteredGeoCodes(): string[] {
        const list = this.getGeoCodes();
        if (!this.geoSearchQuery) return list;
        const q = this.geoSearchQuery.toLowerCase();
        return list.filter(item => item.toLowerCase().includes(q));
    }

    getReputation(): string[] {
        return (this.form.get('security.reputation')?.value as string[]) || [];
    }

    getTrusted(): string[] {
        return (this.form.get('security.trusted')?.value as string[]) || [];
    }

    onClearAllBlock(): void {
        this.form.get('security.reputation')?.setValue([]);
        this.form.markAsTouched();
    }

    onClearAllPermit(): void {
        this.form.get('security.trusted')?.setValue([]);
        this.form.markAsTouched();
    }

    onClearAllGeo(): void {
        this.form.get('security.geo_codes')?.setValue([]);
        this.form.markAsTouched();
    }

    openGeoipDialog(): void {
        const dialogRef = this.dialog.open(SensorGeoipDialogComponent, {
            data: {
                sensorId: this.form.value._id || this.route.snapshot.params['id'],
                sensorName: this.form.value.name || 'Sensor GeoIP',
                geo_codes: this.getGeoCodes(),
                editable: true
            },
            width: '800px',
            maxWidth: '95vw',
            maxHeight: '90vh'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && result.updated && result.geo_codes) {
                this.form.get('security.geo_codes')?.setValue(result.geo_codes);
                this.form.markAsTouched();
            }
        });
    }

    openRblDialog(): void {
        const dialogRef = this.dialog.open(SensorRblDialogComponent, {
            data: {
                sensorId: this.form.value._id || this.route.snapshot.params['id'],
                sensorName: this.form.value.name || 'Sensor RBL',
                reputation: this.getReputation(),
                availableFeeds: this._rbl_feeds.map(f => f.name || f._id || ''),
                editable: true
            },
            width: '800px',
            maxWidth: '95vw',
            maxHeight: '90vh'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && result.updated && result.reputation) {
                this.form.get('security.reputation')?.setValue(result.reputation);
                this.form.markAsTouched();
            }
        });
    }

    openBypassDialog(): void {
        const dialogRef = this.dialog.open(SensorBypassDialogComponent, {
            data: {
                sensorId: this.form.value._id || this.route.snapshot.params['id'],
                sensorName: this.form.value.name || 'Sensor ByPass',
                trusted: this.getTrusted(),
                availableFeeds: this._bypass_feeds.map(f => f.name || f._id || ''),
                editable: true
            },
            width: '800px',
            maxWidth: '95vw',
            maxHeight: '90vh'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && result.updated && result.trusted) {
                this.form.get('security.trusted')?.setValue(result.trusted);
                this.form.markAsTouched();
            }
        });
    }

    getProviderInfo(providerName: string): RblProviderInfo {
        return this.rblThreatService.getProviderInfo(providerName);
    }

    getBypassInfo(feedName: string): BypassFeedInfo {
        return this.bypassFeedService.getFeedInfo(feedName);
    }

    onSave() {
        this.submitted = true;
        if (this.form.status === "INVALID") {
            return;
        }

        const payload = { ...this.form.value } as Sensor;
        if (payload.categories && Array.isArray(payload.categories)) {
            payload.categories = payload.categories.map(c => this.getCategoryName(c)).filter(Boolean);
        }

        if (this.isAddMode) {
            delete payload._id;
            this.sensorService.save(payload).subscribe(() => {
                this.translate.stream('SENSOR.SAVED_SUCCESS').subscribe(msg => this.notificationService.openSnackBar(msg));
                this.router.navigate(['/sensors']);
            });
        } else {
            this.sensorService.update(String(payload._id), payload).subscribe(() => {
                this.translate.stream('SENSOR.UPDATED_SUCCESS').subscribe(msg => this.notificationService.openSnackBar(msg));
                this.router.navigate(['/sensors']);
            });
        }
    }

    isRuleSelected(code: number): boolean {
        return this.ruleCH.includes(code);
    }

    selectRule(checked: boolean, code: number) {
        if (checked) {
            this.ruleCH.push(code);
        } else {
            let idx = this.ruleCH.indexOf(code);
            if (idx >= 0) this.ruleCH.splice(idx, 1);
        }
    }

    selectAllRules(checked: boolean) {
        if (checked) {
            for (let i = 0; i < this.ruleDS.data.length; i++) {
                if (!this.ruleCH.includes(this.ruleDS.data[i].code)) {
                    this.ruleCH.push(this.ruleDS.data[i].code);
                }
            }
        } else {
            this.ruleCH = [];
        }
    }

    onAddBlock(event: any, selectRef?: any): void {
        let val = event.value;
        if (typeof val === 'object' && val) val = val.name || val._id;
        let list = [...this.getReputation()];
        if (val && !list.includes(val)) {
            list.push(val);
            this.form.get('security.reputation')?.setValue(list);
            this.form.markAsTouched();
        }
        if (selectRef) {
            selectRef.value = null;
        }
    }

    onAddPermit(event: any, selectRef?: any): void {
        let val = event.value;
        if (typeof val === 'object' && val) val = val.name || val._id;
        let list = [...this.getTrusted()];
        if (val && !list.includes(val)) {
            list.push(val);
            this.form.get('security.trusted')?.setValue(list);
            this.form.markAsTouched();
        }
        if (selectRef) {
            selectRef.value = null;
        }
    }

    onRemovePermit(keyword: string): void {
        let list = [...this.getTrusted()];
        let index = list.indexOf(keyword);
        if (index >= 0) {
            list.splice(index, 1);
            this.form.get('security.trusted')?.setValue(list);
        }
        this.form.markAsTouched();
    }

    onRemoveBlock(keyword: string): void {
        let list = [...this.getReputation()];
        let index = list.indexOf(keyword);
        if (index >= 0) {
            list.splice(index, 1);
            this.form.get('security.reputation')?.setValue(list);
            this.form.markAsTouched();
        }
    }

    onRemoveGeo(keyword: string): void {
        let list = [...this.getGeoCodes()];
        let index = list.indexOf(keyword);
        if (index >= 0) {
            list.splice(index, 1);
            this.form.get('security.geo_codes')?.setValue(list);
        }
    }

    getVariableList(field: string): string[] {
        const varsGroup = this.form.get('inspection.variables') as FormGroup;
        const val: any = varsGroup?.get(field)?.value;
        if (!val) return [];
        if (Array.isArray(val)) return val as string[];
        if (typeof val === 'string') {
            const str: string = val;
            return str.trim().split(/\s+/).filter((x: string) => x.length > 0);
        }
        return [];
    }

    filterActiveVariable(options: string[], field: string): string[] {
        if (!options) return [];
        const current = this.getVariableList(field);
        return options.filter(item => !current.includes(item));
    }

    onAddVariableItem(field: string, event: any): void {
        const val = event.value as string;
        const list = [...this.getVariableList(field)];
        if (val && !list.includes(val)) {
            list.push(val);
            const varsGroup = this.form.get('inspection.variables') as FormGroup;
            varsGroup?.get(field)?.setValue(list);
            this.form.markAsTouched();
        }
    }

    onAddRestrictedExtension(input: HTMLInputElement): void {
        const raw = (input?.value || '').trim();
        if (!raw) {
            return;
        }
        const tokens = raw.split(/[\s,]+/).map(t => t.trim()).filter(Boolean);
        const list = [...this.getVariableList('restricted_extensions')];
        let changed = false;
        for (const token of tokens) {
            if (!list.includes(token)) {
                list.push(token);
                changed = true;
            }
        }
        if (changed) {
            const varsGroup = this.form.get('inspection.variables') as FormGroup;
            varsGroup?.get('restricted_extensions')?.setValue(list);
            this.form.markAsTouched();
        }
        input.value = '';
    }

    onRemoveVariableItem(field: string, item: string): void {
        const list = [...this.getVariableList(field)];
        const index = list.indexOf(item);
        if (index >= 0) {
            list.splice(index, 1);
            const varsGroup = this.form.get('inspection.variables') as FormGroup;
            varsGroup?.get(field)?.setValue(list);
            this.form.markAsTouched();
        }
    }

    getCategories(event: any) {
        if (event === null) {
            this.ruleCatService.getByPhases().subscribe((data: any) => {
                this._categories = Array.isArray(data) ? data : (data?.data || []);
            });
        } else {
            const name = event?.target?.value || '';
            if (name) {
                this.ruleCatService.getByNameAndPhases(name, []).subscribe((data: any) => {
                    this._categories = Array.isArray(data) ? data : (data?.data || []);
                });
            } else {
                this.ruleCatService.getByPhases().subscribe((data: any) => {
                    this._categories = Array.isArray(data) ? data : (data?.data || []);
                });
            }
        }
    }

    getCategoryName(cat: any): string {
        if (!cat) return '';
        if (typeof cat === 'object') return cat.name || cat._id || '';
        if (typeof cat === 'string') {
            const trimmed = cat.trim();
            if ((trimmed.startsWith('{') && trimmed.endsWith('}')) || (trimmed.startsWith('(') && trimmed.endsWith(')'))) {
                const match = trimmed.match(/'name':\s*'([^']+)'|"name":\s*"([^"]+)"/);
                if (match) return match[1] || match[2];
            }
            return trimmed;
        }
        return String(cat);
    }

    onAddCategory(event: any): void {
        let val = this.getCategoryName(event.value);
        let cats = (this.form.value.categories || []).map(c => this.getCategoryName(c));
        if (val && !cats.includes(val)) {
            cats.push(val);
            this.form.patchValue({ categories: cats });
            if (!this.selectedCategory) {
                this.onSelectCategory(val);
            }
        }
    }

    normalizeRule(rule: any): SecRule {
        const raw = rule.raw || '';

        // Extract Severity
        if (!rule.severity && raw) {
            const match = raw.match(/severity:\s*(?:'([^']*)'|"([^"]*)"|([A-Za-z0-9_]+))/i);
            if (match) {
                rule.severity = (match[1] || match[2] || match[3] || '').toUpperCase();
            }
        }

        // Extract Description / Message
        if (!rule.msg && raw) {
            const match = raw.match(/msg:\s*(?:'([^']*)'|"([^"]*)")/i);
            if (match) {
                rule.msg = match[1] || match[2];
            }
        }

        // Fallback description for control/gate rules (e.g. skipAfter gate rules)
        if (!rule.msg) {
            if (raw.includes('skipAfter:')) {
                rule.msg = 'Paranoia level skip gate / Rule engine flow control';
            } else if (rule.comment) {
                rule.msg = rule.comment;
            }
        }

        // Extract Tags
        if ((!rule.tags || !rule.tags.length) && raw) {
            const tagMatches = [...raw.matchAll(/tag:\s*(?:'([^']*)'|"([^"]*)")/gi)];
            rule.tags = tagMatches.map(m => m[1] || m[2]).filter(Boolean);
        }

        // Standardize severity case
        if (rule.severity) {
            rule.severity = rule.severity.toUpperCase();
        }

        return rule;
    }

    onSelectCategory(cat_name: any): void {
        const cleanName = this.getCategoryName(cat_name);
        if (!cleanName) return;
        this.selectedCategory = cleanName;
        this.ruleCatService.getBySingleName(cleanName).subscribe((data: any) => {
            if (!data) return;
            const categoryData = data.data || data;
            const rawRuleList = Array.isArray(categoryData) ? categoryData : (categoryData.rules || []);
            const normalizedList = rawRuleList.map((r: any) => this.normalizeRule({ ...r }));
            this.ruleDS.data = normalizedList;
            if (this.paginator) {
                this.ruleDS.paginator = this.paginator;
            }
            if (this.sort) {
                this.ruleDS.sort = this.sort;
            }
            this.setupRuleFilterPredicate();
            if (this.ruleSearchQuery) {
                this.applyRuleFilter();
            }
            this.ruleCH = [];
        });
    }

    setupRuleFilterPredicate(): void {
        this.ruleDS.filterPredicate = (data: SecRule, filter: string) => {
            const term = (filter || '').trim().toLowerCase();
            if (!term) return true;
            const codeStr = String(data.code || '');
            const msgStr = (data.msg || '').toLowerCase();
            const sevStr = (data.severity || '').toLowerCase();
            const actionStr = (data.action || '').toLowerCase();
            const tagsStr = (data.tags || []).join(' ').toLowerCase();
            return (
                codeStr.includes(term) ||
                msgStr.includes(term) ||
                sevStr.includes(term) ||
                actionStr.includes(term) ||
                tagsStr.includes(term)
            );
        };
    }

    applyRuleFilter(): void {
        this.setupRuleFilterPredicate();
        this.ruleDS.filter = (this.ruleSearchQuery || '').trim().toLowerCase();
        if (this.ruleDS.paginator) {
            this.ruleDS.paginator.firstPage();
        }
    }

    clearRuleFilter(): void {
        this.ruleSearchQuery = '';
        this.applyRuleFilter();
    }

    openRuleDetails(rule: SecRule): void {
        this.dialog.open(RuleFormDialogComponent, {
            data: {
                rule,
                mode: 'view'
            },
            width: '820px',
            maxWidth: '92vw'
        });
    }

    getSeverityClass(severity?: string): string {
        switch ((severity || '').toUpperCase()) {
            case 'CRITICAL':
            case 'EMERGENCY':
            case 'ALERT':
                return 'critical';
            case 'ERROR':
            case 'HIGH':
                return 'high';
            case 'WARNING':
            case 'MEDIUM':
                return 'medium';
            case 'NOTICE':
            case 'LOW':
                return 'low';
            case 'INFO':
            case 'DEBUG':
            default:
                return 'info';
        }
    }

    onRemoveCategory(keyword: any): void {
        const cleanKeyword = this.getCategoryName(keyword);
        if (this.form.value.categories != null) {
            const currentCats = this.form.value.categories.map(c => this.getCategoryName(c));
            let index = currentCats.indexOf(cleanKeyword);
            if (index >= 0) {
                currentCats.splice(index, 1);
                this.form.patchValue({ categories: currentCats });
                if (this.selectedCategory === cleanKeyword) {
                    if (currentCats.length > 0) {
                        this.onSelectCategory(currentCats[0]);
                    } else {
                        this.selectedCategory = null;
                        this.ruleDS.data = [];
                    }
                }
            }
        }
    }

    isRuleActive(code: number) {
        let exclusions = (this.form.value.exclusions as Array<number>) || [];
        return !exclusions.includes(code);
    }

    onRuleCheck(checked: boolean, code: number) {
        let exclusions = (this.form.value.exclusions as Array<number>) || [];
        if (checked) {
            let idx = exclusions.indexOf(code);
            if (idx >= 0) exclusions.splice(idx, 1);
        } else {
            if (!exclusions.includes(code)) {
                exclusions.push(code);
            }
        }
        this.form.get('exclusions')?.reset(exclusions);
    }

    filterActiveCategory(arr1: Array<any>, arr2: Array<any> | null | undefined): Array<any> {
        if (!arr1 || !Array.isArray(arr1)) return [];
        const usedNames = (arr2 && Array.isArray(arr2)) ? arr2.map(itemB => this.getCategoryName(itemB)) : [];
        return arr1.filter(itemA => {
            const nameA = this.getCategoryName(itemA);
            return nameA && !usedNames.includes(nameA);
        });
    }

    filterActiveFeed(feeds: Array<Feed>, used: Array<string> | null | undefined): Array<Feed> {
        if (!feeds || !Array.isArray(feeds)) return [];
        const usedList = used && Array.isArray(used) ? used : [];
        return feeds.filter((a: Feed) =>
            a && !usedList.includes(a.name) && !usedList.includes(a._id)
        );
    }

    compareFn(object1: any, object2: any) {
        if (!object1 || !object2) return object1 === object2;
        return (object1._id || object1) === (object2._id || object2);
    }
}
