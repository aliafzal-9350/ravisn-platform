import { Head } from '@inertiajs/react';
import {
    CheckCircle2,
    Flame,
    Search,
    FileText,
    TrendingUp,
    User,
    } from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { ChannelMark, channelMeta } from '@/components/channel-mark';
import { PageHeader } from '@/components/page-header';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { DataTable } from '@/components/ui/data-table';
import type { Column } from '@/components/ui/data-table';
import { Input } from '@/components/ui/input';
import {
    Sheet,
    SheetContent,
    SheetDescription,
    SheetHeader,
    SheetTitle,
} from '@/components/ui/sheet';

interface Lead {
    id: string;
    name: string;
    phone: string | null;
    handle?: string | null;
    // null means nothing is recorded; it is shown as such, never filled in.
    channel_type: 'whatsapp' | 'instagram' | 'messenger' | null;
    industry: string | null;
    budget: string | null;
    meeting_scheduled_at: string | null;
    lead_score: number | null;
    lead_classification: 'Qualified' | 'Hot' | 'Warm' | 'Cold' | null;
    last_contacted_at: string | null;
    thread_id?: string | null;
}

interface BookingsProps {
    leads: Lead[];
    summaryStats: {
        total_leads: number;
        qualified_count: number;
        hot_count: number;
        avg_lead_score: number | null;
    };
}

const NotRecorded = () => <span className="text-muted-foreground">Not recorded</span>;

export default function BookingsIndex({ leads = [], summaryStats }: BookingsProps) {
    const [searchQuery, setSearchQuery] = React.useState('');
    const [filterCategory, setFilterCategory] = React.useState<'all' | 'Qualified' | 'Hot' | 'Warm' | 'Cold'>('all');
    const [selectedLead, setSelectedLead] = React.useState<Lead | null>(null);
    const [drawerOpen, setDrawerOpen] = React.useState(false);
    const [drawerData, setDrawerData] = React.useState<any>(null);
    const [loadingSummary, setLoadingSummary] = React.useState(false);

    const filteredLeads = leads.filter((lead) => {
        const matchesSearch =
            lead.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
            (lead.phone ?? '').includes(searchQuery) ||
            (lead.industry ?? '').toLowerCase().includes(searchQuery.toLowerCase());

        if (!matchesSearch) {
return false;
}

        if (filterCategory !== 'all') {
return lead.lead_classification === filterCategory;
}

        return true;
    });

    const handleOpenSummary = async (lead: Lead) => {
        setSelectedLead(lead);
        setDrawerOpen(true);
        setDrawerData(null); // never show the previous lead's details under this name
        setLoadingSummary(true);

        try {
            const res = await fetch(`/dashboard/bookings/${lead.id}/summary`);

            if (res.ok) {
                const data = await res.json();
                setDrawerData(data);
            } else {
                toast.error('Failed to load lead summary.');
            }
        } catch {
            toast.error('An error occurred loading lead details.');
        } finally {
            setLoadingSummary(false);
        }
    };

    const getScoreBadge = (classification: string | null, score: number | null) => {
        if (classification === null) {
            return (
                <Badge variant="outline" className="border-dashed border-border text-muted-foreground text-2xs">
                    Not scored yet
                </Badge>
            );
        }

        const points = score === null ? '' : ` (${score})`;

        switch (classification) {
            case 'Qualified':
                return (
                    <Badge className="bg-brand-600 hover:bg-brand-700 text-white font-bold gap-1 text-2xs">
                        <CheckCircle2 className="h-3 w-3" />
                        <span>Qualified{points}</span>
                    </Badge>
                );
            case 'Hot':
                return (
                    <Badge className="bg-amber-600 hover:bg-amber-700 text-white font-bold gap-1 text-2xs">
                        <Flame className="h-3 w-3" />
                        <span>Hot{points}</span>
                    </Badge>
                );
            case 'Warm':
                return (
                    <Badge variant="outline" className="border-amber-500/40 text-amber-600 dark:text-amber-400 font-semibold gap-1 text-2xs">
                        <TrendingUp className="h-3 w-3" />
                        <span>Warm{points}</span>
                    </Badge>
                );
            default:
                return (
                    <Badge variant="outline" className="border-border text-muted-foreground gap-1 text-2xs">
                        <span>Cold{points}</span>
                    </Badge>
                );
        }
    };

    const columns: Column<Lead>[] = [
        {
            header: 'Name',
            accessorKey: 'name',
            mobile: 'title',
            cell: (lead) => (
                <span className="flex items-center gap-3">
                    {lead.channel_type ? (
                        <ChannelMark channel={lead.channel_type} />
                    ) : (
                        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                            <User className="size-4" />
                        </span>
                    )}
                    <span className="min-w-0">
                        <span className="block font-semibold text-foreground">{lead.name}</span>
                        <span className="block text-xs text-muted-foreground">
                            {lead.phone ?? lead.handle ?? (lead.channel_type ? '' : 'No chat yet')}
                        </span>
                    </span>
                </span>
            ),
        },
        { header: 'Industry', cell: (lead) => lead.industry ?? <NotRecorded /> },
        { header: 'Budget', cell: (lead) => lead.budget ?? <NotRecorded /> },
        { header: 'Meeting', cell: (lead) => lead.meeting_scheduled_at ?? <span className="text-muted-foreground">Not booked</span> },
        { header: 'Score', cell: (lead) => getScoreBadge(lead.lead_classification, lead.lead_score) },
        {
            header: '',
            mobile: 'footer',
            cell: (lead) => (
                <Button variant="ghost" size="sm" onClick={() => handleOpenSummary(lead)}>
                    View summary
                </Button>
            ),
        },
    ];

    return (
        <>
            <Head title="Leads" />

            <div className="flex flex-col gap-6 text-left">
                {/* Header */}
                <PageHeader
                    title="Leads"
                    description="Everyone who wrote to you, how likely they are to buy, and what they asked for."
                />

                <dl className="grid grid-cols-2 overflow-hidden rounded-xl border bg-card lg:grid-cols-4">
                    {[
                        ['All leads', summaryStats?.total_leads ?? leads.length, 'From every channel'],
                        ['Qualified', summaryStats?.qualified_count ?? 0, 'Score 80 or more, ready to buy'],
                        ['Hot', summaryStats?.hot_count ?? 0, 'Score 60 to 79, interested'],
                        [
                            'Average score',
                            summaryStats?.avg_lead_score != null ? `${summaryStats.avg_lead_score} / 100` : '—',
                            summaryStats?.avg_lead_score != null ? 'Leads with a score only' : 'No leads have a score yet',
                        ],
                    ].map(([label, value, note]) => (
                        <div
                            key={label}
                            className="border-border p-4 odd:border-r nth-[n+3]:border-t lg:border-r lg:last:border-r-0 lg:nth-[n+3]:border-t-0 md:p-5"
                        >
                            <dt className="text-sm text-muted-foreground">{label}</dt>
                            <dd className="mt-1 text-2xl font-semibold text-foreground">{value}</dd>
                            <dd className="mt-1 text-xs text-muted-foreground">{note}</dd>
                        </div>
                    ))}
                </dl>

                {/* Filters & Search */}
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="relative flex-1 max-w-md">
                        <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                        <Input
                            placeholder="Search name, phone or industry"
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="pl-9 text-xs border-border bg-card"
                        />
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                        {(['all', 'Qualified', 'Hot', 'Warm', 'Cold'] as const).map((cat) => (
                            <Button
                                key={cat}
                                variant={filterCategory === cat ? 'default' : 'outline'}
                                size="sm"
                                onClick={() => setFilterCategory(cat)}
                                className={
                                    filterCategory === cat
                                        ? 'bg-brand-600 hover:bg-brand-700 text-white text-xs'
                                        : 'text-xs border-border'
                                }
                            >
                                {cat === 'all' ? 'All' : cat}
                            </Button>
                        ))}
                    </div>
                </div>

                <DataTable
                    columns={columns}
                    data={filteredLeads}
                    emptyMessage="No leads match. Try another search or filter."
                />
            </div>

            {/* Conversation Summary Slide-over Drawer */}
            <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
                <SheetContent className="sm:max-w-xl overflow-y-auto">
                    <SheetHeader className="pb-4 border-b border-border text-left">
                        <div className="flex items-center justify-between">
                            <Badge className="bg-brand-600 text-white text-xs font-semibold">
                                Lead Summary
                            </Badge>
                            {drawerData?.contact?.lead_score != null && (
                                <Badge variant="outline" className="border-brand-500/40 text-brand-600 font-bold text-xs">
                                    Score: {drawerData.contact.lead_score}/100
                                </Badge>
                            )}
                        </div>
                        <SheetTitle className="text-xl font-bold mt-2">
                            {selectedLead?.name}
                        </SheetTitle>
                        <SheetDescription className="text-xs">
                            {selectedLead?.channel_type ? channelMeta(selectedLead.channel_type).label : 'No chat yet'}, {selectedLead?.phone ?? 'no phone number'}
                        </SheetDescription>
                    </SheetHeader>

                    {loadingSummary ? (
                        <div className="py-16 text-center text-xs text-muted-foreground">
                            Loading the summary and chat…
                        </div>
                    ) : drawerData ? (
                        <div className="flex flex-col gap-6 px-4 pb-6 text-left text-sm">
                            {/* Executive Summary */}
                            <div className="rounded-xl border border-brand-500/30 bg-brand-500/5 p-4">
                                <h4 className="flex items-center gap-1.5 font-bold text-brand-700 dark:text-brand-400 mb-2">
                                    <FileText className="h-4 w-4" />
                                    <span>What happened in this chat</span>
                                </h4>
                                <p className="text-foreground leading-relaxed text-xs">
                                    {drawerData.executive_summary ?? 'No summary has been written for this lead yet. The full transcript is below.'}
                                </p>
                            </div>

                            {/* Key Discussion Points */}
                            <div className="rounded-xl border border-border/80 bg-card p-4">
                                <h4 className="font-bold text-foreground mb-2.5">Details</h4>
                                <ul className="flex flex-col gap-2 text-muted-foreground">
                                    {!drawerData.key_discussion_points?.length && (
                                        <li>No industry, budget or consultation recorded yet.</li>
                                    )}
                                    {drawerData.key_discussion_points?.map((pt: string, idx: number) => (
                                        <li key={idx} className="flex items-start gap-2">
                                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                                            <span>{pt}</span>
                                        </li>
                                    ))}
                                </ul>
                            </div>

                            {/* The chat */}
                            <div className="rounded-xl border border-border/80 bg-card p-4">
                                <h4 className="font-bold text-foreground mb-3 flex items-center justify-between">
                                    <span>The chat</span>
                                    <span className="text-2xs text-muted-foreground font-normal">
                                        {drawerData.transcript?.length ?? 0} messages
                                    </span>
                                </h4>

                                <div className="flex flex-col gap-3 max-h-72 overflow-y-auto pr-1">
                                    {drawerData.transcript && drawerData.transcript.length > 0 ? (
                                        drawerData.transcript.map((msg: any) => (
                                            <div
                                                key={msg.id}
                                                className={`flex flex-col rounded-lg p-2.5 text-xs ${
                                                    msg.direction === 'outbound'
                                                        ? 'bg-brand-500/10 border border-brand-500/20 ml-6 text-foreground'
                                                        : 'bg-muted/60 border border-border/60 mr-6 text-foreground'
                                                }`}
                                            >
                                                <div className="flex items-center justify-between text-2xs text-muted-foreground mb-1">
                                                    <span className="font-semibold">
                                                        {msg.direction === 'outbound'
                                                            ? (msg.is_ai_generated ? 'AI' : 'Human Staff')
                                                            : 'Customer'}
                                                    </span>
                                                    <span>{msg.created_at}</span>
                                                </div>
                                                <p className="leading-normal break-words">{msg.content}</p>
                                            </div>
                                        ))
                                    ) : (
                                        <div className="py-6 text-center text-muted-foreground text-xs">
                                            No messages with this contact yet.
                                        </div>
                                    )}
                                </div>
                            </div>
                        </div>
                    ) : null}
                </SheetContent>
            </Sheet>
        </>
    );
}
