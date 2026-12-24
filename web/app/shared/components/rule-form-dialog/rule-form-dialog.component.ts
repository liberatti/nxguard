import { Component, Inject, OnDestroy, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { finalize, Subscription } from 'rxjs';
import { AbstractControl, FormControl, FormGroup, FormsModule, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatChipsModule } from '@angular/material/chips';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { Clipboard, ClipboardModule } from '@angular/cdk/clipboard';
import { HighlightModule } from 'ngx-highlightjs';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { AiService, RuleExplainResult } from 'app/services/ai.service';

export interface RuleDialogData {
    rule?: any;
    mode?: 'create' | 'edit' | 'view';
    initialTab?: 'basic' | 'advanced' | 'raw' | 'json';
    categoryPhase?: number;
    categoryScope?: string;
    existingCodes?: number[];
}

export interface ParsedRawSummary {
    code: number | null;
    phase: number | null;
    action: string;
    severity: string;
    scope: string;
    operator: string;
    pattern: string;
    msg: string;
    isValidIdRange: boolean;
}

@Component({
    selector: 'app-rule-form-dialog',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        MatDialogModule,
        MatFormFieldModule,
        MatInputModule,
        MatSelectModule,
        MatButtonModule,
        MatIconModule,
        MatButtonToggleModule,
        MatTooltipModule,
        MatChipsModule,
        MatProgressSpinnerModule,
        MatSnackBarModule,
        ClipboardModule,
        HighlightModule,
        TranslatePipe
    ],
    templateUrl: './rule-form-dialog.component.html',
    styleUrl: './rule-form-dialog.component.css'
})
export class RuleFormDialogComponent implements OnInit, OnDestroy {
    isEdit = false;
    isView = false;
    copied = false;
    editMode: 'basic' | 'advanced' | 'json' = 'basic';
    uploadedAttachmentName: string | null = null;
    readonly aiLoading = signal<boolean>(false);
    readonly aiResult = signal<RuleExplainResult | null>(null);
    readonly aiErrorKey = signal<string | null>(null);
    private aiSub?: Subscription;

    commonScopes: string[] = [
        'REQUEST_URI',
        'ARGS',
        'REQUEST_HEADERS',
        'REQUEST_COOKIES',
        'REQUEST_BODY',
        'REMOTE_ADDR'
    ];

    actionOptions: string[] = ['block', 'deny', 'drop', 'pass', 'allow', 'redirect'];
    severityOptions: string[] = ['CRITICAL', 'ERROR', 'WARNING', 'NOTICE', 'INFO', 'DEBUG'];
    phaseOptions: { value: number; label: string }[] = [
        { value: 1, label: '1 - Request Headers' },
        { value: 2, label: '2 - Request Body' },
        { value: 3, label: '3 - Response Headers' },
        { value: 4, label: '4 - Response Body' },
        { value: 5, label: '5 - Logging' }
    ];
    operatorOptions: string[] = [
        '@rx',
        '@contains',
        '@streq',
        '@pm',
        '@pmFromFile',
        '@ipMatchFromFile',
        '@within',
        '@beginsWith',
        '@endsWith',
        '@eq',
        '@ge',
        '@le',
        '@lt',
        '@gt'
    ];

    form = new FormGroup({
        code: new FormControl<number | null>(null, [
            Validators.required,
            Validators.min(11000),
            Validators.max(11999)
        ]),
        action: new FormControl<string>('block', [Validators.required]),
        phase: new FormControl<number>(2, [Validators.required]),
        severity: new FormControl<string>('INFO'),
        msg: new FormControl<string>(''),
        scope: new FormControl<string>('REQUEST_URI', [Validators.required]),
        operator: new FormControl<string>('@rx'),
        pattern: new FormControl<string>(''),
        tags: new FormControl<string>('custom'),
        comment: new FormControl<string>(''),
        attachment: new FormControl<string | null>(null),
        raw: new FormControl<string>('', [
            (control: AbstractControl): ValidationErrors | null => {
                const raw = String(control.value || '').trim();
                if (!raw) {
                    return null;
                }
                const syntaxError = this.validateRawSecRuleSyntax(raw);
                if (syntaxError) {
                    return syntaxError;
                }
                const match = raw.match(/\bid\s*:\s*(\d+)/i);
                if (!match) {
                    return { missingRuleId: true };
                }
                const id = Number(match[1]);
                return id < 11000 || id > 11999 ? { invalidRuleIdRange: true } : null;
            }
        ])
    });

    constructor(
        public dialogRef: MatDialogRef<RuleFormDialogComponent>,
        @Inject(MAT_DIALOG_DATA) public data: RuleDialogData,
        private clipboard: Clipboard,
        private snackBar: MatSnackBar,
        private translate: TranslateService,
        private aiService: AiService
    ) {}

    ngOnInit(): void {
        this.isView = this.data?.mode === 'view';
        const defaultPhase = this.data?.categoryPhase || 2;
        this.form.patchValue({ phase: defaultPhase });

        if (this.data?.rule) {
            this.isEdit = !this.isView;
            const r = this.data.rule;
            const scopeStr = Array.isArray(r.scope) ? r.scope.join(', ') : (r.scope || 'REQUEST_URI');
            const tagsStr = Array.isArray(r.tags) ? r.tags.join(', ') : (r.tags || '');
            const actionVal = (r.action || 'block').toLowerCase();
            const severityVal = (r.severity || 'INFO').toUpperCase();

            if (actionVal && !this.actionOptions.includes(actionVal)) {
                this.actionOptions = [...this.actionOptions, actionVal];
            }
            if (severityVal && !this.severityOptions.includes(severityVal)) {
                this.severityOptions = [...this.severityOptions, severityVal];
            }

            this.form.patchValue({
                code: r.code || (r._id ? Number(r._id) : null),
                action: actionVal,
                phase: r.phase !== undefined ? Number(r.phase) : defaultPhase,
                severity: severityVal,
                msg: r.msg || r.comment || '',
                scope: scopeStr,
                tags: tagsStr,
                comment: r.comment || '',
                attachment: r.attachment ?? null,
                raw: r.raw || ''
            });

            // Extract operator & pattern from raw if available
            this.parseRawRule(r.raw);
        } else {
            // Suggest next available rule code within custom range (11000-11999)
            const inRangeCodes = (this.data?.existingCodes || [])
                .map(c => Number(c))
                .filter(c => !isNaN(c) && c >= 11000 && c <= 11999);
            if (inRangeCodes.length > 0) {
                const maxCode = Math.max(...inRangeCodes);
                this.form.patchValue({ code: maxCode < 11999 ? maxCode + 1 : 11999 });
            } else {
                this.form.patchValue({ code: 11000 });
            }
            this.updateAutoRaw();
        }

        if (this.isView) {
            if (this.data?.initialTab === 'json') {
                this.editMode = 'json';
            } else if (this.data?.initialTab === 'raw' || this.data?.initialTab === 'advanced' || (!this.data?.initialTab && this.data?.rule?.raw)) {
                this.editMode = 'advanced';
            } else {
                this.editMode = 'basic';
            }
            this.form.disable({ emitEvent: false });
            return;
        }

        // Keep only the edited attribute in sync with raw when editing in Basic mode
        const watchedFields = ['code', 'phase', 'action', 'severity', 'msg', 'scope', 'operator', 'pattern'] as const;
        for (const field of watchedFields) {
            this.form.get(field)?.valueChanges.subscribe(() => {
                if (this.editMode === 'basic') {
                    this.patchRawAttribute(field);
                }
            });
        }

        // Keep structured fields in sync when editing raw SecRule in Advanced mode
        this.form.controls.raw.valueChanges.subscribe((rawVal: string | null) => {
            if (this.editMode === 'advanced') {
                this.form.controls.raw.markAsTouched();
                this.syncFieldsFromRaw(rawVal || '');
            }
        });

        // Auto-fill attachment filename in pattern/raw when attachment content is provided for file operators
        this.form.controls.attachment.valueChanges.subscribe((attVal: string | null) => {
            if (attVal && attVal.length > 0) {
                const op = this.form.controls.operator.value || '';
                const pat = (this.form.controls.pattern.value || '').trim();
                if (this.isFileOperator(op) && !pat) {
                    this.form.controls.pattern.setValue(this.attachmentFilename, { emitEvent: false });
                    this.patchRawAttribute('pattern');
                }
            }
        });
    }

    private isFileOperator(operator: string): boolean {
        const op = (operator || '').trim().toLowerCase();
        return op === '@pmfromfile' || op === '@ipmatchfromfile' || op === '@pmf';
    }

    get showAttachmentSection(): boolean {
        if (this.form.controls.attachment.value) {
            return true;
        }
        if (this.isFileOperator(this.form.controls.operator.value || '')) {
            return true;
        }
        if (this.editMode === 'advanced') {
            return /@(?:pmFromFile|ipMatchFromFile|pmf)\b/i.test(this.form.controls.raw.value || '');
        }
        return false;
    }

    private validateRawSecRuleSyntax(raw: string): ValidationErrors | null {
        const lines = raw.split(/\r?\n/);
        for (let i = 0; i < lines.length; i++) {
            const trimmed = lines[i].trim();
            if (!trimmed || trimmed.startsWith('#')) {
                continue;
            }
            // Multiline action continuations ending with '\' inside quotes must have a trailing comma before '\'
            if (trimmed.endsWith('\\') && !/^SecRule\b/i.test(trimmed)) {
                const beforeSlash = trimmed.slice(0, -1).trim();
                if (beforeSlash && !beforeSlash.endsWith(',') && !beforeSlash.endsWith('"')) {
                    return { invalidSecRuleSyntax: true };
                }
            }
        }

        // Collapse line continuations while preserving separate SecRule directives (e.g. chained rules)
        const collapsed = raw.replace(/\\\s*\r?\n\s*/g, ' ').trim();
        const ruleLines = collapsed
            .split(/\r?\n+/)
            .map(l => l.trim())
            .filter(l => l && !l.startsWith('#'));

        if (ruleLines.length === 0) {
            return { invalidSecRuleSyntax: true };
        }

        const rulePattern = /^SecRule\s+[^\s"]+\s+"(?:\\.|[^"])*"\s+"(?:\\.|[^"])*"\s*$/i;
        for (let i = 0; i < ruleLines.length; i++) {
            const match = ruleLines[i].match(rulePattern);
            if (!match) {
                return { invalidSecRuleSyntax: true };
            }
            const hasChain = /\bchain\b/i.test(ruleLines[i]);
            const isLast = i === ruleLines.length - 1;
            if (!isLast && !hasChain) {
                return { invalidSecRuleSyntax: true };
            }
            if (isLast && hasChain) {
                return { invalidSecRuleSyntax: true };
            }
        }

        return null;
    }

    onEditModeChange(mode: 'basic' | 'advanced' | 'json'): void {
        this.editMode = mode;
        if (this.isView || mode === 'json') {
            return;
        }
        if (mode === 'advanced') {
            if (!(this.form.controls.raw.value || '').trim()) {
                this.updateAutoRaw();
            }
            this.form.controls.raw.updateValueAndValidity({ emitEvent: false });
        } else {
            const rawVal = this.form.controls.raw.value || '';
            if (rawVal.trim()) {
                this.syncFieldsFromRaw(rawVal);
            }
        }
    }

    get jsonData(): string {
        const rule = this.data?.rule || this.form.getRawValue();
        return JSON.stringify(rule, null, 4);
    }

    copyToClipboard(): void {
        const isJsonMode = this.editMode === 'json' || !this.form.controls.raw.value;
        const textToCopy = isJsonMode ? this.jsonData : (this.form.controls.raw.value || '');
        if (!textToCopy) {
            return;
        }
        this.clipboard.copy(textToCopy);
        this.copied = true;
        const msgKey = isJsonMode ? 'RULECAT.RULE_DIALOG.JSON_COPIED' : 'RULECAT.RULE_DIALOG.SECRULE_COPIED';
        this.snackBar.open(this.translate.instant(msgKey), 'OK', {
            duration: 2500,
            horizontalPosition: 'center',
            verticalPosition: 'bottom',
        });
        setTimeout(() => {
            this.copied = false;
        }, 2000);
    }

    get parsedRawSummary(): ParsedRawSummary {
        const raw = (this.form.controls.raw.value || '').replace(/\\\s*\r?\n\s*/g, ' ').trim();
        const secRuleMatch = raw.match(/^SecRule\s+([^\s"]+)\s+"(@[a-zA-Z0-9_]+)(?:\s+([^"]*))?"(?:\s+"([^"]*)")?/i);
        const actionsSource = secRuleMatch?.[4] ?? raw;

        const idMatch = actionsSource.match(/\bid\s*:\s*(\d+)/i);
        const code = idMatch ? Number(idMatch[1]) : null;
        const phaseMatch = actionsSource.match(/\bphase\s*:\s*(\d+)/i);
        const actionMatch = actionsSource.match(/\b(block|deny|drop|pass|allow|redirect)\b/i);
        const sevMatch = actionsSource.match(/\bseverity\s*:\s*['"]?([a-zA-Z]+)['"]?/i);
        const msgMatch = actionsSource.match(/\bmsg\s*:\s*'((?:\\'|[^'])*)'/i) || actionsSource.match(/\bmsg\s*:\s*"([^"]*)"/i);

        return {
            code,
            phase: phaseMatch ? Number(phaseMatch[1]) : null,
            action: actionMatch ? actionMatch[1].toUpperCase() : '',
            severity: sevMatch ? sevMatch[1].toUpperCase() : '',
            scope: secRuleMatch ? secRuleMatch[1] : '',
            operator: secRuleMatch ? secRuleMatch[2] : '',
            pattern: secRuleMatch?.[3] || '',
            msg: msgMatch ? msgMatch[1].replace(/\\'/g, "'") : '',
            isValidIdRange: code !== null && code >= 11000 && code <= 11999
        };
    }

    parseRawRule(raw?: string): void {
        if (!raw) return;
        const normalized = raw.replace(/\\\s*\r?\n\s*/g, ' ').trim();
        // Simple regex check: SecRule SCOPE "OPERATOR PATTERN" "..."
        const match = normalized.match(/SecRule\s+([^\s"]+)\s+"(@[a-zA-Z0-9_]+)(?:\s+([^"]*))?"/i);
        if (match) {
            if (match[2] && !this.operatorOptions.includes(match[2])) {
                this.operatorOptions = [...this.operatorOptions, match[2]];
            }
            this.form.patchValue({
                scope: match[1],
                operator: match[2],
                pattern: match[3] || ''
            }, { emitEvent: false });
        }
    }

    syncFieldsFromRaw(raw: string): void {
        const normalized = raw.replace(/\\\s*\r?\n\s*/g, ' ').trim();
        const patch: Record<string, any> = {};

        const secRuleMatch = normalized.match(/^SecRule\s+([^\s"]+)\s+"(@[a-zA-Z0-9_]+)(?:\s+([^"]*))?"(?:\s+"([^"]*)")?/i);
        if (secRuleMatch) {
            patch['scope'] = secRuleMatch[1];
            patch['operator'] = secRuleMatch[2];
            patch['pattern'] = secRuleMatch[3] || '';
        }

        const actionsSource = secRuleMatch?.[4] ?? normalized;

        const idMatch = actionsSource.match(/\bid\s*:\s*(\d+)/i);
        if (idMatch) {
            patch['code'] = Number(idMatch[1]);
        }

        const phaseMatch = actionsSource.match(/\bphase\s*:\s*(\d+)/i);
        if (phaseMatch) {
            patch['phase'] = Number(phaseMatch[1]);
        }

        const actionMatch = actionsSource.match(/\b(block|deny|drop|pass|allow|redirect)\b/i);
        if (actionMatch) {
            patch['action'] = actionMatch[1].toLowerCase();
        }

        const sevMatch = actionsSource.match(/\bseverity\s*:\s*['"]?([a-zA-Z]+)['"]?/i);
        if (sevMatch) {
            patch['severity'] = sevMatch[1].toUpperCase();
        }

        const msgMatch = actionsSource.match(/\bmsg\s*:\s*'((?:\\'|[^'])*)'/i) || actionsSource.match(/\bmsg\s*:\s*"([^"]*)"/i);
        if (msgMatch) {
            patch['msg'] = msgMatch[1].replace(/\\'/g, "'");
        }

        const tagMatches = [...actionsSource.matchAll(/\btag\s*:\s*'([^']*)'/gi)]
            .map(m => m[1].trim())
            .filter(Boolean);
        if (tagMatches.length > 0) {
            patch['tags'] = tagMatches.join(', ');
        }

        if (Object.keys(patch).length > 0) {
            this.form.patchValue(patch, { emitEvent: false });
            if ('code' in patch) {
                this.form.controls.code.markAsTouched();
                this.form.controls.code.updateValueAndValidity({ emitEvent: false });
            }
        }
    }

    patchRawAttribute(field: string): void {
        const currentRaw = this.form.controls.raw.value || '';
        if (!currentRaw.trim() || !/^\s*SecRule\b/i.test(currentRaw)) {
            this.updateAutoRaw();
            return;
        }

        const val = this.form.getRawValue();
        let updated = currentRaw;

        switch (field) {
            case 'code': {
                const code = val.code ?? 11000;
                if (/\bid\s*:\s*\d+/i.test(updated)) {
                    updated = updated.replace(/\bid\s*:\s*\d+/i, `id:${code}`);
                } else {
                    updated = this.appendRawAction(updated, `id:${code}`);
                }
                break;
            }
            case 'phase': {
                const phase = val.phase ?? 2;
                if (/\bphase\s*:\s*\d+/i.test(updated)) {
                    updated = updated.replace(/\bphase\s*:\s*\d+/i, `phase:${phase}`);
                } else {
                    updated = this.appendRawAction(updated, `phase:${phase}`);
                }
                break;
            }
            case 'action': {
                const action = (val.action || 'block').toLowerCase();
                if (/\b(block|deny|drop|pass|allow|redirect)\b/i.test(updated)) {
                    updated = updated.replace(/\b(block|deny|drop|pass|allow|redirect)\b/i, action);
                } else {
                    updated = this.appendRawAction(updated, action);
                }
                break;
            }
            case 'severity': {
                const sev = (val.severity || 'INFO').toUpperCase();
                if (/\bseverity\s*:\s*['"]?[a-zA-Z]+['"]?/i.test(updated)) {
                    updated = updated.replace(/\bseverity\s*:\s*['"]?[a-zA-Z]+['"]?/i, `severity:'${sev}'`);
                } else {
                    updated = this.appendRawAction(updated, `severity:'${sev}'`);
                }
                break;
            }
            case 'msg': {
                const escapedMsg = (val.msg || '').replace(/'/g, "\\'");
                if (/\bmsg\s*:\s*(?:'(?:\\'|[^'])*'|"[^"]*")/i.test(updated)) {
                    updated = updated.replace(/\bmsg\s*:\s*(?:'(?:\\'|[^'])*'|"[^"]*")/i, `msg:'${escapedMsg}'`);
                } else if (escapedMsg) {
                    updated = this.appendRawAction(updated, `msg:'${escapedMsg}'`);
                }
                break;
            }
            case 'scope': {
                const scope = (val.scope || 'REQUEST_URI').trim().replace(/\s*,\s*/g, '|');
                updated = updated.replace(/^(\s*SecRule\s+)([^\s"]+)/i, `$1${scope}`);
                break;
            }
            case 'operator':
            case 'pattern': {
                const op = val.operator || '@rx';
                let pat = (val.pattern || '').trim();
                if (!pat && this.isFileOperator(op) && val.attachment) {
                    pat = this.attachmentFilename;
                    this.form.controls.pattern.setValue(pat, { emitEvent: false });
                }
                const condition = pat ? `${op} ${pat}` : op;
                updated = updated.replace(/^(\s*SecRule\s+[^\s"]+\s+)"[^"]*"/i, `$1"${condition}"`);
                break;
            }
        }

        if (updated !== currentRaw) {
            this.form.controls.raw.setValue(updated, { emitEvent: false });
        }
    }

    private appendRawAction(raw: string, actionToken: string): string {
        const lastQuoteIdx = raw.lastIndexOf('"');
        if (lastQuoteIdx <= 0) {
            return raw;
        }
        const before = raw.slice(0, lastQuoteIdx).replace(/,\s*$/, '');
        return `${before},${actionToken}"${raw.slice(lastQuoteIdx + 1)}`;
    }

    updateAutoRaw(): void {
        const val = this.form.getRawValue();
        const code = val.code || 11000;
        const phase = val.phase || 2;
        const action = val.action || 'block';
        const sev = val.severity || 'INFO';
        const msg = (val.msg || 'Custom rule match').replace(/'/g, "\\'");
        const scope = val.scope || 'REQUEST_URI';
        const op = val.operator || '@rx';
        const pat = (val.pattern || '').trim()
            || (this.isFileOperator(op) && val.attachment ? this.attachmentFilename : '(?i)malicious_payload');
        const tags = (val.tags || '')
            .split(',')
            .map(t => t.trim())
            .filter(Boolean)
            .map(t => `tag:'${t}'`)
            .join(',');

        let actionsStr = `id:${code},phase:${phase},${action},msg:'${msg}',severity:'${sev}'`;
        if (tags) {
            actionsStr += `,${tags}`;
        }

        const autoRaw = `SecRule ${scope} "${op} ${pat}" "${actionsStr}"`;
        this.form.get('raw')?.setValue(autoRaw, { emitEvent: false });
    }

    toggleScopeSuggestion(target: string): void {
        const current = (this.form.get('scope')?.value || '')
            .split(',')
            .map(s => s.trim())
            .filter(Boolean);
        const idx = current.indexOf(target);
        if (idx >= 0) {
            current.splice(idx, 1);
        } else {
            current.push(target);
        }
        this.form.get('scope')?.setValue(current.join(', '));
    }

    isScopeSelected(target: string): boolean {
        const current = (this.form.get('scope')?.value || '')
            .split(',')
            .map(s => s.trim())
            .filter(Boolean);
        return current.includes(target);
    }

    get attachmentFilename(): string {
        const raw = this.form.controls.raw.value || '';
        const match = raw.match(/@(?:pmFromFile|ipMatchFromFile|pmf)\s+([^\s"']+)/i);
        if (match && match[1]) {
            const parts = match[1].split(/[\\/]/);
            const base = parts[parts.length - 1];
            if (base && base !== '.' && base !== '..') {
                return base;
            }
        }
        if (this.uploadedAttachmentName) {
            return this.uploadedAttachmentName;
        }
        const code = this.form.controls.code.value || 11000;
        return `rule-${code}.data`;
    }

    get attachmentLineCount(): number {
        const content = this.form.controls.attachment.value || '';
        if (!content) {
            return 0;
        }
        return content.split(/\r?\n/).filter(line => line.length > 0).length;
    }

    onAttachmentFileSelected(event: Event): void {
        const input = event.target as HTMLInputElement;
        const file = input.files?.[0];
        if (!file) {
            return;
        }
        file.text().then(content => {
            this.uploadedAttachmentName = file.name;
            this.form.controls.attachment.setValue(content);
            this.form.controls.attachment.markAsDirty();
            const op = this.form.controls.operator.value || '';
            if (this.isFileOperator(op)) {
                this.form.controls.pattern.setValue(file.name, { emitEvent: false });
                this.patchRawAttribute('pattern');
            }
            this.form.markAsDirty();
        });
        input.value = '';
    }

    clearAttachment(): void {
        this.uploadedAttachmentName = null;
        this.form.controls.attachment.setValue(null);
        this.form.controls.attachment.markAsDirty();
        this.form.markAsDirty();
    }

    onSave(): void {
        if (this.editMode === 'advanced') {
            const rawVal = (this.form.controls.raw.value || '').trim();
            if (rawVal) {
                this.syncFieldsFromRaw(rawVal);
            }
        }
        if (this.form.invalid) {
            this.form.markAllAsTouched();
            return;
        }

        const val = this.form.getRawValue();
        const codeNum = Number(val.code);

        const scopeList = (val.scope || 'REQUEST_URI')
            .split(',')
            .map(s => s.trim())
            .filter(Boolean);

        const tagsList = (val.tags || '')
            .split(',')
            .map(t => t.trim())
            .filter(Boolean);

        let finalRaw = (val.raw || '').trim();
        if (!finalRaw) {
            this.updateAutoRaw();
            finalRaw = this.form.get('raw')?.value || '';
        }

        const result = {
            _id: String(codeNum),
            code: codeNum,
            action: (val.action || 'block').toLowerCase(),
            phase: Number(val.phase),
            severity: (val.severity || 'INFO').toUpperCase(),
            msg: val.msg?.trim() || '',
            scope: scopeList,
            tags: tagsList,
            comment: val.comment?.trim() || '',
            attachment: val.attachment && val.attachment.length > 0 ? val.attachment : null,
            raw: finalRaw,
            schema_type: 'SecRule'
        };

        this.dialogRef.close(result);
    }

    ngOnDestroy(): void {
        this.aiSub?.unsubscribe();
    }

    explainWithAi(): void {
        if (this.aiLoading()) {
            return;
        }
        const rulePayload = this.data?.rule || this.form.getRawValue();
        this.aiLoading.set(true);
        this.aiErrorKey.set(null);
        this.aiResult.set(null);

        const lang = this.translate.getCurrentLang() || this.translate.getFallbackLang() || 'en_US';
        this.aiSub?.unsubscribe();
        this.aiSub = this.aiService.explainRule(rulePayload, lang).pipe(
            finalize(() => this.aiLoading.set(false))
        ).subscribe({
            next: (res: RuleExplainResult) => {
                this.aiResult.set(res);
            },
            error: (err: any) => {
                const apiMsg = err?.error?.message;
                if (apiMsg === 'AI_NOT_CONFIGURED' || err?.status === 503) {
                    this.aiErrorKey.set('RULECAT.RULE_DIALOG.AI.NOT_CONFIGURED');
                } else {
                    this.aiErrorKey.set('RULECAT.RULE_DIALOG.AI.ERROR');
                }
            }
        });
    }

    dismissAiResult(): void {
        this.aiResult.set(null);
        this.aiErrorKey.set(null);
    }

    onCancel(): void {
        this.dialogRef.close(null);
    }
}

