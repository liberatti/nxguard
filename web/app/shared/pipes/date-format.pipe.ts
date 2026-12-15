import { Pipe, PipeTransform } from '@angular/core';
import { FormatterService } from 'app/services/formatter.service';

@Pipe({
    name: 'dateFormat',
    standalone: true
})
export class DateFormatPipe implements PipeTransform {
    constructor(private formatter: FormatterService) { }

    transform(value: any, format: string = ''): string {
        if (value) {
            return this.formatter.timestamp(value, format);
        }
        return value;
    }
}