import * as React from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { LucideIcon, TrendingDown, TrendingUp } from 'lucide-react';

interface StatCardProps extends React.HTMLAttributes<HTMLDivElement> {
    title: string;
    value: string | number;
    description?: string;
    icon?: LucideIcon;
    trend?: {
        value: string | number;
        type: 'up' | 'down';
    };
}

export function StatCard({
    title,
    value,
    description,
    icon: Icon,
    trend,
    className,
    ...props
}: StatCardProps) {
    return (
        <Card className={cn('py-0 md:py-0', className)} {...props}>
            <CardContent className="p-4 md:p-5">
                <div className="flex items-center gap-2 text-muted-foreground">
                    {Icon && <Icon className="size-4" />}
                    <p className="text-sm">{title}</p>
                </div>
                <div className="mt-2">
                    <h3 className="text-2xl font-semibold tracking-tight text-foreground md:text-3xl">{value}</h3>
                    {(description || trend) && (
                        <div className="flex items-center gap-2 mt-1">
                            {trend && (
                                <span
                                    className={cn(
                                        'inline-flex items-center text-xs font-semibold px-1.5 py-0.5 rounded',
                                        trend.type === 'up'
                                            ? 'bg-brand-500/10 text-brand-600 dark:text-brand-400'
                                            : 'bg-rose-500/10 text-rose-600 dark:text-rose-400'
                                    )}
                                >
                                    {trend.type === 'up' ? (
                                        <TrendingUp className="mr-1 h-3 w-3" />
                                    ) : (
                                        <TrendingDown className="mr-1 h-3 w-3" />
                                    )}
                                    {trend.value}
                                </span>
                            )}
                            {description && (
                                <p className="text-xs text-muted-foreground">{description}</p>
                            )}
                        </div>
                    )}
                </div>
            </CardContent>
        </Card>
    );
}
