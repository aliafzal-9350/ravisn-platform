import { Link } from '@inertiajs/react';
import { ArrowLeft } from 'lucide-react';
import AppLogoIcon from '@/components/app-logo-icon';

/** The top of the public privacy, terms and data deletion pages. */
export function LegalHeader({
    title,
    updated,
}: {
    title: string;
    updated: string;
}) {
    return (
        <header className="bg-sidebar bg-chevrons text-white">
            <div className="mx-auto flex max-w-4xl items-center justify-between gap-4 px-4 pt-5 sm:px-6">
                <a
                    href="https://ravisn.com"
                    className="flex items-center gap-3 rounded-lg text-lg font-semibold"
                >
                    <AppLogoIcon onDark className="h-9 w-auto" />
                    RAVISN
                </a>
                <Link
                    href="/login"
                    className="inline-flex h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium text-white/85 hover:bg-white/10 hover:text-white"
                >
                    <ArrowLeft className="size-4" />
                    Log in
                </Link>
            </div>
            <div className="mx-auto max-w-4xl px-4 pt-12 pb-10 sm:px-6 sm:pt-16">
                <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
                    {title}
                </h1>
                <p className="mt-3 text-sm text-white/75">{updated}</p>
            </div>
        </header>
    );
}
