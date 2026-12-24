import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';

type Props = {
    title: ReactNode;
    description?: ReactNode;
    /** Buttons on the right; on phones they move under the text. */
    children?: ReactNode;
    className?: string;
};

export function PageHeader({ title, description, children, className }: Props) {
    return (
        <header
            className={cn(
                'flex flex-col justify-between gap-4 text-left md:flex-row md:items-end',
                className,
            )}
        >
            <div className="min-w-0">
                <h1 className="text-2xl font-semibold tracking-tight text-foreground md:text-[1.75rem] md:leading-9">
                    {title}
                </h1>
                {description && (
                    <p className="mt-1 max-w-2xl text-sm leading-relaxed text-muted-foreground">
                        {description}
                    </p>
                )}
            </div>
            {children && (
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                    {children}
                </div>
            )}
        </header>
    );
}
