import { usePage, router } from '@inertiajs/react';
import {
    Bell,
    Expand,
    Shrink,
    Sun,
    Moon,
    AlertTriangle,
    ShieldAlert,
    Check,
    Info as InfoIcon,
} from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import AppLogoIcon from '@/components/app-logo-icon';
import { Breadcrumbs } from '@/components/breadcrumbs';
import { QuickFind } from '@/components/quick-find';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { SidebarTrigger } from '@/components/ui/sidebar';
import { UserMenuContent } from '@/components/user-menu-content';
import { activeNavItem } from '@/components/workspace-nav';
import { useAppearance } from '@/hooks/use-appearance';
import { useCurrentUrl } from '@/hooks/use-current-url';
import { useInitials } from '@/hooks/use-initials';
import type { BreadcrumbItem as BreadcrumbItemType } from '@/types';

export function AppSidebarHeader({
    breadcrumbs = [],
}: {
    breadcrumbs?: BreadcrumbItemType[];
}) {
    const page = usePage();
    const { currentUrl } = useCurrentUrl();
    const { auth, notifications = [], unshownToasts = [] } = page.props as any;
    const getInitials = useInitials();
    const { resolvedAppearance, updateAppearance } = useAppearance();
    const [isFullscreen, setIsFullscreen] = React.useState(false);

    React.useEffect(() => {
        if (unshownToasts && unshownToasts.length > 0) {
            unshownToasts.forEach((toastItem: any) => {
                const message = `${toastItem.title}: ${toastItem.message}`;

                if (toastItem.type === 'error') {
                    toast.error(message, { duration: 8000 });
                } else if (toastItem.type === 'warning') {
                    toast.warning(message, { duration: 6000 });
                } else {
                    toast.info(message, { duration: 5000 });
                }
            });
        }
    }, [unshownToasts]);

    React.useEffect(() => {
        const handleFullscreenChange = () => {
            setIsFullscreen(!!document.fullscreenElement);
        };
        document.addEventListener('fullscreenchange', handleFullscreenChange);

        return () => {
            document.removeEventListener(
                'fullscreenchange',
                handleFullscreenChange,
            );
        };
    }, []);

    const toggleFullscreen = () => {
        if (!document.fullscreenElement) {
            document.documentElement.requestFullscreen().catch((err) => {
                console.error(err);
            });
        } else {
            document.exitFullscreen();
        }
    };

    const toggleAppearance = () => {
        updateAppearance(resolvedAppearance === 'dark' ? 'light' : 'dark');
    };

    return (
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b bg-background/95 px-4 backdrop-blur-sm md:h-16 md:px-8">
            <div className="flex min-w-0 items-center gap-2">
                <AppLogoIcon className="h-7 dark:hidden md:hidden" />
                <AppLogoIcon onDark className="hidden h-7 max-md:dark:block" />
                <SidebarTrigger className="-ml-2 hidden md:inline-flex" />
                {breadcrumbs.length > 0 ? (
                    <Breadcrumbs breadcrumbs={breadcrumbs} />
                ) : (
                    <span className="truncate pl-1 text-sm font-medium">{activeNavItem(currentUrl)?.title}</span>
                )}
            </div>
            <div className="flex shrink-0 items-center gap-0.5 md:gap-1">
                {auth.user && <QuickFind />}
                <Button
                    variant="ghost"
                    size="icon"
                    className="hidden size-10 md:inline-flex"
                    onClick={toggleFullscreen}
                >
                    {isFullscreen ? (
                        <Shrink className="size-5" />
                    ) : (
                        <Expand className="size-5" />
                    )}
                    <span className="sr-only">Fullscreen</span>
                </Button>
                <Button
                    variant="ghost"
                    size="icon"
                    className="hidden size-10 sm:inline-flex"
                    onClick={toggleAppearance}
                >
                    {resolvedAppearance === 'dark' ? (
                        <Sun className="size-5" />
                    ) : (
                        <Moon className="size-5" />
                    )}
                    <span className="sr-only">Appearance</span>
                </Button>
                {/* Notifications Dropdown */}
                <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                        <Button
                            variant="ghost"
                            size="icon"
                            className="relative size-10"
                        >
                            <Bell className="size-5" />
                            {notifications.length > 0 && (
                                <span className="absolute top-0.5 right-0.5 flex h-4.5 min-w-4.5 items-center justify-center rounded-full bg-rose-600 px-1 text-2xs font-semibold text-white">
                                    {notifications.length}
                                </span>
                            )}
                            <span className="sr-only">Notifications</span>
                        </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent
                        className="w-[min(22rem,calc(100vw-2rem))] p-2 text-left"
                        align="end"
                    >
                        <div className="mb-2 flex items-center justify-between border-b px-2 pb-2">
                            <span className="text-xs font-bold text-foreground">
                                Notifications
                            </span>
                            {notifications.length > 0 && (
                                <button
                                    onClick={() =>
                                        router.post(
                                            '/dashboard/notifications/read-all',
                                        )
                                    }
                                    className="text-2xs font-semibold text-primary hover:underline"
                                >
                                    Mark all read
                                </button>
                            )}
                        </div>
                        <div className="flex max-h-64 flex-col gap-1.5 overflow-y-auto">
                            {notifications.length > 0 ? (
                                notifications.map((n: any) => (
                                    <div
                                        key={n.id}
                                        className="group relative flex items-start gap-2.5 rounded-lg border border-transparent p-2 transition hover:border-slate-200/50 hover:bg-slate-50 dark:hover:border-slate-800/30 dark:hover:bg-slate-900"
                                    >
                                        {n.type === 'error' ? (
                                            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400" />
                                        ) : n.type === 'warning' ? (
                                            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                                        ) : (
                                            <InfoIcon className="mt-0.5 h-4 w-4 shrink-0 text-blue-500" />
                                        )}
                                        <div className="min-w-0 flex-1 pr-6">
                                            <h5 className="truncate text-sm font-medium text-foreground">
                                                {n.title}
                                            </h5>
                                            <p className="mt-0.5 text-xs text-muted-foreground">
                                                {n.message}
                                            </p>
                                            <span className="mt-1 block text-2xs text-muted-foreground">
                                                {n.created_at}
                                            </span>
                                        </div>
                                        <button
                                            onClick={() =>
                                                router.post(
                                                    `/dashboard/notifications/${n.id}/read`,
                                                )
                                            }
                                            className="absolute top-2 right-2 rounded p-1 text-muted-foreground transition-colors hover:bg-slate-200 dark:hover:bg-slate-800"
                                            title="Mark read"
                                        >
                                            <Check className="h-3 w-3" />
                                        </button>
                                    </div>
                                ))
                            ) : (
                                <div className="py-8 text-center text-xs text-muted-foreground">
                                    No new notifications
                                </div>
                            )}
                        </div>
                    </DropdownMenuContent>
                </DropdownMenu>

                {/* User Menu Dropdown */}
                {auth.user && (
                    <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                            <Button
                                variant="ghost"
                                aria-label="Your account"
                                className="size-10 rounded-full p-0"
                            >
                                <Avatar className="size-8">
                                    <AvatarImage
                                        src={auth.user.avatar}
                                        alt={auth.user.name}
                                    />
                                    <AvatarFallback className="bg-primary/10 font-semibold text-primary">
                                        {getInitials(auth.user.name)}
                                    </AvatarFallback>
                                </Avatar>
                            </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent className="w-56" align="end">
                            <UserMenuContent user={auth.user} />
                        </DropdownMenuContent>
                    </DropdownMenu>
                )}
            </div>
        </header>
    );
}
