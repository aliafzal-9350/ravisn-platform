import { Head, Link, router, usePage } from '@inertiajs/react';
import {
    Check,
    Copy,
    ExternalLink,
    Key,
    Plus,
    RefreshCw,
    Users,
} from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { ChannelMark, channelMeta } from '@/components/channel-mark';
import { PageHeader } from '@/components/page-header';
import { Button } from '@/components/ui/button';
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from '@/components/ui/dialog';
import { jsonHeaders } from '@/lib/csrf';
import { cn } from '@/lib/utils';
import type { AccountChoice } from './ChooseAccountModal';
import { ChooseAccountModal } from './ChooseAccountModal';
import { DisconnectModal } from './DisconnectModal';
import { ManualWabaModal } from './ManualWabaModal';
import { WebhookTokenModal } from './WebhookTokenModal';

export interface WhatsAppChannelProps {
    id?: string;
    is_connected: boolean;
    waba_id: string;
    phone_number_id: string;
    phone_number: string;
    display_phone_number?: string;
    verified_name: string;
    display_name: string;
    quality_rating: string;
    messaging_limit: string;
    message_window: string;
    profile_picture_url?: string;
    status: string;
    meta_api_version?: string;
}

export interface InstagramChannelProps {
    id?: string;
    is_connected: boolean;
    ig_scoped_id: string;
    username: string;
    profile_name: string;
    account_type: string;
    meta_portfolio: string;
    permissions: string;
    auth_state: string;
    handover_mode: string;
    profile_picture_url?: string;
    status: string;
}

export interface MessengerChannelProps {
    id?: string;
    is_connected: boolean;
    page_id: string;
    page_name: string;
    linked_page: string;
    category: string;
    subscribed_fields: string;
    messaging_state: string;
    response_rate: string;
    profile_picture_url?: string;
    status: string;
}

interface ChannelRow {
    label: string;
    value?: string | null;
    copyable?: boolean;
}

interface ChannelCardProps {
    channel: 'whatsapp' | 'instagram' | 'messenger';
    account: string;
    picture?: string;
    connected: boolean;
    syncing: boolean;
    rows: ChannelRow[];
    emptyText: string;
    connectLabel: string;
    onConnect: () => void;
    onCopy: (text: string, label: string) => void;
    copied: string | null;
    onDisconnect: () => void;
    children: React.ReactNode;
}

function ChannelCard({
    channel,
    account,
    picture,
    connected,
    syncing,
    rows,
    emptyText,
    connectLabel,
    onConnect,
    onCopy,
    copied,
    onDisconnect,
    children,
}: ChannelCardProps) {
    const [pictureFailed, setPictureFailed] = React.useState(false);
    const { label } = channelMeta(channel);

    return (
        <section className="flex min-w-0 flex-col rounded-xl border bg-card p-5">
            <div className="flex items-center gap-3">
                {connected && picture && !pictureFailed ? (
                    <img
                        src={picture}
                        alt=""
                        onError={() => setPictureFailed(true)}
                        className="size-11 shrink-0 rounded-lg object-cover"
                    />
                ) : (
                    <ChannelMark channel={channel} className="size-11" />
                )}
                <div className="min-w-0 flex-1">
                    <h2 className="font-semibold">{label}</h2>
                    <p className="truncate text-sm text-muted-foreground">{connected ? account : 'Not connected'}</p>
                </div>
                {(syncing || connected) && (
                    <span
                        className={cn(
                            'inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium',
                            syncing
                                ? 'bg-brand-100 text-brand-800 dark:bg-brand-500/15 dark:text-brand-200'
                                : 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300',
                        )}
                    >
                        {syncing ? <RefreshCw className="size-3 animate-spin" /> : <Check className="size-3" />}
                        {syncing ? 'Checking' : 'Connected'}
                    </span>
                )}
            </div>

            {connected ? (
                <>
                    <dl className="mt-5 flex-1 divide-y text-sm">
                        {rows.map((row) => (
                            <div key={row.label} className="flex min-h-10 items-center justify-between gap-4 py-1.5">
                                <dt className="shrink-0 text-muted-foreground">{row.label}</dt>
                                <dd className="flex min-w-0 items-center gap-1 font-medium">
                                    <span className="truncate">{row.value || '—'}</span>
                                    {row.copyable && row.value && (
                                        <button
                                            type="button"
                                            onClick={() => onCopy(row.value as string, row.label)}
                                            className="-mr-2 flex size-9 shrink-0 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted hover:text-foreground"
                                            aria-label={`Copy ${row.label}`}
                                        >
                                            {copied === row.label ? (
                                                <Check className="size-4 text-emerald-600" />
                                            ) : (
                                                <Copy className="size-4" />
                                            )}
                                        </button>
                                    )}
                                </dd>
                            </div>
                        ))}
                    </dl>
                    <div className="mt-5 grid grid-cols-2 gap-2">
                        {children}
                        <Button
                            variant="ghost"
                            className="col-span-2 text-rose-600 hover:text-rose-700 dark:text-rose-400"
                            onClick={onDisconnect}
                        >
                            Disconnect
                        </Button>
                    </div>
                </>
            ) : (
                <div className="mt-5 flex flex-1 flex-col justify-between gap-5">
                    <p className="text-sm text-muted-foreground">{emptyText}</p>
                    <Button onClick={onConnect}>{connectLabel}</Button>
                </div>
            )}
        </section>
    );
}

export interface WebhookConfigProps {
    ingress_url?: string;
    url?: string;
    verify_token: string;
    api_version: string;
    is_active: boolean;
    sla_latency?: string;
    signature_verification?: string;
}

export interface ConnectProps {
    channels?: {
        whatsapp: WhatsAppChannelProps;
        instagram: InstagramChannelProps;
        messenger: MessengerChannelProps;
    };
    whatsapp: WhatsAppChannelProps;
    instagram: InstagramChannelProps;
    messenger: MessengerChannelProps;
    webhook: WebhookConfigProps;
}

export default function ConnectChannels(props: ConnectProps) {
    const page = usePage();
    const metaApiVersion = page.props.metaApiVersion;
    const { whatsapp_app_id } = page.props as any;

    const whatsapp = props.channels?.whatsapp || props.whatsapp;
    const instagram = props.channels?.instagram || props.instagram;
    const messenger = props.channels?.messenger || props.messenger;
    const webhook = props.webhook;

    const [syncing, setSyncing] = React.useState(false);
    const [syncingChannel, setSyncingChannel] = React.useState<'whatsapp' | 'instagram' | 'messenger' | null>(null);
    const [manualWabaOpen, setManualWabaOpen] = React.useState(false);
    // Set when one Facebook login reaches several accounts and the admin must pick one.
    const [accountChoice, setAccountChoice] = React.useState<{
        channelType: 'whatsapp' | 'instagram' | 'messenger';
        token: string;
        message: string;
        choices: AccountChoice[];
    } | null>(null);
    const [webhookTokenOpen, setWebhookTokenOpen] = React.useState(false);
    const [pageRolesOpen, setPageRolesOpen] = React.useState(false);
    const [disconnectState, setDisconnectState] = React.useState<{
        open: boolean;
        type: 'whatsapp' | 'instagram' | 'messenger' | null;
        name: string;
    }>({ open: false, type: null, name: '' });

    const [copiedKey, setCopiedKey] = React.useState<string | null>(null);

    // Copy to clipboard helper
    const handleCopy = (text: string, keyName: string, label: string) => {
        if (!text) {
return;
}

        navigator.clipboard.writeText(text);
        setCopiedKey(keyName);
        toast.success(`${label} copied to clipboard`);
        setTimeout(() => setCopiedKey(null), 2000);
    };

    // Initialize Meta Facebook SDK for OAuth Signup
    React.useEffect(() => {
        const appId = whatsapp_app_id || '1373033030986851';

        if ((window as any).FB) {
            return;
        }

        (window as any).fbAsyncInit = function () {
            (window as any).FB.init({
                appId: appId,
                autoLogAppEvents: true,
                xfbml: true,
                version: metaApiVersion,
            });
        };

        const script = document.createElement('script');
        script.src = 'https://connect.facebook.net/en_US/sdk.js';
        script.async = true;
        script.defer = true;
        document.body.appendChild(script);
    }, [whatsapp_app_id]);

    // Send a Facebook Login token; the server connects the one account it can
    // reach, or answers with the accounts to choose from.
    const connectWithToken = async (
        channelType: 'whatsapp' | 'instagram' | 'messenger',
        token: string,
        externalId?: string,
    ) => {
        setSyncingChannel(channelType);

        try {
            const res = await fetch(`/dashboard/connect/${channelType}/token`, {
                method: 'POST',
                headers: jsonHeaders(),
                body: JSON.stringify({ access_token: token, external_id: externalId }),
            });
            const data = await res.json().catch(() => ({}));

            if (res.ok) {
                setAccountChoice(null);
                toast.success(data.message ?? 'Channel connected.');
                router.reload();
            } else if (Array.isArray(data.choices) && data.choices.length > 1) {
                setAccountChoice({ channelType, token, message: data.message, choices: data.choices });
            } else {
                toast.error(data.message ?? 'Meta did not allow this connection.');
            }
        } catch {
            toast.error('Could not reach the server. Please try again.');
        } finally {
            setSyncingChannel(null);
        }
    };

    // Launch Meta OAuth
    const launchMetaOAuth = (channelType: 'whatsapp' | 'instagram' | 'messenger' = 'whatsapp') => {
        if (!(window as any).FB) {
            toast.info('Meta OAuth SDK loading. Opening manual credentials modal...');
            setManualWabaOpen(true);

            return;
        }

        const scope =
            channelType === 'whatsapp'
                ? 'whatsapp_business_management,whatsapp_business_messaging'
                : channelType === 'instagram'
                ? 'instagram_basic,instagram_manage_messages,pages_show_list,pages_read_engagement'
                : 'pages_messaging,pages_show_list,pages_read_engagement';

        (window as any).FB.login(
            (response: any) => {
                if (response.authResponse?.accessToken) {
                    connectWithToken(channelType, response.authResponse.accessToken);
                } else {
                    toast.error('Meta Login was cancelled or not authorized.');
                }
            },
            { scope, return_scopes: true }
        );
    };

    // Sync channels action
    const handleSyncChannels = () => {
        setSyncing(true);
        router.post(
            '/dashboard/connect/sync',
            {},
            {
                onSuccess: () => {
                    toast.success('Channels synchronized successfully with the Meta Graph API.');
                },
                onError: () => {
                    toast.error('Channel synchronization completed with notices.');
                },
                onFinish: () => setSyncing(false),
            }
        );
    };

    // Test ping action
    const handleTestPing = (channelType: string) => {
        router.post(
            `/dashboard/connect/${channelType}/test-ping`,
            {},
            // The server answers with what it actually knows, as a flash toast.
            { preserveScroll: true }
        );
    };

    // Open disconnect modal
    const handleOpenDisconnect = (type: 'whatsapp' | 'instagram' | 'messenger', name: string) => {
        setDisconnectState({ open: true, type, name });
    };


    return (
        <>
            <Head title="Channels" />

            <div className="flex flex-col gap-6 text-left">
                {/* 1. Page Header & Action Bar */}
                <PageHeader
                    title="Channels"
                    description="Connect WhatsApp, Instagram and Messenger so their chats arrive in one inbox."
                >
                    <Button
                        variant="outline"
                        disabled={syncing}
                        onClick={handleSyncChannels}
                    >
                        <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
                        <span>Refresh</span>
                    </Button>
                    <Button
                        variant="outline"
                        onClick={() => setManualWabaOpen(true)}
                    >
                        <Key className="h-3.5 w-3.5" />
                        <span>Add with keys</span>
                    </Button>
                    <Button
                        onClick={() => launchMetaOAuth('whatsapp')}
                    >
                        <Plus className="h-3.5 w-3.5" />
                        <span>Connect with Facebook</span>
                    </Button>
                </PageHeader>

                {/* 2. Channel Cards Grid (3 Columns) */}
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2 xl:grid-cols-3">
                    <ChannelCard
                        channel="whatsapp"
                        account={whatsapp.display_phone_number || whatsapp.phone_number || whatsapp.verified_name || 'WhatsApp Business'}
                        picture={whatsapp.profile_picture_url}
                        connected={whatsapp.is_connected}
                        syncing={syncingChannel === 'whatsapp'}
                        rows={[
                            { label: 'Name', value: whatsapp.display_name || whatsapp.verified_name },
                            { label: 'Quality', value: whatsapp.quality_rating },
                            { label: 'Daily limit', value: whatsapp.messaging_limit },
                            { label: 'Reply window', value: whatsapp.message_window },
                            { label: 'Phone number ID', value: whatsapp.phone_number_id, copyable: true },
                            { label: 'Business account ID', value: whatsapp.waba_id, copyable: true },
                        ]}
                        emptyText="Answer WhatsApp chats and send campaigns from your business number."
                        connectLabel="Connect WhatsApp"
                        onConnect={() => setManualWabaOpen(true)}
                        onCopy={(text, label) => handleCopy(text, label, label)}
                        copied={copiedKey}
                        onDisconnect={() => handleOpenDisconnect('whatsapp', 'WhatsApp Business')}
                    >
                        <Button variant="outline" onClick={() => router.visit('/dashboard/templates')}>
                            Templates
                        </Button>
                        <Button variant="outline" onClick={() => handleTestPing('whatsapp')}>
                            Send a test
                        </Button>
                    </ChannelCard>

                    <ChannelCard
                        channel="instagram"
                        account={`@${instagram.username || 'instagram_account'}`}
                        picture={instagram.profile_picture_url}
                        connected={instagram.is_connected}
                        syncing={syncingChannel === 'instagram'}
                        rows={[
                            { label: 'Name', value: instagram.profile_name || instagram.username },
                            { label: 'Account type', value: instagram.account_type },
                            { label: 'Permissions', value: instagram.permissions },
                            { label: 'Handover', value: instagram.handover_mode },
                            { label: 'Meta portfolio', value: instagram.meta_portfolio },
                            { label: 'Instagram ID', value: instagram.ig_scoped_id, copyable: true },
                        ]}
                        emptyText="Answer Instagram direct messages. You need an Instagram business account."
                        connectLabel="Connect Instagram"
                        onConnect={() => launchMetaOAuth('instagram')}
                        onCopy={(text, label) => handleCopy(text, label, label)}
                        copied={copiedKey}
                        onDisconnect={() => handleOpenDisconnect('instagram', 'Instagram Direct')}
                    >
                        <Button variant="outline" onClick={() => launchMetaOAuth('instagram')}>
                            Refresh access
                        </Button>
                        <Button variant="outline" onClick={() => handleTestPing('instagram')}>
                            Send a test
                        </Button>
                    </ChannelCard>

                    <ChannelCard
                        channel="messenger"
                        account={messenger.page_name || 'Facebook Page'}
                        picture={messenger.profile_picture_url}
                        connected={messenger.is_connected}
                        syncing={syncingChannel === 'messenger'}
                        rows={[
                            { label: 'Facebook page', value: messenger.linked_page || messenger.page_name },
                            { label: 'Category', value: messenger.category },
                            { label: 'Status', value: messenger.messaging_state },
                            { label: 'Response rate', value: messenger.response_rate },
                            { label: 'Receives', value: messenger.subscribed_fields },
                            { label: 'Page ID', value: messenger.page_id, copyable: true },
                        ]}
                        emptyText="Answer messages people send to your Facebook page."
                        connectLabel="Connect Messenger"
                        onConnect={() => launchMetaOAuth('messenger')}
                        onCopy={(text, label) => handleCopy(text, label, label)}
                        copied={copiedKey}
                        onDisconnect={() => handleOpenDisconnect('messenger', 'Facebook Messenger')}
                    >
                        <Button variant="outline" onClick={() => setPageRolesOpen(true)}>
                            Page roles
                        </Button>
                        <Button variant="outline" onClick={() => handleTestPing('messenger')}>
                            Send a test
                        </Button>
                    </ChannelCard>
                </div>

                <p className="text-sm text-muted-foreground">
                    New messages arrive on their own once a channel is connected. For webhooks and keys, open{' '}
                    <Link href="/dashboard/developer" className="font-medium text-brand-700 underline underline-offset-4 dark:text-brand-300">
                        Developer
                    </Link>
                    .
                </p>
            </div>

            {/* Modals & Dialogs */}
            <ChooseAccountModal
                open={accountChoice !== null}
                message={accountChoice?.message ?? ''}
                choices={accountChoice?.choices ?? []}
                submitting={syncingChannel !== null}
                onChoose={(id) => accountChoice && connectWithToken(accountChoice.channelType, accountChoice.token, id)}
                onOpenChange={(open) => !open && setAccountChoice(null)}
            />

            <ManualWabaModal
                open={manualWabaOpen}
                onOpenChange={setManualWabaOpen}
                initialData={{
                    phone_number: whatsapp.phone_number,
                    verified_name: whatsapp.verified_name,
                    waba_id: whatsapp.waba_id,
                    phone_number_id: whatsapp.phone_number_id,
                }}
            />

            <WebhookTokenModal
                open={webhookTokenOpen}
                onOpenChange={setWebhookTokenOpen}
                currentToken={webhook.verify_token}
            />

            <DisconnectModal
                open={disconnectState.open}
                onOpenChange={(open) => setDisconnectState((s) => ({ ...s, open }))}
                channelType={disconnectState.type}
                channelName={disconnectState.name}
            />

            {/* Manage Page Roles Informational Dialog */}
            <Dialog open={pageRolesOpen} onOpenChange={setPageRolesOpen}>
                <DialogContent className="sm:max-w-md border-border/80 bg-card text-card-foreground">
                    <DialogHeader>
                        <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400">
                            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-500/10">
                                <Users className="h-5 w-5" />
                            </div>
                            <div>
                                <DialogTitle className="text-lg font-bold text-foreground">
                                    Facebook Page Roles & Permissions
                                </DialogTitle>
                                <DialogDescription className="text-xs text-muted-foreground">
                                    Manage permissions and system user roles for {messenger.page_name || 'Facebook Page'}.
                                </DialogDescription>
                            </div>
                        </div>
                    </DialogHeader>

                    <div className="space-y-3 py-2 text-xs text-muted-foreground">
                        <div className="rounded-lg border border-border/60 bg-muted/30 p-3 space-y-1.5">
                            <div className="font-semibold text-foreground">System User Role: Administrator</div>
                            <p className="text-2xs">
                                Granted full access to messaging webhooks, handover protocol, and lead management.
                            </p>
                        </div>
                        <div className="rounded-lg border border-border/60 bg-muted/30 p-3 space-y-1.5">
                            <div className="font-semibold text-foreground">Subscribed Event Fields</div>
                            <p className="tabular-nums text-2xs text-foreground">
                                {messenger.subscribed_fields || 'Not reported by Meta'}
                            </p>
                        </div>
                    </div>

                    <DialogFooter className="gap-2 sm:gap-0 pt-2">
                        <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => window.open('https://business.facebook.com/settings/pages', '_blank')}
                            className="gap-1.5 text-xs"
                        >
                            <ExternalLink className="h-3.5 w-3.5" />
                            <span>Meta Business Suite</span>
                        </Button>
                        <Button
                            type="button"
                            size="sm"
                            onClick={() => setPageRolesOpen(false)}
                            className="bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium"
                        >
                            Done
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </>
    );
}
