import { MessageSquare, Search } from 'lucide-react';
import * as React from 'react';
import { ChannelMark } from '@/components/channel-mark';
import { SidebarTrigger } from '@/components/ui/sidebar';
import { cn } from '@/lib/utils';

export interface ContactDetails {
    id: string;
    name: string;
    full_name?: string;
    phone_number?: string;
    phone?: string;
    email?: string | null;
    company_name?: string | null;
    industry?: string | null;
    lead_stage?: string | null;
    internal_notes?: string | null;
    notes?: string | null;
    updated_at?: string | null;
}

export interface ThreadItem {
    id: string;
    channel_type: 'whatsapp' | 'instagram' | 'messenger';
    status: 'open' | 'unassigned' | 'resolved' | 'human_takeover';
    bot_active: boolean;
    last_message_at: string | null;
    last_message_preview: string;
    unread_count?: number;
    session_remaining: number;
    is_session_open: boolean;
    session_formatted: string;
    session_countdown?: string;
    contact?: ContactDetails | null;
}

interface ConversationListProps {
    threads: ThreadItem[];
    selectedThreadId: string | null;
    onSelectThread: (threadId: string) => void;
    openCount?: number;
    className?: string;
}

export function ConversationList({
    threads,
    selectedThreadId,
    onSelectThread,
    openCount = 0,
    className = 'flex',
}: ConversationListProps) {
    const [searchQuery, setSearchQuery] = React.useState('');
    const [channelFilter, setChannelFilter] = React.useState<
        'all' | 'whatsapp' | 'instagram' | 'messenger'
    >('all');
    const [statusTab, setStatusTab] = React.useState<
        'open' | 'unassigned' | 'resolved'
    >('open');

    const filteredThreads = React.useMemo(() => {
        const matching = threads.filter((thread) => {
            // Channel filter
            if (
                channelFilter !== 'all' &&
                thread.channel_type !== channelFilter
            ) {
                return false;
            }

            // Status filter
            if (statusTab === 'resolved' && thread.status !== 'resolved') {
                return false;
            }

            if (statusTab === 'unassigned' && thread.status !== 'unassigned') {
                return false;
            }

            if (statusTab === 'open' && thread.status === 'resolved') {
                return false;
            }

            // Search filter
            if (searchQuery.trim()) {
                const query = searchQuery.toLowerCase();
                const contactName = (
                    thread.contact?.name ||
                    thread.contact?.full_name ||
                    ''
                ).toLowerCase();
                const phone = (
                    thread.contact?.phone_number ||
                    thread.contact?.phone ||
                    ''
                ).toLowerCase();
                const preview = (
                    thread.last_message_preview || ''
                ).toLowerCase();

                return (
                    contactName.includes(query) ||
                    phone.includes(query) ||
                    preview.includes(query)
                );
            }

            return true;
        });

        // Conversations waiting for a person come first; the rest keep their order.
        return [
            ...matching.filter((t) => t.status === 'human_takeover'),
            ...matching.filter((t) => t.status !== 'human_takeover'),
        ];
    }, [threads, channelFilter, statusTab, searchQuery]);

    const getInitials = (name?: string) => {
        if (!name) {
            return 'CU';
        }

        const parts = name.trim().split(/\s+/);

        if (parts.length >= 2) {
            return (parts[0][0] + parts[1][0]).toUpperCase();
        }

        return name.slice(0, 2).toUpperCase();
    };

    const formatDisplayTime = (isoString?: string | null) => {
        if (!isoString) {
            return '';
        }

        const d = new Date(isoString);

        if (isNaN(d.getTime())) {
            return '';
        }

        const now = new Date();
        const diffDays = Math.floor(
            (now.getTime() - d.getTime()) / (1000 * 60 * 60 * 24),
        );

        if (diffDays === 0) {
            return d.toLocaleTimeString([], {
                hour: 'numeric',
                minute: '2-digit',
            });
        }

        if (diffDays === 1) {
            return 'Yesterday';
        }

        return d.toLocaleDateString([], { month: 'short', day: '2-digit' });
    };

    return (
        <aside className={`${className} h-full w-full shrink-0 flex-col overflow-hidden border-r bg-card select-none max-md:pb-14 lg:w-[320px]`}>
            {/* Header & Count */}
            <div className="flex items-center justify-between h-16 shrink-0 px-4">
                <div className="flex items-center gap-2">
                    <SidebarTrigger className="-ml-2 max-md:hidden" />
                    <h2 className="text-xl font-semibold tracking-tight">
                        Inbox
                    </h2>
                    <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                        {openCount} open
                    </span>
                </div>
            </div>

            {/* Search Bar */}
            <div className="px-4 pb-3">
                <div className="relative">
                    <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                    <input
                        type="text"
                        aria-label="Search messages and contacts"
                        placeholder="Search chats"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="h-10 w-full rounded-lg bg-muted pr-3 pl-9 text-sm outline-none placeholder:text-muted-foreground focus:ring-2 focus:ring-ring"
                    />
                </div>
            </div>

            {/* Channel Filter Pills */}
            <div className="no-scrollbar flex items-center gap-1 overflow-x-auto px-4 pb-2">
                {(
                    [
                        { id: 'all', label: 'All' },
                        { id: 'whatsapp', label: 'WhatsApp' },
                        { id: 'instagram', label: 'Instagram' },
                        { id: 'messenger', label: 'Messenger' },
                    ] as const
                ).map((c) => {
                    const isActive = channelFilter === c.id;

                    return (
                        <button
                            key={c.id}
                            type="button"
                            onClick={() => setChannelFilter(c.id)}
                            className={`h-9 shrink-0 rounded-full px-3 text-xs font-medium transition-colors md:h-8 md:px-2.5 ${
                                isActive
                                    ? 'bg-foreground text-background'
                                    : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                            }`}
                        >
                            {c.label}
                        </button>
                    );
                })}
            </div>

            {/* Status Filter Tabs */}
            <div className="flex items-center gap-5 border-b px-4">
                {(
                    [
                        { id: 'open', label: 'Open' },
                        { id: 'unassigned', label: 'Unassigned' },
                        { id: 'resolved', label: 'Resolved' },
                    ] as const
                ).map((tab) => {
                    const isActive = statusTab === tab.id;

                    return (
                        <button
                            key={tab.id}
                            type="button"
                            onClick={() => setStatusTab(tab.id)}
                            className={`-mb-px h-10 border-b-2 text-sm font-medium transition-colors ${
                                isActive
                                    ? 'border-primary text-foreground'
                                    : 'border-transparent text-muted-foreground hover:text-foreground'
                            }`}
                        >
                            {tab.label}
                        </button>
                    );
                })}
            </div>

            {/* Thread List Items */}
            <div className="flex-1 overflow-y-auto">
                {filteredThreads.length === 0 ? (
                    <div className="flex h-48 flex-col items-center justify-center p-8 text-center">
                        <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-400 dark:bg-slate-800">
                            <MessageSquare className="h-5 w-5 stroke-[1.5]" />
                        </div>
                        <p className="text-sm font-medium">
                            No chats here
                        </p>
                        <p className="mt-1 text-sm text-muted-foreground">
                            {searchQuery ||
                            channelFilter !== 'all' ||
                            statusTab !== 'open'
                                ? 'Try another filter or search.'
                                : 'New customer messages appear here.'}
                        </p>
                    </div>
                ) : (
                    filteredThreads.map((thread) => {
                        const isSelected = thread.id === selectedThreadId;
                        const contactName =
                            thread.contact?.name ||
                            thread.contact?.full_name ||
                            'Customer';
                        const initials = getInitials(contactName);
                        const displayTime = formatDisplayTime(
                            thread.last_message_at,
                        );
                        const isUnread = Boolean(thread.unread_count);

                        return (
                            <button
                                key={thread.id}
                                type="button"
                                aria-current={isSelected}
                                onClick={() => onSelectThread(thread.id)}
                                className={cn(
                                    'relative flex w-full items-center gap-3 px-4 py-3 text-left outline-hidden transition-colors focus-visible:bg-muted',
                                    isSelected
                                        ? 'lg:bg-accent lg:before:absolute lg:before:inset-y-0 lg:before:left-0 lg:before:w-1 lg:before:bg-primary'
                                        : 'hover:bg-muted/60',
                                )}
                            >
                                <span className="relative shrink-0">
                                    <span className="flex size-11 items-center justify-center rounded-full bg-secondary text-sm font-medium text-secondary-foreground">
                                        {initials}
                                    </span>
                                    <span className="absolute -right-1 -bottom-1 rounded-full bg-card p-0.5">
                                        <ChannelMark
                                            channel={thread.channel_type}
                                            className="size-4 rounded-full [&>svg]:size-2.5"
                                        />
                                    </span>
                                </span>
                                <span className="min-w-0 flex-1">
                                    <span className="flex items-baseline justify-between gap-2">
                                        <span className={cn('truncate text-sm', isUnread ? 'font-semibold' : 'font-medium')}>
                                            {contactName}
                                        </span>
                                        <span className={cn('shrink-0 text-2xs', isUnread ? 'font-medium text-primary' : 'text-muted-foreground')}>
                                            {displayTime}
                                        </span>
                                    </span>
                                    <span className="mt-0.5 flex items-center gap-2">
                                        <span
                                            className={cn(
                                                'min-w-0 flex-1 truncate text-xs',
                                                isUnread ? 'text-foreground' : 'text-muted-foreground',
                                            )}
                                        >
                                            {thread.last_message_preview}
                                        </span>
                                        <StateBadge thread={thread} />
                                        {isUnread && (
                                            <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-primary px-1.5 text-2xs font-semibold text-primary-foreground">
                                                {thread.unread_count}
                                            </span>
                                        )}
                                    </span>
                                </span>
                            </button>
                        );
                    })
                )}
            </div>
        </aside>
    );
}

/** Who is handling the conversation: the AI, a person, or nobody any more. */
export function StateBadge({
    thread,
}: {
    thread: Pick<ThreadItem, 'status' | 'bot_active'>;
}) {
    const [label, style] =
        thread.status === 'resolved'
            ? [
                  'Resolved',
                  'bg-muted text-muted-foreground',
              ]
            : !thread.bot_active || thread.status === 'human_takeover'
              ? [
                    'Your team',
                    'bg-amber-500/18 text-amber-700 dark:text-amber-300',
                ]
              : [
                    'AI',
                    'bg-brand-500/14 text-brand-700 dark:text-brand-300',
                ];

    return (
        <span
            className={`shrink-0 rounded-full px-2 py-0.5 text-2xs font-medium ${style}`}
        >
            {label}
        </span>
    );
}
