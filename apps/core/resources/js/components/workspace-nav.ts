import {
    BookOpen,
    CalendarCheck,
    Cable,
    FileText,
    FlaskConical,
    LayoutDashboard,
    Lightbulb,
    Megaphone,
    MessageSquare,
    Settings,
    SlidersHorizontal,
    Target,
    Terminal,
    UserCog,
    Users,
    Workflow,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

export type WorkspaceNavItem = {
    title: string;
    href: string;
    icon: LucideIcon;
    /** Other words people may type to find the page. */
    keywords?: string;
    adminOnly?: boolean;
};

export type WorkspaceNavGroup = {
    label: string;
    items: WorkspaceNavItem[];
};

export const workspaceNav: WorkspaceNavGroup[] = [
    {
        label: 'Conversations',
        items: [
            { title: 'Dashboard', href: '/dashboard', icon: LayoutDashboard, adminOnly: true, keywords: 'home overview' },
            { title: 'Inbox', href: '/dashboard/inbox', icon: MessageSquare, keywords: 'chats messages reply' },
            { title: 'Contacts', href: '/dashboard/contacts', icon: Users, keywords: 'customers people groups' },
            { title: 'Leads', href: '/dashboard/bookings', icon: Target, adminOnly: true, keywords: 'bookings score consultation' },
        ],
    },
    {
        label: 'Outreach',
        items: [
            { title: 'Campaigns', href: '/dashboard/campaigns', icon: Megaphone, adminOnly: true, keywords: 'broadcast bulk' },
            { title: 'Templates', href: '/dashboard/templates', icon: FileText, adminOnly: true, keywords: 'message meta approved' },
            { title: 'Automations', href: '/dashboard/automations', icon: Workflow, adminOnly: true, keywords: 'flow builder strategy' },
        ],
    },
    {
        label: 'AI agent',
        items: [
            { title: 'Insights', href: '/dashboard/insights', icon: Lightbulb, adminOnly: true, keywords: 'topics quality report' },
            { title: 'Bookings and orders', href: '/dashboard/ai-actions', icon: CalendarCheck, adminOnly: true, keywords: 'ai actions follow-ups' },
            { title: 'Knowledge base', href: '/dashboard/knowledge', icon: BookOpen, adminOnly: true, keywords: 'documents faq answers' },
            { title: 'AI instructions', href: '/dashboard/prompt-tuning', icon: SlidersHorizontal, adminOnly: true, keywords: 'system prompt tuning persona' },
            { title: 'Test the AI', href: '/dashboard/simulator', icon: FlaskConical, adminOnly: true, keywords: 'simulator playground' },
        ],
    },
    {
        label: 'Workspace',
        items: [
            { title: 'Channels', href: '/dashboard/connect', icon: Cable, adminOnly: true, keywords: 'connect whatsapp instagram messenger' },
            { title: 'Team', href: '/dashboard/team', icon: UserCog, adminOnly: true, keywords: 'invite members agents' },
            { title: 'Developer', href: '/dashboard/developer', icon: Terminal, adminOnly: true, keywords: 'api keys webhooks' },
            { title: 'Settings', href: '/settings/profile', icon: Settings, keywords: 'profile password security appearance' },
        ],
    },
];

export function visibleNav(role?: string): WorkspaceNavGroup[] {
    return workspaceNav
        .map((group) => ({
            ...group,
            items: group.items.filter((item) => !item.adminOnly || role === 'admin'),
        }))
        .filter((group) => group.items.length > 0);
}

/** The menu item a page belongs to; the longest match wins, so sub-pages resolve too. */
export function activeNavItem(path: string): WorkspaceNavItem | undefined {
    return workspaceNav
        .flatMap((group) => group.items)
        .filter((item) => {
            if (item.href === '/settings/profile') {
                return (
                    path.startsWith('/settings') ||
                    ['settings', 'privacy', 'terms', 'data-deletion'].some((page) => path === `/dashboard/${page}`)
                );
            }

            if (item.href === '/dashboard/connect' && path.startsWith('/dashboard/whatsapp-accounts')) {
                return true;
            }

            return path === item.href || (item.href !== '/dashboard' && path.startsWith(`${item.href}/`));
        })
        .sort((a, b) => b.href.length - a.href.length)[0];
}
