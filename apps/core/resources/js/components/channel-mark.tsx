import { Facebook, Instagram, MessageCircle } from 'lucide-react';
import { cn } from '@/lib/utils';

const CHANNELS = {
    whatsapp: {
        label: 'WhatsApp',
        icon: MessageCircle,
        tint: 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-400',
    },
    instagram: {
        label: 'Instagram',
        icon: Instagram,
        tint: 'bg-fuchsia-500/12 text-fuchsia-700 dark:text-fuchsia-400',
    },
    messenger: {
        label: 'Messenger',
        icon: Facebook,
        tint: 'bg-blue-500/12 text-blue-700 dark:text-blue-400',
    },
} as const;

export function channelMeta(channel?: string | null) {
    return (
        CHANNELS[(channel ?? 'whatsapp') as keyof typeof CHANNELS] ??
        CHANNELS.whatsapp
    );
}

/** The channel a chat came in on, always in the same colour and icon. */
export function ChannelMark({
    channel,
    className,
}: {
    channel?: string | null;
    className?: string;
}) {
    const { label, icon: Icon, tint } = channelMeta(channel);

    return (
        <span
            title={label}
            className={cn(
                'inline-flex size-9 shrink-0 items-center justify-center rounded-lg [&>svg]:size-1/2',
                tint,
                className,
            )}
        >
            <Icon aria-hidden />
            <span className="sr-only">{label}</span>
        </span>
    );
}
