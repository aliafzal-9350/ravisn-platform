import { Head, Link, router } from '@inertiajs/react';
import {
    Edit2,
    Pause,
    Play,
    Plus,
    Trash2,
    Workflow,
    Bot,
    HelpCircle,
    UserCheck,
    CheckCircle2,
} from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';

import { PageHeader } from '@/components/page-header';
import { Button } from '@/components/ui/button';
import {
    create as createAutomation,
    destroy as destroyAutomation,
    edit as editAutomation,
    toggle as toggleAutomation,
} from '@/routes/client/automations';

import type { AutomationFlow } from './flow-builder';

interface AutomationsIndexProps {
    flows: AutomationFlow[];
    activeStrategy?: 'lead_qualifier' | 'faq_responder' | 'pure_manual';
}

export default function AutomationsIndex({
    flows,
    activeStrategy = 'lead_qualifier',
}: AutomationsIndexProps) {
    const [updatingStrategy, setUpdatingStrategy] = React.useState(false);

    const handleSelectStrategy = (
        strategy: 'lead_qualifier' | 'faq_responder' | 'pure_manual',
    ) => {
        if (strategy === activeStrategy || updatingStrategy) {
return;
}

        setUpdatingStrategy(true);
        router.put(
            '/dashboard/automations/strategy',
            { strategy },
            {
                onSuccess: () => {
                    toast.success('Active automation strategy updated!');
                },
                onFinish: () => {
                    setUpdatingStrategy(false);
                },
            },
        );
    };

    const handleToggleFlow = (id: string | number) => {
        router.put(
            toggleAutomation.url(id),
            {},
            {
                onSuccess: () =>
                    toast.success('Flow status updated successfully!'),
            },
        );
    };

    const handleDeleteFlow = (flow: AutomationFlow) => {
        if (
            confirm(`Are you sure you want to delete the flow "${flow.name}"?`)
        ) {
            router.delete(destroyAutomation.url(flow.id), {
                onSuccess: () => toast.success('Flow deleted successfully!'),
            });
        }
    };

    return (
        <>
            <Head title="Automations" />

            <div
                className="flex flex-col gap-6 text-left"
                dir="ltr"
            >
                {/* Header */}
                <PageHeader
                    title="Automations"
                    description="Choose who answers new chats, and build flows that reply on their own."
                >
                    <Button
                        asChild
                        className="gap-2"
                    >
                        <Link href={createAutomation.url()}>
                            <Plus className="h-4 w-4" />
                            <span>New flow</span>
                        </Link>
                    </Button>
                </PageHeader>

                {/* PART 1: INBOUND CONVERSATION STRATEGY CONTROL */}
                <div className="rounded-xl border bg-card p-4 md:p-6">
                    <div className="mb-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div>
                            <div className="flex items-center gap-2">
                                <Workflow className="h-4 w-4 text-brand-600 dark:text-brand-400" />
                                <h2 className="text-base font-bold text-foreground">
                                    Who answers new chats?
                                </h2>
                            </div>
                            <p className="mt-1 text-xs text-muted-foreground">
                                This applies to WhatsApp, Instagram and Messenger. You can change it at any time.
                            </p>
                        </div>
                    </div>

                    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                        {/* CARD 1: LEAD QUALIFIER */}
                        <div
                            className={`relative flex flex-col justify-between rounded-xl border p-5 transition-all ${
                                activeStrategy === 'lead_qualifier'
                                    ? 'border-brand-500 bg-brand-500/5 '
                                    : 'border-border bg-card hover:border-border/80'
                            }`}
                        >
                            <div>
                                <div className="flex items-start justify-between">
                                    <div className="rounded-lg bg-brand-100 p-2.5 dark:bg-brand-950/60">
                                        <Bot className="h-5 w-5 text-brand-700 dark:text-brand-300" />
                                    </div>
                                    {activeStrategy === 'lead_qualifier' ? (
                                        <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-600 px-3 py-1 text-xs font-bold text-white shadow-xs">
                                            <CheckCircle2 className="h-3.5 w-3.5" />
                                            <span>Active</span>
                                        </span>
                                    ) : (
                                        <Button
                                            size="sm"
                                            variant="outline"
                                            disabled={updatingStrategy}
                                            onClick={() =>
                                                handleSelectStrategy('lead_qualifier')
                                            }
                                            className="h-8 text-xs font-semibold"
                                        >
                                            Use this
                                        </Button>
                                    )}
                                </div>
                                <h3 className="mt-4 text-base font-semibold text-foreground">
                                    AI finds buyers
                                </h3>
                                <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
                                    Asks what the customer needs, books a meeting, then hands the chat to your team.
                                </p>
                            </div>
                        </div>

                        {/* CARD 2: FAQ RESPONDER */}
                        <div
                            className={`relative flex flex-col justify-between rounded-xl border p-5 transition-all ${
                                activeStrategy === 'faq_responder'
                                    ? 'border-brand-500 bg-brand-500/5 '
                                    : 'border-border bg-card hover:border-border/80'
                            }`}
                        >
                            <div>
                                <div className="flex items-start justify-between">
                                    <div className="rounded-lg bg-brand-100 p-2.5 dark:bg-brand-950/60">
                                        <HelpCircle className="h-5 w-5 text-brand-700 dark:text-brand-300" />
                                    </div>
                                    {activeStrategy === 'faq_responder' ? (
                                        <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-600 px-3 py-1 text-xs font-bold text-white shadow-xs">
                                            <CheckCircle2 className="h-3.5 w-3.5" />
                                            <span>Active</span>
                                        </span>
                                    ) : (
                                        <Button
                                            size="sm"
                                            variant="outline"
                                            disabled={updatingStrategy}
                                            onClick={() =>
                                                handleSelectStrategy('faq_responder')
                                            }
                                            className="h-8 text-xs font-semibold"
                                        >
                                            Use this
                                        </Button>
                                    )}
                                </div>
                                <h3 className="mt-4 text-base font-semibold text-foreground">
                                    AI answers questions
                                </h3>
                                <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
                                    Replies only with what is written in your knowledge base. It does not guess.
                                </p>
                            </div>
                        </div>

                        {/* CARD 3: PURE MANUAL MODE */}
                        <div
                            className={`relative flex flex-col justify-between rounded-xl border p-5 transition-all ${
                                activeStrategy === 'pure_manual'
                                    ? 'border-brand-500 bg-brand-500/5 '
                                    : 'border-border bg-card hover:border-border/80'
                            }`}
                        >
                            <div>
                                <div className="flex items-start justify-between">
                                    <div className="rounded-lg bg-amber-100 p-2.5 dark:bg-amber-950/60">
                                        <UserCheck className="h-5 w-5 text-amber-700 dark:text-amber-300" />
                                    </div>
                                    {activeStrategy === 'pure_manual' ? (
                                        <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-600 px-3 py-1 text-xs font-bold text-white shadow-xs">
                                            <CheckCircle2 className="h-3.5 w-3.5" />
                                            <span>Active</span>
                                        </span>
                                    ) : (
                                        <Button
                                            size="sm"
                                            variant="outline"
                                            disabled={updatingStrategy}
                                            onClick={() =>
                                                handleSelectStrategy('pure_manual')
                                            }
                                            className="h-8 text-xs font-semibold"
                                        >
                                            Use this
                                        </Button>
                                    )}
                                </div>
                                <h3 className="mt-4 text-base font-semibold text-foreground">
                                    Your team answers
                                </h3>
                                <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
                                    Every chat waits in the inbox for a person. The AI does not reply.
                                </p>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Workflow Builder Flows Table */}
                <div className="overflow-hidden rounded-xl border border-border bg-card shadow-sm">
                    <div className="flex items-center justify-between border-b p-4">
                        <h2 className="text-sm font-bold text-foreground">
                            Your flows ({flows.length})
                        </h2>
                    </div>

                    <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                            <thead className="border-b bg-muted/40 text-xs font-bold text-muted-foreground">
                                <tr>
                                    <th className="px-4 py-3 text-left">Name</th>
                                    <th className="px-4 py-3 text-right">Manage</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-border">
                                {flows.map((flow) => (
                                    <tr
                                        key={flow.id}
                                        className="bg-card transition hover:bg-muted/30"
                                    >
                                        <td className="px-4 py-3">
                                            <div className="font-bold text-foreground">
                                                {flow.name}
                                            </div>
                                        </td>
                                        <td className="px-4 py-3">
                                            <div className="flex justify-end gap-2">
                                                <Button
                                                    className="h-8 gap-1.5 px-2.5"
                                                    size="sm"
                                                    type="button"
                                                    variant="outline"
                                                    onClick={() =>
                                                        handleToggleFlow(flow.id)
                                                    }
                                                >
                                                    {flow.is_active ? (
                                                        <Pause className="h-3.5 w-3.5 text-amber-500" />
                                                    ) : (
                                                        <Play className="h-3.5 w-3.5 text-primary" />
                                                    )}
                                                    <span className="hidden sm:inline">
                                                        {flow.is_active
                                                            ? 'Pause'
                                                            : 'Activate'}
                                                    </span>
                                                </Button>
                                                <Button
                                                    asChild
                                                    className="h-8 gap-1.5 px-2.5"
                                                    size="sm"
                                                    variant="outline"
                                                >
                                                    <Link
                                                        href={editAutomation.url(
                                                            flow.id,
                                                        )}
                                                    >
                                                        <Edit2 className="h-3.5 w-3.5" />
                                                        <span className="hidden sm:inline">
                                                            Edit
                                                        </span>
                                                    </Link>
                                                </Button>
                                                <Button
                                                    className="h-8 px-2.5 text-rose-600 dark:text-rose-400 hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-950/20"
                                                    size="sm"
                                                    type="button"
                                                    variant="outline"
                                                    onClick={() =>
                                                        handleDeleteFlow(flow)
                                                    }
                                                >
                                                    <Trash2 className="h-3.5 w-3.5" />
                                                </Button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    {flows.length === 0 && (
                        <div className="border-t border-border bg-card p-14 text-center">
                            <Workflow className="mx-auto mb-4 h-12 w-12 text-primary opacity-80" />
                            <h2 className="text-xl font-bold tracking-tight text-foreground">
                                No interactive flows created yet
                            </h2>
                            <p className="mx-auto mt-2 max-w-md text-sm font-medium text-muted-foreground">
                                Create interactive keyword flows or visual workflows to customize your automated customer engagement.
                            </p>
                            <Button
                                asChild
                                className="mt-6 gap-2 bg-primary text-white shadow-lg shadow-primary/15 hover:bg-primary/95"
                            >
                                <Link href={createAutomation.url()}>
                                    <Plus className="h-4 w-4" />
                                    <span>Create Flow</span>
                                </Link>
                            </Button>
                        </div>
                    )}
                </div>
            </div>
        </>
    );
}
