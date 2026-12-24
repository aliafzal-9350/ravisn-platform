import { Link } from '@inertiajs/react';
import { ArrowLeft } from 'lucide-react';
import type { PropsWithChildren } from 'react';
import { PageHeader } from '@/components/page-header';
import { useCurrentUrl } from '@/hooks/use-current-url';
import { cn, toUrl } from '@/lib/utils';
import { edit as editAppearance } from '@/routes/appearance';
import { edit } from '@/routes/profile';
import { edit as editSecurity } from '@/routes/security';

const items = [
    { title: 'Profile', href: edit() },
    { title: 'Security', href: editSecurity() },
    { title: 'Appearance', href: editAppearance() },
    { title: 'Privacy policy', href: '/dashboard/privacy' },
    { title: 'Terms of service', href: '/dashboard/terms' },
    { title: 'Data deletion', href: '/dashboard/data-deletion' },
];

export default function SettingsLayout({ children }: PropsWithChildren) {
    const { isCurrentOrParentUrl } = useCurrentUrl();

    return (
        <div className="flex flex-col gap-6 text-left">
            <div>
                <Link
                    href="/dashboard/settings"
                    className="mb-3 inline-flex h-9 items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground"
                >
                    <ArrowLeft className="size-4" />
                    All settings
                </Link>
                <PageHeader
                    title="Your account"
                    description="Your details, how you log in and how the app looks."
                />
            </div>

            <div className="flex flex-col gap-6 lg:flex-row lg:gap-10">
                {/* A scrolling row on phones, a side list on desktop */}
                <nav
                    aria-label="Settings"
                    className="-mx-4 flex gap-1 overflow-x-auto border-b px-4 pb-3 md:-mx-8 md:px-8 lg:mx-0 lg:w-48 lg:shrink-0 lg:flex-col lg:border-b-0 lg:p-0"
                >
                    {items.map((item) => {
                        const active = isCurrentOrParentUrl(item.href);

                        return (
                            <Link
                                key={toUrl(item.href)}
                                href={item.href}
                                aria-current={active ? 'page' : undefined}
                                className={cn(
                                    'flex h-10 shrink-0 items-center rounded-lg px-3 text-sm font-medium transition-colors',
                                    active
                                        ? 'bg-brand-100 text-brand-800 dark:bg-brand-500/15 dark:text-brand-200'
                                        : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                                )}
                            >
                                {item.title}
                            </Link>
                        );
                    })}
                </nav>

                <section className="min-w-0 flex-1 space-y-10 lg:max-w-3xl">
                    {children}
                </section>
            </div>
        </div>
    );
}
