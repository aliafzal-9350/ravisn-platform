import { Head, router, useForm } from '@inertiajs/react';
import {
    Key,
    Webhook,
    Plus,
    Trash2,
    Copy,
    Check,
    Code,
    KeyRound,
    ShieldCheck,
    Send,
    Eye,
    EyeOff,
} from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/page-header';
import { Button } from '@/components/ui/button';
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { DataTable } from '@/components/ui/data-table';
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

interface ApiKey {
    id: string | number;
    name: string;
    last_used_at: string | null;
    created_at: string;
}

interface WebhookConfig {
    id: string | number;
    url: string;
    secret_token: string;
    is_active: boolean;
    created_at: string;
}

export interface MetaWebhookConfig {
    ingress_url: string;
    verify_token: string;
    api_version?: string;
    is_active?: boolean;
    sla_latency?: string;
    signature_verification?: string;
    subscribed_fields?: string;
}

interface DeveloperIndexProps {
    apiKeys: ApiKey[];
    webhooks: WebhookConfig[];
    plainApiKey: string | null;
    metaWebhook?: MetaWebhookConfig;
}

export default function DeveloperIndex({
    apiKeys,
    webhooks,
    plainApiKey,
    metaWebhook,
}: DeveloperIndexProps) {
    const [activeTab, setActiveTab] = React.useState<
        'keys' | 'webhook' | 'docs'
    >('keys');
    const [isCreateOpen, setIsCreateOpen] = React.useState(false);
    const [isAddWebhookOpen, setIsAddWebhookOpen] = React.useState(false);
    const [copiedToken, setCopiedToken] = React.useState(false);
    const [copiedWebhookSecretId, setCopiedWebhookSecretId] = React.useState<
        string | number | null
    >(null);
    const [copiedDocCode, setCopiedDocCode] = React.useState<string | null>(
        null,
    );
    const [copiedIngressUrl, setCopiedIngressUrl] = React.useState(false);
    const [copiedVerifyToken, setCopiedVerifyToken] = React.useState(false);
    const [showVerifyToken, setShowVerifyToken] = React.useState(false);
    const [testingPing, setTestingPing] = React.useState(false);

    const ingressUrl =
        metaWebhook?.ingress_url ||
        (typeof window !== 'undefined'
            ? `${window.location.origin}/webhook/meta`
            : '/webhook/meta');
    const verifyToken =
        metaWebhook?.verify_token || '';

    const handleTestPing = () => {
        setTestingPing(true);
        router.post(
            '/dashboard/connect/whatsapp/test-ping',
            {},
            {
                // The server answers with what it actually knows, as a flash toast.
                onError: () => {
                    toast.error('Could not check the webhook.');
                },
                onFinish: () => setTestingPing(false),
            }
        );
    };

    // API Key form
    const keyForm = useForm({
        name: '',
    });

    // Webhook form
    const webhookForm = useForm({
        url: '',
    });

    const handleCreateKey = (e: React.FormEvent) => {
        e.preventDefault();
        keyForm.post('/dashboard/developer/keys', {
            onSuccess: () => {
                setIsCreateOpen(false);
                keyForm.reset();
                toast.success(
                    'API Key generated successfully! Please copy it now.',
                );
            },
        });
    };

    const handleRevokeKey = (keyId: string | number, name: string) => {
        if (
            confirm(
                `Are you sure you want to revoke API Key "${name}"? External integrations using this key will immediately fail.`,
            )
        ) {
            router.delete(`/dashboard/developer/keys/${String(keyId)}`, {
                onSuccess: () => {
                    toast.success('API key revoked successfully.');
                },
            });
        }
    };

    const handleAddWebhook = (e: React.FormEvent) => {
        e.preventDefault();
        webhookForm.post('/dashboard/developer/webhooks', {
            onSuccess: () => {
                setIsAddWebhookOpen(false);
                webhookForm.reset();
                toast.success('Webhook registered successfully!');
            },
        });
    };

    const handleDeleteWebhook = (id: string | number, url: string) => {
        if (confirm(`Are you sure you want to delete webhook to "${url}"?`)) {
            router.delete(`/dashboard/developer/webhooks/${String(id)}`, {
                onSuccess: () => {
                    toast.success('Webhook deleted successfully.');
                },
            });
        }
    };

    const handleToggleWebhook = (id: string | number) => {
        router.put(
            `/dashboard/developer/webhooks/${String(id)}/toggle`,
            {},
            {
                onSuccess: () => {
                    toast.success('Webhook status updated!');
                },
            },
        );
    };

    const copyToClipboard = (text: string, type: 'token' | string | number) => {
        navigator.clipboard.writeText(text);

        if (type === 'token') {
            setCopiedToken(true);
            setTimeout(() => setCopiedToken(false), 2000);
        } else if (typeof type === 'number') {
            setCopiedWebhookSecretId(type);
            setTimeout(() => setCopiedWebhookSecretId(null), 2000);
        } else {
            setCopiedDocCode(type);
            setTimeout(() => setCopiedDocCode(null), 2000);
        }

        toast.success('Copied to clipboard!');
    };

    const hostUrl = window.location.origin;

    // Code examples
    const curlSendText = `curl -X POST "${hostUrl}/api/v1/messages/send-text" \\
  -H "Authorization: Bearer YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json" \\
  -d '{
    "phone_number_id": "985357101336442",
    "to": "+12125550198",
    "body": "Hello, this is a test text message sent via RAVISN API!"
  }'`;

    const curlSendTemplate = `curl -X POST "${hostUrl}/api/v1/messages/send-template" \\
  -H "Authorization: Bearer YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json" \\
  -d '{
    "phone_number_id": "985357101336442",
    "to": "+12125550198",
    "template_name": "verify_otp_usecase",
    "language": "en",
    "variables": ["123456", "RAVISN"]
  }'`;

    return (
        <>
            <Head title="Developer" />

            <div className="flex flex-col gap-6 text-left">
                {/* Heading */}
                <PageHeader
                    title="Developer"
                    description="Keys and webhooks for connecting your own software."
                />

                {/* Sub Tab Navigation */}
                <div className="-mx-4 flex gap-6 overflow-x-auto border-b px-4 md:mx-0 md:px-0">
                    {(
                        [
                            ['keys', 'API keys', Key],
                            ['webhook', 'Webhooks', Webhook],
                            ['docs', 'Guide', Code],
                        ] as const
                    ).map(([id, label, Icon]) => (
                        <button
                            key={id}
                            type="button"
                            aria-current={activeTab === id}
                            onClick={() => setActiveTab(id)}
                            className={`-mb-px flex h-11 shrink-0 items-center gap-2 border-b-2 text-sm font-medium transition-colors ${
                                activeTab === id
                                    ? 'border-brand-600 text-brand-700 dark:border-brand-400 dark:text-brand-300'
                                    : 'border-transparent text-muted-foreground hover:text-foreground'
                            }`}
                        >
                            <Icon className="size-4" />
                            {label}
                        </button>
                    ))}
                </div>

                {/* Plain API Key Banner (Shown only once after creation) */}
                {plainApiKey && (
                    <Card className="animate-pulse-once border-brand-500/30 bg-brand-500/5 shadow-sm dark:bg-brand-950/20">
                        <CardHeader className="pb-3">
                            <div className="flex items-center gap-2">
                                <KeyRound className="h-5 w-5 text-brand-600" />
                                <CardTitle className="text-base font-bold text-brand-800 dark:text-brand-300">
                                    Copy Your New API Key
                                </CardTitle>
                            </div>
                            <CardDescription className="text-xs text-brand-700/80 dark:text-brand-400/80">
                                For security, we will show this key only once.
                                If you close this page, you cannot recover it
                                and will have to generate a new key.
                            </CardDescription>
                        </CardHeader>
                        <CardContent>
                            <div className="flex items-center gap-2 rounded-lg border border-brand-500/20 bg-white p-3 dark:bg-slate-900">
                                <span className="flex-1 truncate font-mono text-sm font-semibold break-all text-brand-800 select-all dark:text-brand-400">
                                    {plainApiKey}
                                </span>
                                <Button
                                    size="sm"
                                    className="gap-1.5"
                                    onClick={() =>
                                        copyToClipboard(plainApiKey, 'token')
                                    }
                                >
                                    {copiedToken ? (
                                        <>
                                            <Check className="h-4 w-4" />
                                            <span>Copied</span>
                                        </>
                                    ) : (
                                        <>
                                            <Copy className="h-4 w-4" />
                                            <span>Copy Key</span>
                                        </>
                                    )}
                                </Button>
                            </div>
                        </CardContent>
                    </Card>
                )}

                {/* API KEYS TAB */}
                {activeTab === 'keys' && (
                    <div className="space-y-6">
                        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                            <div>
                                <h3 className="text-lg font-bold">
                                    API keys
                                </h3>
                                <p className="text-xs text-muted-foreground">
                                    Use these secure API keys to integrate
                                    RAVISN with platforms like Zapier, CRM
                                    systems, or custom backends.
                                </p>
                            </div>
                            <Button
                                className="gap-1.5"
                                onClick={() => setIsCreateOpen(true)}
                            >
                                <Plus className="h-4 w-4" />
                                <span>Create key</span>
                            </Button>
                        </div>

                        <DataTable
                            columns={[
                                { header: 'Name', accessorKey: 'name', mobile: 'title' },
                                { header: 'Key', cell: () => <span className="font-mono text-xs">zm_live_••••••••</span> },
                                { header: 'Last used', cell: (key) => key.last_used_at || 'Never' },
                                { header: 'Created', accessorKey: 'created_at' },
                                {
                                    header: '',
                                    mobile: 'footer',
                                    cell: (key) => (
                                        <Button
                                            variant="ghost"
                                            size="sm"
                                            className="text-rose-600 dark:text-rose-400"
                                            onClick={() => handleRevokeKey(key.id, key.name)}
                                        >
                                            <Trash2 className="size-4" />
                                            Revoke
                                        </Button>
                                    ),
                                },
                            ]}
                            data={apiKeys}
                            emptyMessage="No keys yet. Create one to connect your own software."
                        />
                    </div>
                )}

                {/* OUTGOING & INCOMING WEBHOOK TAB */}
                {activeTab === 'webhook' && (
                    <div className="space-y-8">
                        {/* 1. Meta Inbound Webhook Gateway & Ingress Configuration */}
                        <div className="rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xs space-y-5">
                            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between border-b border-slate-100 dark:border-slate-800/80 pb-4">
                                <div className="space-y-1">
                                    <div className="flex items-center gap-2">
                                        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-400">
                                            <ShieldCheck className="h-4 w-4" />
                                        </div>
                                        <h3 className="text-base font-bold text-slate-900 dark:text-white">
                                            Messages coming in
                                        </h3>
                                    </div>
                                    <p className="text-xs text-slate-500 dark:text-slate-400">
                                        Give this address and token to Meta so WhatsApp, Instagram and Messenger messages reach RAVISN.
                                    </p>
                                </div>
                                <div className="flex items-center gap-2">
                                    <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        onClick={handleTestPing}
                                        disabled={testingPing}
                                        className="gap-1.5 text-xs font-semibold"
                                    >
                                        <Send className="h-3.5 w-3.5 text-brand-600 dark:text-brand-400" />
                                        <span>{testingPing ? 'Pinging...' : 'Send a test'}</span>
                                    </Button>
                                </div>
                            </div>

                            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                                {/* Live Ingress Endpoint URL */}
                                <div className="space-y-1.5">
                                    <Label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                                        Webhook address
                                    </Label>
                                    <div className="flex items-center gap-2">
                                        <Input
                                            readOnly
                                            value={ingressUrl}
                                            className="font-mono text-xs bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-200 select-all"
                                        />
                                        <Button
                                            type="button"
                                            variant="outline"
                                            size="sm"
                                            onClick={() => {
                                                navigator.clipboard.writeText(ingressUrl);
                                                setCopiedIngressUrl(true);
                                                toast.success('Ingress URL copied to clipboard');
                                                setTimeout(() => setCopiedIngressUrl(false), 2000);
                                            }}
                                            className="shrink-0 h-9 px-3.5 border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium"
                                        >
                                            {copiedIngressUrl ? (
                                                <Check className="h-3.5 w-3.5 text-emerald-600 mr-1" />
                                            ) : (
                                                <Copy className="h-3.5 w-3.5 mr-1" />
                                            )}
                                            <span>Copy</span>
                                        </Button>
                                    </div>
                                </div>

                                {/* Webhook Verify Token */}
                                <div className="space-y-1.5">
                                    <Label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                                        Verify token (keep it secret)
                                    </Label>
                                    <div className="flex items-center gap-2">
                                        <Input
                                            type={showVerifyToken ? 'text' : 'password'}
                                            readOnly
                                            value={verifyToken}
                                            className="font-mono text-xs bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-200 select-all"
                                        />
                                        <Button
                                            type="button"
                                            variant="outline"
                                            size="sm"
                                            onClick={() => setShowVerifyToken(!showVerifyToken)}
                                            className="h-9 w-9 p-0 shrink-0 border-slate-200 dark:border-slate-800"
                                            title={showVerifyToken ? 'Hide token' : 'Show token'}
                                        >
                                            {showVerifyToken ? (
                                                <EyeOff className="h-3.5 w-3.5 text-slate-500" />
                                            ) : (
                                                <Eye className="h-3.5 w-3.5 text-slate-500" />
                                            )}
                                        </Button>
                                        <Button
                                            type="button"
                                            variant="outline"
                                            size="sm"
                                            onClick={() => {
                                                navigator.clipboard.writeText(verifyToken);
                                                setCopiedVerifyToken(true);
                                                toast.success('Verify Token copied to clipboard');
                                                setTimeout(() => setCopiedVerifyToken(false), 2000);
                                            }}
                                            className="shrink-0 h-9 px-3.5 border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium"
                                        >
                                            {copiedVerifyToken ? (
                                                <Check className="h-3.5 w-3.5 text-emerald-600 mr-1" />
                                            ) : (
                                                <Copy className="h-3.5 w-3.5 mr-1" />
                                            )}
                                            <span>Copy</span>
                                        </Button>
                                    </div>
                                </div>
                            </div>

                        </div>

                        {/* 2. Messages going out (Egress) */}
                        <div className="space-y-4">
                            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                                <div>
                                    <h3 className="text-lg font-bold">
                                        Messages going out
                                    </h3>
                                    <p className="text-xs text-muted-foreground">
                                        Forward WhatsApp inbound messages received
                                        on your WhatsApp number directly to multiple
                                        servers/endpoints in real-time.
                                    </p>
                                </div>
                                <Button
                                    className="gap-1.5"
                                    onClick={() => setIsAddWebhookOpen(true)}
                                >
                                    <Plus className="h-4 w-4" />
                                    <span>Add Webhook</span>
                                </Button>
                            </div>

                        <div className="rounded-lg border bg-card">
                            <div className="overflow-x-auto">
                                <table className="w-full border-collapse text-left text-sm">
                                    <thead>
                                        <tr className="border-b bg-slate-50 font-semibold text-slate-500 dark:bg-slate-900">
                                            <th className="p-3">Webhook URL</th>
                                            <th className="p-3">
                                                Secret Signature Token
                                            </th>
                                            <th className="p-3">Status</th>
                                            <th className="p-3">Created At</th>
                                            <th className="p-3 text-right">
                                                Actions
                                            </th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y">
                                        {webhooks.map((wh) => (
                                            <tr
                                                key={wh.id}
                                                className="hover:bg-slate-50/50 dark:hover:bg-slate-900/10"
                                            >
                                                <td
                                                    className="max-w-[280px] truncate p-3 font-medium text-foreground"
                                                    title={wh.url}
                                                >
                                                    {wh.url}
                                                </td>
                                                <td className="p-3">
                                                    <div className="flex max-w-[280px] items-center gap-1.5">
                                                        <Input
                                                            value={
                                                                wh.secret_token
                                                            }
                                                            readOnly
                                                            type="password"
                                                            className="h-8 bg-slate-50 font-mono text-xs select-all dark:bg-slate-800"
                                                        />
                                                        <Button
                                                            type="button"
                                                            variant="ghost"
                                                            size="sm"
                                                            className="h-8 w-8 shrink-0 p-0 text-slate-500 hover:text-foreground"
                                                            onClick={() =>
                                                                copyToClipboard(
                                                                    wh.secret_token,
                                                                    wh.id,
                                                                )
                                                            }
                                                        >
                                                            {copiedWebhookSecretId ===
                                                            wh.id ? (
                                                                <Check className="h-3.5 w-3.5 text-emerald-600" />
                                                            ) : (
                                                                <Copy className="h-3.5 w-3.5" />
                                                            )}
                                                        </Button>
                                                    </div>
                                                </td>
                                                <td className="p-3">
                                                    <div className="flex items-center space-x-2">
                                                        <Checkbox
                                                            id={`webhook-status-${wh.id}`}
                                                            checked={
                                                                wh.is_active
                                                            }
                                                            onCheckedChange={() =>
                                                                handleToggleWebhook(
                                                                    wh.id,
                                                                )
                                                            }
                                                        />
                                                        <label
                                                            htmlFor={`webhook-status-${wh.id}`}
                                                            className="cursor-pointer text-xs font-medium"
                                                        >
                                                            {wh.is_active
                                                                ? 'Active'
                                                                : 'Inactive'}
                                                        </label>
                                                    </div>
                                                </td>
                                                <td className="p-3 font-mono text-xs text-muted-foreground">
                                                    {wh.created_at}
                                                </td>
                                                <td className="p-3 text-right">
                                                    <Button
                                                        variant="ghost"
                                                        size="sm"
                                                        className="text-rose-600 dark:text-rose-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/20"
                                                        onClick={() =>
                                                            handleDeleteWebhook(
                                                                wh.id,
                                                                wh.url,
                                                            )
                                                        }
                                                    >
                                                        <Trash2 className="h-4 w-4" />
                                                        <span className="ml-1 hidden sm:inline">
                                                            Delete
                                                        </span>
                                                    </Button>
                                                </td>
                                            </tr>
                                        ))}
                                        {webhooks.length === 0 && (
                                            <tr>
                                                <td
                                                    colSpan={5}
                                                    className="p-12 text-center text-sm text-muted-foreground italic"
                                                >
                                                    No webhook endpoints
                                                    registered yet. Click "Add
                                                    Webhook" to register.
                                                </td>
                                            </tr>
                                        )}
                                    </tbody>
                                </table>
                            </div>
                        </div>

                        {webhooks.length > 0 && (
                            <div className="space-y-1 rounded-lg border bg-slate-50 p-3.5 text-left text-xs text-muted-foreground dark:bg-slate-900">
                                <span className="font-semibold text-slate-900 dark:text-slate-100">
                                    Webhook Signature Verification
                                </span>
                                <p className="leading-relaxed">
                                    Each webhook payload is signed using its
                                    respective secret token. The signature is
                                    sent in the header{' '}
                                    <code>X-Hub-Signature-256</code> computed as{' '}
                                    <code>
                                        sha256=hmac_sha256(secret, payload)
                                    </code>
                                    . Verify this on your server to guarantee
                                    the payload integrity and authenticity.
                                </p>
                            </div>
                        )}
                        </div>
                    </div>
                )}

                {/* API DOCS TAB */}
                {activeTab === 'docs' && (
                    <div className="space-y-8">
                        <div>
                            <h3 className="text-lg font-bold">
                                Send messages from your own code
                            </h3>
                            <p className="text-xs text-muted-foreground">
                                Automate broadcasts and free-text message
                                responses directly from your backend code.
                            </p>
                        </div>

                        {/* Request Headers Card */}
                        <Card className="bg-slate-50 dark:bg-slate-900/50">
                            <CardHeader className="py-4">
                                <CardTitle>
                                    Headers for every request
                                </CardTitle>
                            </CardHeader>
                            <CardContent className="space-y-1.5 text-left font-mono text-xs">
                                <div className="flex items-center justify-between rounded border bg-background p-2">
                                    <span>
                                        Authorization: Bearer
                                        &lt;YOUR_API_KEY&gt;
                                    </span>
                                </div>
                                <div className="flex items-center justify-between rounded border bg-background p-2">
                                    <span>Content-Type: application/json</span>
                                </div>
                                <div className="flex items-center justify-between rounded border bg-background p-2">
                                    <span>Accept: application/json</span>
                                </div>
                            </CardContent>
                        </Card>

                        {/* API Endpoint: Send Text */}
                        <div className="space-y-3">
                            <div className="flex flex-wrap items-center gap-2">
                                <span className="rounded bg-sky-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                                    POST
                                </span>
                                <h4 className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                                    /api/v1/messages/send-text
                                </h4>
                                <span className="text-xs text-muted-foreground">
                                    Send free-text session responses.
                                </span>
                            </div>

                            <div className="grid gap-4 *:min-w-0 lg:grid-cols-2">
                                {/* Parameters */}
                                <div className="space-y-3 rounded-lg border bg-card p-4">
                                    <span className="block text-xs font-bold text-slate-400">
                                        Fields
                                    </span>
                                    <div className="space-y-2.5 text-xs">
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>phone_number_id</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Meta identifier)
                                            </span>
                                        </div>
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>to</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Recipient phone number)
                                            </span>
                                        </div>
                                        <div className="flex justify-between pb-0.5">
                                            <span>
                                                <code>body</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Text message content)
                                            </span>
                                        </div>
                                    </div>
                                </div>

                                {/* Code Tab */}
                                <div className="flex flex-col rounded-lg border bg-slate-950 text-slate-300">
                                    <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2">
                                        <span className="font-mono text-xs font-semibold text-slate-500">
                                            cURL Request
                                        </span>
                                        <Button
                                            variant="ghost"
                                            size="sm"
                                            className="h-6 w-6 p-0 text-slate-400 hover:text-white"
                                            onClick={() =>
                                                copyToClipboard(
                                                    curlSendText,
                                                    'curl-text',
                                                )
                                            }
                                        >
                                            {copiedDocCode === 'curl-text' ? (
                                                <Check className="h-3 w-3" />
                                            ) : (
                                                <Copy className="h-3 w-3" />
                                            )}
                                        </Button>
                                    </div>
                                    <pre className="overflow-x-auto p-4 text-left font-mono text-xs leading-relaxed text-brand-400">
                                        {curlSendText}
                                    </pre>
                                </div>
                            </div>
                        </div>

                        {/* API Endpoint: Send Template */}
                        <div className="space-y-3 border-t pt-6">
                            <div className="flex flex-wrap items-center gap-2">
                                <span className="rounded bg-sky-700 px-2 py-0.5 font-mono text-xs font-bold text-white">
                                    POST
                                </span>
                                <h4 className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                                    /api/v1/messages/send-template
                                </h4>
                                <span className="text-xs text-muted-foreground">
                                    Broadcast pre-approved WhatsApp templates.
                                </span>
                            </div>

                            <div className="grid gap-4 *:min-w-0 lg:grid-cols-2">
                                {/* Parameters */}
                                <div className="space-y-3 rounded-lg border bg-card p-4">
                                    <span className="block text-xs font-bold text-slate-400">
                                        Fields
                                    </span>
                                    <div className="space-y-2.5 text-xs">
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>phone_number_id</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Meta identifier)
                                            </span>
                                        </div>
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>to</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Recipient phone number)
                                            </span>
                                        </div>
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>template_name</code>{' '}
                                                <span className="font-bold text-rose-600 dark:text-rose-400">
                                                    *
                                                </span>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (Approved template key
                                                name)
                                            </span>
                                        </div>
                                        <div className="flex justify-between border-b pb-1.5">
                                            <span>
                                                <code>language</code>
                                            </span>
                                            <span className="text-muted-foreground">
                                                string (e.g. <code>ar_EG</code>,
                                                default: <code>en</code>)
                                            </span>
                                        </div>
                                        <div className="flex justify-between pb-0.5">
                                            <span>
                                                <code>variables</code>
                                            </span>
                                            <span className="text-muted-foreground">
                                                array of strings (Parameters for
                                                body)
                                            </span>
                                        </div>
                                    </div>
                                </div>

                                {/* Code Tab */}
                                <div className="flex flex-col rounded-lg border bg-slate-950 text-slate-300">
                                    <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2">
                                        <span className="font-mono text-xs font-semibold text-slate-500">
                                            cURL Request
                                        </span>
                                        <Button
                                            variant="ghost"
                                            size="sm"
                                            className="h-6 w-6 p-0 text-slate-400 hover:text-white"
                                            onClick={() =>
                                                copyToClipboard(
                                                    curlSendTemplate,
                                                    'curl-template',
                                                )
                                            }
                                        >
                                            {copiedDocCode ===
                                            'curl-template' ? (
                                                <Check className="h-3 w-3" />
                                            ) : (
                                                <Copy className="h-3 w-3" />
                                            )}
                                        </Button>
                                    </div>
                                    <pre className="overflow-x-auto p-4 text-left font-mono text-xs leading-relaxed text-brand-400">
                                        {curlSendTemplate}
                                    </pre>
                                </div>
                            </div>
                        </div>
                    </div>
                )}
            </div>

            {/* Generate API Key Dialog */}
            <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
                <DialogContent className="sm:max-w-[400px]">
                    <DialogHeader>
                        <DialogTitle>Create an API key</DialogTitle>
                        <DialogDescription>
                            Name your token list for identification (e.g.,
                            Zapier CRM integration).
                        </DialogDescription>
                    </DialogHeader>

                    <form
                        onSubmit={handleCreateKey}
                        className="space-y-4 py-2 text-left"
                    >
                        <div className="grid gap-2">
                            <Label htmlFor="key-name">API Key Name *</Label>
                            <Input
                                id="key-name"
                                required
                                value={keyForm.data.name}
                                onChange={(e) =>
                                    keyForm.setData('name', e.target.value)
                                }
                                placeholder="e.g. ERP Automation, Zapier live"
                            />
                        </div>

                        <DialogFooter className="pt-2">
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setIsCreateOpen(false)}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="submit"
                                disabled={keyForm.processing}
                                size="sm"
                                
                            >
                                {keyForm.processing
                                    ? 'Creating…'
                                    : 'Create key'}
                            </Button>
                        </DialogFooter>
                    </form>
                </DialogContent>
            </Dialog>

            {/* Add Outgoing Webhook Dialog */}
            <Dialog open={isAddWebhookOpen} onOpenChange={setIsAddWebhookOpen}>
                <DialogContent className="sm:max-w-[440px]">
                    <DialogHeader>
                        <DialogTitle>Add Outgoing Webhook</DialogTitle>
                        <DialogDescription>
                            Register a new server endpoint to receive real-time
                            incoming WhatsApp message payloads.
                        </DialogDescription>
                    </DialogHeader>

                    <form
                        onSubmit={handleAddWebhook}
                        className="space-y-4 py-2 text-left"
                    >
                        <div className="grid gap-2">
                            <Label htmlFor="webhook-url-input">
                                Endpoint URL *
                            </Label>
                            <Input
                                id="webhook-url-input"
                                type="url"
                                required
                                value={webhookForm.data.url}
                                onChange={(e) =>
                                    webhookForm.setData('url', e.target.value)
                                }
                                placeholder="https://yourdomain.com/webhooks/whatsapp"
                            />
                            <span className="text-2xs text-muted-foreground">
                                Must be a valid HTTP/HTTPS URL. RAVISN sends
                                real-time POST payloads to this URL.
                            </span>
                        </div>

                        <DialogFooter className="pt-2">
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setIsAddWebhookOpen(false)}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="submit"
                                disabled={webhookForm.processing}
                                size="sm"
                                
                            >
                                {webhookForm.processing
                                    ? 'Registering...'
                                    : 'Register Webhook'}
                            </Button>
                        </DialogFooter>
                    </form>
                </DialogContent>
            </Dialog>
        </>
    );
}
