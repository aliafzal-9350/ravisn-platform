import { Link } from '@inertiajs/react';
import AppLogoIcon from '@/components/app-logo-icon';
import { cn } from '@/lib/utils';
import type { AuthLayoutProps } from '@/types';

const EXAMPLE = [
    { from: 'customer', name: 'Customer', text: 'Assalam o alaikum, mera order kab aye ga?' },
    { from: 'ai', name: 'AI', text: 'Wa alaikum assalam! Aap ka order raste mein hai, kal shaam tak pohanch jaye ga.' },
    { from: 'customer', name: 'Customer', text: 'Address change karna hai. Kisi se baat ho sakti hai?' },
    { from: 'team', name: 'Your team', text: 'Ji bilkul, main Sara hoon. Naya address bhej dein, main abhi change kar deti hoon.' },
] as const;

export default function AuthSimpleLayout({
    children,
    title,
    description,
}: AuthLayoutProps) {
    return (
        <div className="grid min-h-svh bg-card lg:grid-cols-[1.1fr_1fr]">
            <aside className="relative hidden flex-col justify-between gap-12 overflow-hidden bg-sidebar bg-chevrons p-12 text-white lg:flex xl:p-16">
                <Brand />
                <div className="mx-auto w-full max-w-lg">
                    <p className="text-4xl leading-tight font-semibold tracking-tight text-balance xl:text-5xl xl:leading-[1.1]">
                        Every customer gets an answer, day or night.
                    </p>
                    <ol className="mt-10 flex flex-col gap-3" aria-label="An example chat">
                        {EXAMPLE.map((message) => (
                            <li
                                key={message.text}
                                className={cn(
                                    'max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed',
                                    message.from === 'customer' && 'self-start rounded-bl-md bg-white/10',
                                    message.from === 'ai' && 'self-end rounded-br-md bg-brand-600',
                                    message.from === 'team' && 'self-end rounded-br-md bg-[#f2a93b] text-slate-950',
                                )}
                            >
                                <span className="mb-0.5 block text-2xs font-semibold opacity-80">{message.name}</span>
                                {message.text}
                            </li>
                        ))}
                    </ol>
                </div>
                <p className="text-sm text-sidebar-foreground">WhatsApp, Instagram and Messenger in one inbox.</p>
            </aside>

            <div className="flex flex-col">
                <div className="bg-sidebar bg-chevrons px-6 pt-8 pb-14 text-white lg:hidden">
                    <Brand />
                </div>
                <main className="-mt-6 flex flex-1 flex-col justify-center rounded-t-3xl bg-card px-6 py-10 max-lg:justify-start lg:mt-0 lg:rounded-none lg:px-12">
                    <div className="mx-auto w-full max-w-sm">
                        <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">{title}</h1>
                        {description && <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{description}</p>}
                        <div className="mt-8">{children}</div>
                    </div>
                </main>
                <footer className="flex flex-wrap justify-center gap-x-5 gap-y-1 px-6 py-5 text-xs text-muted-foreground">
                    <span className="py-1">&copy; {new Date().getFullYear()} RAVISN</span>
                    <Link href="/privacy" className="py-1 underline-offset-4 hover:text-foreground hover:underline">
                        Privacy policy
                    </Link>
                    <Link href="/terms" className="py-1 underline-offset-4 hover:text-foreground hover:underline">
                        Terms and conditions
                    </Link>
                </footer>
            </div>
        </div>
    );
}

function Brand() {
    return (
        <Link href="/" className="flex items-center gap-3 self-start">
            <AppLogoIcon onDark className="h-10" />
            <span className="text-xl font-semibold">RAVISN</span>
        </Link>
    );
}
