import { Link, usePage } from '@inertiajs/react';
import { Menu } from 'lucide-react';
import { useSidebar } from '@/components/ui/sidebar';
import { activeNavItem, visibleNav } from '@/components/workspace-nav';
import { useCurrentUrl } from '@/hooks/use-current-url';
import { cn } from '@/lib/utils';

const TABS = [
    '/dashboard',
    '/dashboard/inbox',
    '/dashboard/contacts',
    '/dashboard/campaigns',
    '/settings/profile',
];

/** The main pages within thumb reach on phones. Everything else is behind Menu. */
export function MobileTabBar() {
    const { currentUrl } = useCurrentUrl();
    const { openMobile, setOpenMobile } = useSidebar();
    const role = usePage<{ auth: { role?: string } }>().props.auth.role;
    const active = activeNavItem(currentUrl);
    const items = visibleNav(role)
        .flatMap((group) => group.items)
        .filter((item) => TABS.includes(item.href))
        .slice(0, 4);
    const isElsewhere = !items.some((item) => item.href === active?.href);
    const tab =
        'flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-2xs font-medium outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring';

    return (
        <nav
            aria-label="Main pages"
            className="fixed inset-x-0 bottom-0 z-30 flex border-t bg-card pb-safe md:hidden"
        >
            {items.map((item) => {
                const isActive = active?.href === item.href;

                return (
                    <Link
                        key={item.href}
                        href={item.href}
                        aria-current={isActive ? 'page' : undefined}
                        className={cn(
                            tab,
                            isActive ? 'text-primary' : 'text-muted-foreground',
                        )}
                    >
                        <item.icon
                            className="size-5.5"
                            strokeWidth={isActive ? 2.4 : 1.9}
                        />
                        {item.title}
                    </Link>
                );
            })}
            <button
                type="button"
                aria-expanded={openMobile}
                onClick={() => setOpenMobile(true)}
                className={cn(
                    tab,
                    isElsewhere ? 'text-primary' : 'text-muted-foreground',
                )}
            >
                <Menu
                    className="size-5.5"
                    strokeWidth={isElsewhere ? 2.4 : 1.9}
                />
                Menu
            </button>
        </nav>
    );
}
