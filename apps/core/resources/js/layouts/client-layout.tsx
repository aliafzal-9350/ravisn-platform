import { AppContent } from '@/components/app-content';
import { AppShell } from '@/components/app-shell';
import { AppSidebarHeader } from '@/components/app-sidebar-header';
import { ClientSidebar } from '@/components/client-sidebar';
import { MobileTabBar } from '@/components/mobile-tab-bar';
import type { BreadcrumbItem } from '@/types';

export default function ClientLayout({
    children,
    breadcrumbs = [],
}: {
    children: React.ReactNode;
    breadcrumbs?: BreadcrumbItem[];
}) {
    return (
        <AppShell variant="sidebar">
            <ClientSidebar />
            <AppContent variant="sidebar" className="min-w-0 overflow-x-clip">
                <AppSidebarHeader breadcrumbs={breadcrumbs} />
                <div className="mx-auto w-full max-w-[88rem] px-4 pt-6 pb-tabbar md:px-8 md:pt-8 md:pb-12">{children}</div>
            </AppContent>
            <MobileTabBar />
        </AppShell>
    );
}
