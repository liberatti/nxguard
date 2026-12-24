import { Component, OnInit } from '@angular/core';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormsModule } from '@angular/forms';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatListModule } from '@angular/material/list';
import { MatMenuModule } from '@angular/material/menu';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatSortModule } from '@angular/material/sort';
import { MatTooltipModule } from '@angular/material/tooltip';
import { RouterModule } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ConfirmDialogComponent } from 'app/shared/components/confirm-dialog/confirm-dialog.component';
import { DefaultPageMeta } from 'app/models/shared';
import { NotificationService } from 'app/services/notification.service';
import { MatChipsModule } from '@angular/material/chips';
import { User } from "app/models/oauth";
import { OAuthService, UserService } from "app/services/oauth.service";


@Component({
    selector: 'app-user-list',
    standalone: true,
    imports: [RouterModule, CommonModule,
        FormsModule, ReactiveFormsModule, TranslatePipe,
        MatMomentDateModule,
        MatSidenavModule, MatIconModule, MatButtonModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatSortModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule,
        MatFormFieldModule, MatChipsModule, MatDialogModule],
    templateUrl: './user-list.component.html',
    styleUrl: './user-list.component.css'
})
export class UserListComponent implements OnInit {

    userDC: string[] = ['name', 'email', 'role', 'action'];
    userDS: MatTableDataSource<User>;
    userPA = new DefaultPageMeta();
    searchQuery: string = '';
    roleFilter: string = '';
    isLoading: boolean = false;

    constructor(
        private notificationService: NotificationService,
        private dictService: UserService,
        private confirmDialog: MatDialog,
        protected oauth: OAuthService,
    ) {
        this.userDS = new MatTableDataSource<User>;
    }

    ngOnInit(): void {
        this.updateGridTable();
    }

    applyFilter(): void {
        this.userPA.page = 1;
        this.updateGridTable();
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.roleFilter = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(this.searchQuery.trim() || this.roleFilter);
    }

    updateGridTable() {
        this.isLoading = true;
        this.dictService.searchFiltered(this.userPA, this.searchQuery, {
            role: this.roleFilter || undefined,
        }).subscribe({
            next: (data) => {
                this.isLoading = false;
                this.userDS.data = data.data;
                this.userPA.total_elements = data.metadata.total_elements;
            },
            error: () => {
                this.isLoading = false;
                this.userDS.data = [];
                this.userPA.total_elements = 0;
            }
        });
    }

    nextPage(event: PageEvent) {
        this.userPA.page = event.pageIndex + 1;
        this.userPA.per_page = event.pageSize;
        this.updateGridTable();
    }

    onRemove(dto: User) {
        const dialogRef = this.confirmDialog.open(ConfirmDialogComponent, {
            data: { title: "Confirm user removal ", message: "Remove " + dto.name },
        });

        dialogRef.afterClosed().subscribe((result: any) => {
            // accepted
            if (result && dto._id) {
                this.dictService.removeById(dto._id).subscribe(data => {
                    this.updateGridTable();
                    this.notificationService.openSnackBar('user removed');
                });
            }
        });
    }
}
