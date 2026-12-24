import { Head, Link } from '@inertiajs/react';
import {
    ChevronRight,
    CircleCheck,
    FileText,
    Lock,
    Palette,
    ShieldCheck,
    Trash2,
    User,
} from 'lucide-react';
import { PageHeader } from '@/components/page-header';
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from '@/components/ui/card';
import { DATA_PROTECTION_FACTS } from '@/lib/data-protection';

const ACCOUNT = [
    {
        title: 'Profile',
        text: 'Your name and email address',
        href: '/settings/profile',
        icon: User,
    },
    {
        title: 'Security',
        text: 'Password, two-step login and passkeys',
        href: '/settings/security',
        icon: Lock,
    },
    {
        title: 'Appearance',
        text: 'Light, dark, or the same as your device',
        href: '/settings/appearance',
        icon: Palette,
    },
];

const LEGAL = [
    {
        title: 'Privacy policy',
        text: 'What is stored, who receives it and for how long',
        href: '/dashboard/privacy',
        icon: ShieldCheck,
    },
    {
        title: 'Terms of service',
        text: 'The rules for using RAVISN and WhatsApp',
        href: '/dashboard/terms',
        icon: FileText,
    },
    {
        title: 'Data deletion',
        text: 'How to remove contacts, chats or your account',
        href: '/dashboard/data-deletion',
        icon: Trash2,
    },
];

function LinkList({ title, items }: { title: string; items: typeof ACCOUNT }) {
    return (
        <section>
            <h2 className="mb-3 text-base font-semibold">{title}</h2>
            <ul className="divide-y overflow-hidden rounded-xl border bg-card">
                {items.map(({ title: name, text, href, icon: Icon }) => (
                    <li key={href}>
                        <Link
                            href={href}
                            className="flex items-center gap-4 p-4 transition-colors hover:bg-muted/60"
                        >
                            <Icon className="size-5 shrink-0 text-brand-700 dark:text-brand-300" />
                            <span className="min-w-0 flex-1">
                                <span className="block font-medium">
                                    {name}
                                </span>
                                <span className="block text-sm text-muted-foreground">
                                    {text}
                                </span>
                            </span>
                            <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
                        </Link>
                    </li>
                ))}
            </ul>
        </section>
    );
}

export default function SettingsIndex() {
    return (
        <>
            <Head title="Settings" />

            <div className="flex flex-col gap-6 text-left">
                <PageHeader
                    title="Settings"
                    description="Your account, and how customer data is handled."
                />

                <div className="grid items-start gap-6 lg:grid-cols-2">
                    <LinkList title="Your account" items={ACCOUNT} />
                    <LinkList title="Privacy and terms" items={LEGAL} />
                </div>

                <Card>
                    <CardHeader>
                        <CardTitle>How customer data is protected</CardTitle>
                        <CardDescription>
                            What is encrypted, who receives it and how long it
                            is kept.
                        </CardDescription>
                    </CardHeader>
                    <CardContent>
                        <ul className="grid gap-x-8 gap-y-5 md:grid-cols-2">
                            {DATA_PROTECTION_FACTS.map((fact) => (
                                <li
                                    key={fact.title}
                                    className="flex gap-3 text-sm"
                                >
                                    <CircleCheck className="mt-0.5 size-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                                    <span>
                                        <span className="block font-medium">
                                            {fact.title}
                                        </span>
                                        <span className="text-muted-foreground">
                                            {fact.text}
                                        </span>
                                    </span>
                                </li>
                            ))}
                        </ul>
                    </CardContent>
                </Card>
            </div>
        </>
    );
}
