import { Head, Link } from '@inertiajs/react';
import { ChevronRight, Inbox, Megaphone, Plus } from 'lucide-react';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { ChannelMark, channelMeta } from '@/components/channel-mark';
import { PageHeader } from '@/components/page-header';
import { Button } from '@/components/ui/button';
import { StatusBadge } from '@/components/ui/status-badge';
import ClientLayout from '@/layouts/client-layout';
import { cn } from '@/lib/utils';
import type { DashboardProps } from '@/types/dashboard';

/** Shown wherever there is no real data yet; never substitute an invented figure. */
const NONE = '—';
const formatCost = (cost: string | null | undefined) => (cost == null ? NONE : `$${cost}`);
const formatShare = (part: number, whole: number) => (whole > 0 ? Math.round((part / whole) * 100) : 0);

const formatWait = (seconds: number | null) => {
    if (seconds == null) {
        return NONE;
    }

    if (seconds < 60) {
        return `${seconds} s`;
    }

    return seconds < 3600 ? `${Math.round(seconds / 60)} min` : `${(seconds / 3600).toFixed(1)} h`;
};

export default function Dashboard({
    overview,
    usage = {
        tracked: false,
        marketing: { count: null, cost: null },
        auth: { count: null, cost: null },
        utility: { count: null, cost: null },
        service: { count: null, cost: null },
        total_sent: 0,
        total_cost_usd: null,
    },
    telemetry,
    trends = [],
    recentCampaigns = [],
    liveQueue = [],
}: DashboardProps) {
    const openChats = telemetry.open_threads ?? liveQueue.length;

    return (
        <>
            <Head title="Dashboard" />

            <div className="mx-auto max-w-7xl space-y-5 md:space-y-6">
                <PageHeader title="Dashboard" description="How your customers are being answered, on every channel.">
                    <Button variant="outline" asChild>
                        <Link href="/dashboard/inbox">
                            <Inbox />
                            Open inbox
                        </Link>
                    </Button>
                    <Button asChild>
                        <Link href="/dashboard/campaigns/create">
                            <Plus />
                            New campaign
                        </Link>
                    </Button>
                </PageHeader>

                <AnswerPanel telemetry={telemetry} />

                <section aria-label="Totals" className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border lg:grid-cols-5">
                    <Total label="Open chats" value={openChats} href="/dashboard/inbox" />
                    <Total label="Contacts" value={telemetry.total_contacts ?? 0} href="/dashboard/contacts" />
                    <Total label="Qualified leads" value={telemetry.qualified_leads} href="/dashboard/bookings" />
                    <Total label="Demos booked" value={telemetry.demos_booked} href="/dashboard/bookings" />
                    <Total
                        label="Campaigns"
                        value={overview.campaigns_count}
                        href="/dashboard/campaigns"
                        className="col-span-2 lg:col-span-1"
                    />
                </section>

                <section className="grid gap-5 md:gap-6 lg:grid-cols-3">
                    <Panel title="Messages this week" className="lg:col-span-2">
                        <ActivityChart trends={trends} />
                    </Panel>
                    <Panel title="Delivery">
                        <Delivery telemetry={telemetry} />
                    </Panel>
                </section>

                <section className="grid gap-5 md:gap-6 lg:grid-cols-2">
                    <Panel title="Latest chats" link={{ label: 'Open inbox', href: '/dashboard/inbox' }} flush>
                        {liveQueue.length > 0 ? (
                            <ul className="divide-y">
                                {liveQueue.map((chat) => (
                                    <li key={chat.id}>
                                        <Link
                                            href={`/dashboard/inbox?thread_id=${chat.id}`}
                                            className="flex items-center gap-3 px-5 py-3 transition-colors hover:bg-muted/60 md:px-6"
                                        >
                                            <ChannelMark channel={chat.channel} />
                                            <span className="min-w-0 flex-1">
                                                <span className="flex items-baseline justify-between gap-3">
                                                    <span className="truncate text-sm font-medium">{chat.contact.name}</span>
                                                    <span className="shrink-0 text-2xs text-muted-foreground">
                                                        {chat.updated_at}
                                                    </span>
                                                </span>
                                                <span className="mt-0.5 flex items-center gap-2">
                                                    <span className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
                                                        {chat.last_message || chat.intent_tag || 'No text yet'}
                                                    </span>
                                                    {!chat.bot_active && (
                                                        <span className="shrink-0 rounded-full bg-amber-500/15 px-2 py-0.5 text-2xs font-medium text-amber-700 dark:text-amber-300">
                                                            Your team
                                                        </span>
                                                    )}
                                                </span>
                                            </span>
                                        </Link>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <Empty
                                icon={<Inbox />}
                                title="No open chats"
                                text="New WhatsApp, Instagram and Messenger chats appear here."
                                action={{ label: 'Connect a channel', href: '/dashboard/connect' }}
                            />
                        )}
                    </Panel>

                    <Panel title="Latest campaigns" link={{ label: 'All campaigns', href: '/dashboard/campaigns' }} flush>
                        {recentCampaigns.length > 0 ? (
                            <ul className="divide-y">
                                {recentCampaigns.map((campaign) => {
                                    const target = campaign.target_count ?? 0;

                                    return (
                                        <li key={campaign.id}>
                                            <Link
                                                href={`/dashboard/campaigns/${campaign.id}`}
                                                className="block px-5 py-3 transition-colors hover:bg-muted/60 md:px-6"
                                            >
                                                <span className="flex items-center justify-between gap-3">
                                                    <span className="truncate text-sm font-medium">{campaign.name}</span>
                                                    <StatusBadge status={campaign.status} className="shrink-0" />
                                                </span>
                                                <span className="mt-2 block h-1.5 overflow-hidden rounded-full bg-muted">
                                                    <span
                                                        className="block h-full rounded-full bg-primary"
                                                        style={{ width: `${formatShare(campaign.sent_count, target)}%` }}
                                                    />
                                                </span>
                                                <span className="mt-1.5 flex justify-between gap-3 text-2xs text-muted-foreground tabular-nums">
                                                    <span>
                                                        {campaign.sent_count.toLocaleString()} of {target.toLocaleString()} sent,{' '}
                                                        {campaign.delivered_count.toLocaleString()} delivered
                                                    </span>
                                                    <span className="shrink-0">{campaign.created_at}</span>
                                                </span>
                                            </Link>
                                        </li>
                                    );
                                })}
                            </ul>
                        ) : (
                            <Empty
                                icon={<Megaphone />}
                                title="No campaigns yet"
                                text="Send one approved message to many contacts at once."
                                action={{ label: 'New campaign', href: '/dashboard/campaigns/create' }}
                            />
                        )}
                    </Panel>
                </section>

                <section className="grid gap-5 md:gap-6 lg:grid-cols-2">
                    <Panel title="Channels" link={{ label: 'Manage channels', href: '/dashboard/connect' }} flush>
                        <ul className="divide-y">
                            {(['whatsapp', 'instagram', 'messenger'] as const).map((key) => {
                                const channel = overview[key];

                                return (
                                    <li key={key} className="flex items-center gap-3 px-5 py-3 md:px-6">
                                        <ChannelMark channel={key} />
                                        <div className="min-w-0 flex-1">
                                            <p className="text-sm font-medium">{channelMeta(key).label}</p>
                                            <p className="truncate text-xs text-muted-foreground">
                                                {channel.display_number || channel.username || channel.page_name || 'No account linked'}
                                            </p>
                                        </div>
                                        {channel.connected ? (
                                            <StatusBadge status="active" />
                                        ) : (
                                            <Button variant="outline" size="sm" asChild>
                                                <Link href="/dashboard/connect">Connect</Link>
                                            </Button>
                                        )}
                                    </li>
                                );
                            })}
                        </ul>
                    </Panel>

                    <Panel title="WhatsApp spend">
                        <table className="w-full text-sm">
                            <thead className="text-xs text-muted-foreground">
                                <tr className="border-b text-right">
                                    <th className="pb-2 text-left font-medium">Message type</th>
                                    <th className="pb-2 font-medium">Sent</th>
                                    <th className="pb-2 font-medium">Cost</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y text-right tabular-nums">
                                {(
                                    [
                                        ['Marketing', usage.marketing],
                                        ['Login codes', usage.auth],
                                        ['Order and account updates', usage.utility],
                                        ['Customer service', usage.service],
                                    ] as const
                                ).map(([label, row]) => (
                                    <tr key={label}>
                                        <td className="py-2.5 text-left">{label}</td>
                                        <td>{row?.count ?? NONE}</td>
                                        <td>{formatCost(row?.cost)}</td>
                                    </tr>
                                ))}
                            </tbody>
                            <tfoot className="border-t text-right font-semibold tabular-nums">
                                <tr>
                                    <td className="pt-3 text-left">Total</td>
                                    <td className="pt-3">{usage.total_sent ?? telemetry.total_sent}</td>
                                    <td className="pt-3">{formatCost(usage.total_cost_usd)}</td>
                                </tr>
                            </tfoot>
                        </table>
                        <p className="mt-4 text-xs text-muted-foreground">
                            {!usage.tracked && 'Costs appear once messages record their Meta price type. '}
                            <a
                                href="https://developers.facebook.com/docs/whatsapp/pricing"
                                target="_blank"
                                rel="noreferrer"
                                className="font-medium text-primary underline-offset-4 hover:underline"
                            >
                                See Meta’s prices
                            </a>
                        </p>
                    </Panel>
                </section>
            </div>
        </>
    );
}

/** Who is answering customers: blue is the AI, amber is your team, here and in the inbox. */
function AnswerPanel({ telemetry }: Pick<DashboardProps, 'telemetry'>) {
    const total = telemetry.ai_replies + telemetry.staff_replies;
    const aiShare = formatShare(telemetry.ai_replies, total);
    const waiting = telemetry.waiting_for_person;

    return (
        <section aria-label="Who is answering" className="overflow-hidden rounded-2xl bg-sidebar bg-chevrons text-white dark:border">
            <div className="grid gap-8 p-5 md:p-8 lg:grid-cols-[1.7fr_1fr] lg:gap-12">
                <div>
                    <h2 className="text-base text-sidebar-foreground">
                        {total > 0 ? 'Replies written by the AI' : 'No replies sent yet'}
                    </h2>
                    <p className="mt-1 text-6xl font-semibold tracking-tight md:text-7xl">{total > 0 ? `${aiShare}%` : NONE}</p>
                    <div className="mt-6 flex h-3.5 gap-0.5 overflow-hidden rounded-full bg-white/10" aria-hidden>
                        {telemetry.ai_replies > 0 && <span className="bg-[#3a9be0]" style={{ flexGrow: telemetry.ai_replies }} />}
                        {telemetry.staff_replies > 0 && <span className="bg-[#cf8714]" style={{ flexGrow: telemetry.staff_replies }} />}
                    </div>
                    <dl className="mt-3 flex flex-wrap justify-between gap-x-6 gap-y-1 text-sm text-sidebar-foreground">
                        <div className="flex items-center gap-2">
                            <span className="size-2.5 rounded-full bg-[#3a9be0]" />
                            <dt>AI</dt>
                            <dd className="font-semibold text-white">{telemetry.ai_replies.toLocaleString()} replies</dd>
                        </div>
                        <div className="flex items-center gap-2">
                            <span className="size-2.5 rounded-full bg-[#cf8714]" />
                            <dt>Your team</dt>
                            <dd className="font-semibold text-white">{telemetry.staff_replies.toLocaleString()} replies</dd>
                        </div>
                    </dl>
                </div>

                <div className="flex flex-col divide-y divide-white/10 border-white/10 max-lg:border-t lg:border-l lg:pl-12">
                    <Link
                        href="/dashboard/inbox"
                        className="group flex min-h-14 flex-1 items-center justify-between gap-4 rounded-md py-3 outline-hidden focus-visible:ring-2 focus-visible:ring-sidebar-ring"
                    >
                        <span className="text-sm text-sidebar-foreground group-hover:text-white">Chats waiting for a person</span>
                        <span
                            className={cn(
                                'flex items-center gap-1 text-2xl font-semibold',
                                waiting > 0 && 'text-[#f2a93b]',
                            )}
                        >
                            {waiting}
                            <ChevronRight className="size-5 transition-transform group-hover:translate-x-0.5" />
                        </span>
                    </Link>
                    <div className="flex min-h-14 flex-1 items-center justify-between gap-4 py-3">
                        <span className="text-sm text-sidebar-foreground">Typical wait for a first reply</span>
                        <span className="text-2xl font-semibold whitespace-nowrap">{formatWait(telemetry.median_first_reply_seconds)}</span>
                    </div>
                    <div className="flex min-h-14 flex-1 items-center justify-between gap-4 py-3">
                        <span className="text-sm text-sidebar-foreground">
                            {telemetry.resolution_rate == null ? 'Solved without a person, once chats are resolved' : 'Solved without a person'}
                        </span>
                        <span className="text-2xl font-semibold">
                            {telemetry.resolution_rate == null ? NONE : `${telemetry.resolution_rate}%`}
                        </span>
                    </div>
                </div>
            </div>
        </section>
    );
}

function Total({ label, value, href, className }: { label: string; value: number; href: string; className?: string }) {
    return (
        <Link href={href} className={cn('bg-card px-5 py-4 transition-colors hover:bg-accent', className)}>
            <span className="block text-2xl font-semibold tracking-tight">{value.toLocaleString()}</span>
            <span className="text-sm text-muted-foreground">{label}</span>
        </Link>
    );
}

function Panel({
    title,
    link,
    flush = false,
    className,
    children,
}: {
    title: string;
    link?: { label: string; href: string };
    /** Lists run to the edges of the panel. */
    flush?: boolean;
    className?: string;
    children: ReactNode;
}) {
    return (
        <div className={cn('flex min-w-0 flex-col rounded-xl border bg-card', className)}>
            <div className="flex min-h-14 items-center justify-between gap-4 px-5 pt-1 md:px-6">
                <h2 className="text-base font-semibold">{title}</h2>
                {link && (
                    <Link href={link.href} className="py-2 text-sm font-medium text-primary underline-offset-4 hover:underline">
                        {link.label}
                    </Link>
                )}
            </div>
            <div className={cn('flex-1', flush ? 'border-t' : 'px-5 pb-5 md:px-6 md:pb-6')}>{children}</div>
        </div>
    );
}

function Empty({
    icon,
    title,
    text,
    action,
}: {
    icon: ReactNode;
    title: string;
    text: string;
    action: { label: string; href: string };
}) {
    return (
        <div className="flex flex-col items-center px-6 py-10 text-center [&>svg]:size-7 [&>svg]:text-muted-foreground">
            {icon}
            <p className="mt-3 text-sm font-medium">{title}</p>
            <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            <Button variant="outline" size="sm" className="mt-4" asChild>
                <Link href={action.href}>{action.label}</Link>
            </Button>
        </div>
    );
}

function ActivityChart({ trends }: Pick<DashboardProps, 'trends'>) {
    const [active, setActive] = useState<number | null>(null);
    const peak = Math.max(4, ...trends.flatMap((day) => [day.inbound_count, day.outbound_count]));
    // A round top value, so the middle line is a whole number too.
    const step = 10 ** Math.floor(Math.log10(peak)) / 2;
    const top = Math.max(2, Math.ceil(peak / step / 2) * step * 2);
    const shown = active === null ? null : trends[active];
    const sum = (key: 'inbound_count' | 'outbound_count') =>
        trends.reduce((total, day) => total + (shown ? 0 : day[key]), shown?.[key] ?? 0).toLocaleString();

    return (
        <figure>
            <figcaption className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm">
                <span className="min-w-20 text-muted-foreground">{shown ? shown.day || shown.date : 'All 7 days'}</span>
                <span className="flex items-center gap-2">
                    <span className="size-2.5 rounded-sm bg-chart-3" />
                    From customers <b className="font-semibold">{sum('inbound_count')}</b>
                </span>
                <span className="flex items-center gap-2">
                    <span className="size-2.5 rounded-sm bg-chart-1" />
                    Replies <b className="font-semibold">{sum('outbound_count')}</b>
                </span>
            </figcaption>
            <div className="mt-4 flex gap-3">
                <div className="flex h-44 flex-col justify-between text-right text-2xs text-muted-foreground tabular-nums md:h-52" aria-hidden>
                    {[top, top / 2, 0].map((value) => (
                        <span key={value} className="-my-2">
                            {value}
                        </span>
                    ))}
                </div>
                <div className="relative flex-1">
                    <div className="absolute inset-x-0 top-0 flex h-44 flex-col justify-between md:h-52" aria-hidden>
                        {[0, 1, 2].map((line) => (
                            <span key={line} className="border-t" />
                        ))}
                    </div>
                    <ol className="relative grid auto-cols-fr grid-flow-col">
                        {trends.map((day, index) => (
                            <li key={day.date}>
                                <button
                                    type="button"
                                    onMouseEnter={() => setActive(index)}
                                    onMouseLeave={() => setActive(null)}
                                    onFocus={() => setActive(index)}
                                    onBlur={() => setActive(null)}
                                    aria-label={`${day.day || day.date}: ${day.inbound_count} from customers, ${day.outbound_count} replies`}
                                    className="block w-full rounded-lg outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
                                >
                                    <span
                                        className={cn(
                                            'flex h-44 items-end justify-center gap-0.5 rounded-t-lg transition-colors md:h-52',
                                            active === index && 'bg-muted/70',
                                        )}
                                    >
                                        <span
                                            className="w-1/4 max-w-5 rounded-t bg-chart-3"
                                            style={{ height: `${(day.inbound_count / top) * 100}%` }}
                                        />
                                        <span
                                            className="w-1/4 max-w-5 rounded-t bg-chart-1"
                                            style={{ height: `${(day.outbound_count / top) * 100}%` }}
                                        />
                                    </span>
                                    <span className="mt-2 block text-2xs text-muted-foreground">{day.day || day.date.slice(5)}</span>
                                </button>
                            </li>
                        ))}
                    </ol>
                </div>
            </div>
        </figure>
    );
}

function Delivery({ telemetry }: Pick<DashboardProps, 'telemetry'>) {
    const { total_sent: sent, total_delivered: delivered, total_failed: failed, delivery_rate: rate } = telemetry;
    const rows = [
        { label: 'Delivered', value: delivered, bar: 'bg-chart-4' },
        { label: 'Failed', value: failed, bar: 'bg-chart-5' },
        { label: 'On the way', value: Math.max(0, sent - delivered - failed), bar: 'bg-slate-400' },
    ];

    return (
        <div>
            <p className="text-4xl font-semibold tracking-tight">{rate == null ? NONE : `${rate}%`}</p>
            <p className="mt-1 text-sm text-muted-foreground">
                {rate == null
                    ? 'The delivery rate appears after your first message.'
                    : `of ${sent.toLocaleString()} sent messages reached the customer`}
            </p>
            <dl className="mt-6 space-y-4">
                {rows.map((row) => (
                    <div key={row.label}>
                        <div className="flex justify-between text-sm">
                            <dt>{row.label}</dt>
                            <dd className="font-medium tabular-nums">{row.value.toLocaleString()}</dd>
                        </div>
                        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                            <div className={cn('h-full rounded-full', row.bar)} style={{ width: `${formatShare(row.value, sent)}%` }} />
                        </div>
                    </div>
                ))}
            </dl>
        </div>
    );
}

Dashboard.layout = (page: ReactNode) => <ClientLayout>{page}</ClientLayout>;
