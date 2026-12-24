import { ArrowLeft, Bot, Check, Clock, PanelRight, UserRound } from 'lucide-react';
import * as React from 'react';
import { ChannelMark, channelMeta } from '@/components/channel-mark';
import { cn } from '@/lib/utils';
import type { ContactDetails, ThreadItem } from './ConversationList';
import { MessageBubble } from './MessageBubble';
import { MessageComposer } from './MessageComposer';

export interface ThreadMessage {
    id: string;
    thread_id?: string;
    direction: 'inbound' | 'outbound';
    message_type?: string;
    content: string;
    media_url?: string | null;
    media_mime_type?: string | null;
    whisper_transcript?: string | null;
    media_deleted?: boolean;
    status?: string;
    is_ai_generated?: boolean;
    ai_model?: string | null;
    detected_intent?: string | null;
    latency_ms?: number | null;
    confidence_score?: number | null;
    frustration_score?: number | null;
    campaign_name?: string | null;
    telemetry?: {
        crag_quality?: string;
        guardrail_triggered?: boolean;
        rag_rewritten_query?: string | null;
        documents?: { title: string; score: number }[];
        tools?: { name: string; status: string }[];
        steps?: Record<string, number>;
        model_calls?: number;
        total_tokens?: number;
        estimated_cost_usd?: number | null;
    } | null;
    rag_chunk?: {
        id?: string;
        title?: string;
        snippet?: string;
        content?: string;
        score?: number;
        source?: string;
    } | null;
    created_at: string;
    formatted_time?: string;
    date_group?: string;
}

interface MessageThreadProps {
    thread: ThreadItem | null;
    contact: ContactDetails | null;
    messages: ThreadMessage[];
    onSendMessage: (
        content: string,
        isInternalNote: boolean,
    ) => Promise<boolean>;
    loading?: boolean;
    showCustomerDetails?: boolean;
    onToggleCustomerDetails?: () => void;
    onChangeState: (action: 'take-over' | 'return-to-ai' | 'resolve') => void;
    onBack: () => void;
    className?: string;
    templates?: any[];
    onSendTemplate?: (
        templateId: string,
        templateName: string,
        variables?: Record<string, string>,
    ) => Promise<boolean>;
}

const formatTimeLeft = (seconds: number) =>
    seconds < 3600 ? `${Math.max(1, Math.floor(seconds / 60))}m` : `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;

const formatDay = (value?: string) => {
    if (!value) {
        return '';
    }

    const day = new Date(value);
    const yesterday = new Date();
    yesterday.setDate(yesterday.getDate() - 1);

    if (day.toDateString() === new Date().toDateString()) {
        return 'Today';
    }

    return day.toDateString() === yesterday.toDateString()
        ? 'Yesterday'
        : day.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
};

export function MessageThread({
    thread,
    contact,
    messages,
    onSendMessage,
    loading = false,
    showCustomerDetails = true,
    onToggleCustomerDetails,
    onChangeState,
    onBack,
    className = 'flex',
    templates = [],
    onSendTemplate,
}: MessageThreadProps) {
    const scrollContainerRef = React.useRef<HTMLDivElement>(null);
    const [secondsRemaining, setSecondsRemaining] = React.useState<number>(
        thread?.session_remaining ?? 0,
    );

    // Synchronize seconds remaining when thread changes
    React.useEffect(() => {
        if (thread) {
            setSecondsRemaining(thread.session_remaining ?? 0);
        }
    }, [thread?.id, thread?.session_remaining]);

    // Live countdown timer ticking every second
    React.useEffect(() => {
        if (secondsRemaining <= 0) {
            return;
        }

        const timer = setInterval(() => {
            setSecondsRemaining((prev) => Math.max(0, prev - 1));
        }, 1000);

        return () => clearInterval(timer);
    }, [secondsRemaining]);

    // Auto-scroll to bottom on message updates
    React.useEffect(() => {
        if (scrollContainerRef.current) {
            scrollContainerRef.current.scrollTop =
                scrollContainerRef.current.scrollHeight;
        }
    }, [messages, loading]);

    if (!thread) {
        return (
            <section className="hidden h-full min-w-0 flex-1 flex-col items-center justify-center bg-background p-8 text-center select-none lg:flex">
                <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl border border-brand-200/60 bg-brand-50 text-brand-600 shadow-xs dark:border-brand-800/40 dark:bg-brand-950/40 dark:text-brand-400">
                    <Bot className="h-7 w-7 stroke-[1.5]" />
                </div>
                <h3 className="text-sm font-bold text-foreground">
                    Pick a chat to read it
                </h3>
                <p className="mt-1 max-w-sm text-xs leading-relaxed text-muted-foreground">
                    WhatsApp, Instagram and Messenger chats all open here.
                </p>
            </section>
        );
    }

    const customerName = contact?.name || contact?.full_name || 'Customer';
    const initials = customerName
        .split(/\s+/)
        .map((p) => p[0])
        .join('')
        .slice(0, 2)
        .toUpperCase();
    const phone = contact?.phone_number || contact?.phone || '';
    const company = contact?.company_name || '';
    const subtitle = [phone, company].filter(Boolean).join(', ');

    const isSessionActive = secondsRemaining > 0;
    const isResolved = thread.status === 'resolved';
    const needsPerson =
        !isResolved &&
        (!thread.bot_active || thread.status === 'human_takeover');

    return (
        <section className={cn(className, 'h-full min-w-0 flex-1 flex-col overflow-hidden bg-background')}>
            <div className="flex h-16 shrink-0 items-center gap-3 border-b bg-card pr-3 pl-2 lg:pl-5">
                <button
                    type="button"
                    onClick={onBack}
                    aria-label="Back to chats"
                    className="flex size-10 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted lg:hidden"
                >
                    <ArrowLeft className="size-5" />
                </button>
                <button
                    type="button"
                    onClick={onToggleCustomerDetails}
                    aria-label={`${showCustomerDetails ? 'Hide' : 'Show'} details of ${customerName}`}
                    className="-ml-2 flex min-w-0 flex-1 items-center gap-3 rounded-lg p-1.5 text-left hover:bg-muted lg:flex-initial"
                >
                    <span className="hidden size-10 shrink-0 items-center justify-center rounded-full bg-secondary text-sm font-medium text-secondary-foreground sm:flex">
                        {initials}
                    </span>
                    <span className="min-w-0">
                        <span className="flex items-center gap-2">
                            <span className="truncate font-semibold">{customerName}</span>
                            <ChannelMark channel={thread.channel_type} className="size-5 rounded-full [&>svg]:size-3" />
                        </span>
                        <span className="block truncate text-xs text-muted-foreground">
                            {subtitle || channelMeta(thread.channel_type).label}
                        </span>
                    </span>
                </button>
                <div className="ml-auto flex shrink-0 items-center gap-1">
                    <span
                        title="Free replies are allowed for 24 hours after the customer’s last message."
                        className={cn(
                            'flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium',
                            isSessionActive ? 'text-muted-foreground' : 'bg-amber-500/15 text-amber-700 dark:text-amber-300',
                        )}
                    >
                        <Clock className="size-3.5" />
                        {isSessionActive ? (
                            <>
                                {formatTimeLeft(secondsRemaining)}
                                <span className="hidden xl:inline">to reply</span>
                            </>
                        ) : (
                            'Template only'
                        )}
                    </span>
                    {onToggleCustomerDetails && (
                        <button
                            type="button"
                            onClick={onToggleCustomerDetails}
                            className={cn(
                                'hidden size-10 items-center justify-center rounded-lg hover:bg-muted md:flex',
                                showCustomerDetails ? 'text-primary' : 'text-muted-foreground',
                            )}
                            aria-label={showCustomerDetails ? 'Hide customer details' : 'Show customer details'}
                            title={showCustomerDetails ? 'Hide customer details' : 'Show customer details'}
                        >
                            <PanelRight className="size-4.5" />
                        </button>
                    )}
                </div>
            </div>

            {/* Who is answering, and the controls to change it */}
            <div
                className={cn(
                    'flex shrink-0 items-center justify-between gap-3 border-b px-4 py-2 text-sm md:px-5',
                    needsPerson
                        ? 'bg-amber-100/70 text-amber-950 dark:bg-amber-500/12 dark:text-amber-100'
                        : isResolved
                          ? 'bg-card'
                          : 'bg-brand-50 text-brand-900 dark:bg-brand-500/12 dark:text-brand-100',
                )}
            >
                <span className="flex min-w-0 items-center gap-2 leading-snug">
                    {needsPerson ? <UserRound className="size-4 shrink-0" /> : isResolved ? <Check className="size-4 shrink-0" /> : <Bot className="size-4 shrink-0" />}
                    <span>
                        {isResolved
                            ? 'Resolved. Opens again if the customer writes.'
                            : needsPerson
                              ? 'Your team is answering. The AI is paused.'
                              : 'The AI is answering this chat.'}
                    </span>
                </span>
                <div className="flex shrink-0 gap-2">
                    <StateButton onClick={() => onChangeState(needsPerson || isResolved ? 'return-to-ai' : 'take-over')}>
                        {needsPerson || isResolved ? 'Return to AI' : 'Take over'}
                    </StateButton>
                    {!isResolved && <StateButton onClick={() => onChangeState('resolve')}>Resolve</StateButton>}
                </div>
            </div>

            {/* Message Stream */}
            <div
                ref={scrollContainerRef}
                tabIndex={0}
                role="log"
                aria-label="Messages"
                className="flex-1 overflow-y-auto overscroll-contain px-4 py-4 outline-hidden md:px-6"
            >
                <div className="mx-auto flex max-w-3xl flex-col gap-3">
                    {loading ? (
                        <p className="animate-pulse py-8 text-center text-sm text-muted-foreground">Loading messages…</p>
                    ) : messages.length === 0 ? (
                        <p className="py-12 text-center text-sm text-muted-foreground">No messages in this chat yet.</p>
                    ) : (
                        messages.map((msg, index) => {
                            const day = formatDay(msg.created_at);

                            return (
                                <React.Fragment key={msg.id}>
                                    {day !== formatDay(messages[index - 1]?.created_at) && (
                                        <p className="py-2 text-center text-xs font-medium text-muted-foreground">{day}</p>
                                    )}
                                    <MessageBubble message={msg} />
                                </React.Fragment>
                            );
                        })
                    )}
                </div>
            </div>

            {/* Bottom Message Composer */}
            <MessageComposer
                customerName={customerName}
                onSendMessage={onSendMessage}
                disabled={loading}
                isWindowExpired={Boolean(
                    thread &&
                    (!thread.is_session_open || secondsRemaining <= 0),
                )}
                templates={templates}
                onSendTemplate={onSendTemplate}
            />
        </section>
    );
}

function StateButton({
    onClick,
    children,
}: {
    onClick: () => void;
    children: React.ReactNode;
}) {
    return (
        <button
            type="button"
            onClick={onClick}
            className="h-9 rounded-lg border border-input bg-card px-3 text-xs font-medium whitespace-nowrap text-foreground transition-colors hover:bg-muted"
        >
            {children}
        </button>
    );
}
