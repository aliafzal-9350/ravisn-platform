import { Link, usePage } from '@inertiajs/react';
import AppLogoIcon from '@/components/app-logo-icon';
import { NavUser } from '@/components/nav-user';
import {
    Sidebar,
    SidebarContent,
    SidebarFooter,
    SidebarGroup,
    SidebarGroupLabel,
    SidebarHeader,
    SidebarMenu,
    SidebarMenuButton,
    SidebarMenuItem,
    useSidebar,
} from '@/components/ui/sidebar';
import { activeNavItem, visibleNav } from '@/components/workspace-nav';
import { useCurrentUrl } from '@/hooks/use-current-url';

export function ClientSidebar() {
    const { currentUrl } = useCurrentUrl();
    const { setOpenMobile } = useSidebar();
    const role = usePage<{ auth: { role?: string } }>().props.auth.role;
    const active = activeNavItem(currentUrl);

    return (
        <Sidebar collapsible="icon">
            <SidebarHeader className="px-4 pt-4 pb-2 group-data-[collapsible=icon]:px-2">
                <Link
                    href={role === 'admin' ? '/dashboard' : '/dashboard/inbox'}
                    prefetch
                    onClick={() => setOpenMobile(false)}
                    className="flex h-11 items-center gap-3 rounded-lg px-2 outline-hidden focus-visible:ring-2 focus-visible:ring-sidebar-ring group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0"
                >
                    <AppLogoIcon onDark className="h-8" />
                    <span className="text-lg font-semibold text-white group-data-[collapsible=icon]:hidden">RAVISN</span>
                </Link>
            </SidebarHeader>

            <SidebarContent className="no-scrollbar gap-3 py-2">
                {visibleNav(role).map((group) => (
                    <SidebarGroup key={group.label} className="p-0">
                        <SidebarGroupLabel className="h-7 text-2xs font-medium text-sidebar-foreground/75 dark:text-sidebar-foreground/75">
                            {group.label}
                        </SidebarGroupLabel>
                        <SidebarMenu className="gap-0.5">
                            {group.items.map((item) => {
                                const isActive = active?.href === item.href;

                                return (
                                    <SidebarMenuItem key={item.href}>
                                        <SidebarMenuButton
                                            asChild
                                            isActive={isActive}
                                            tooltip={item.title}
                                            className="h-11 gap-3 px-3 py-0 text-sm md:h-9 [&>svg]:size-4.5 data-[active=true]:[&>svg]:text-sidebar-primary"
                                        >
                                            <Link
                                                href={item.href}
                                                prefetch
                                                aria-current={isActive ? 'page' : undefined}
                                                onClick={() => setOpenMobile(false)}
                                            >
                                                <item.icon />
                                                <span>{item.title}</span>
                                            </Link>
                                        </SidebarMenuButton>
                                    </SidebarMenuItem>
                                );
                            })}
                        </SidebarMenu>
                    </SidebarGroup>
                ))}
            </SidebarContent>

            <SidebarFooter className="border-t border-sidebar-border px-3 py-2">
                <NavUser />
            </SidebarFooter>
        </Sidebar>
    );
}
