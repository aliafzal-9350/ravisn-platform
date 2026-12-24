import { Head, Link } from '@inertiajs/react';
import {
    Shield,
    Mail,
    Database,
    Clock,
    AlertCircle,
    UserCheck,
    FileCheck,
    } from 'lucide-react';
import { LegalHeader } from '@/components/legal-header';

export default function DataDeletion() {
    return (
        <>
            <Head title="Data Deletion Policy" />
            <div className="min-h-screen bg-slate-50 text-slate-900 antialiased dark:bg-slate-950 dark:text-slate-100">
                <LegalHeader title="How to delete your data" updated="In effect since July 30, 2026" />

                {/* Main Content Area */}
                <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 sm:py-12">
                    <div className="space-y-6 text-slate-700 dark:text-slate-300">
                        {/* Section 1: Overview */}
                        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8 dark:border-slate-800 dark:bg-slate-900">
                            <div className="flex items-center gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-sm font-bold text-brand-700 dark:bg-brand-950 dark:text-brand-400">
                                    1
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Overview &amp; User Autonomy
                                </h2>
                            </div>
                            <div className="mt-4 space-y-3 leading-relaxed text-sm">
                                <p>
                                    At <strong>RAVISN</strong>, we respect your right to privacy and data sovereignty. Under Meta Developer Policies and international data protection laws, RAVISN provides all registered users with complete control over their personal information and Meta WhatsApp Business Account (WABA) data.
                                </p>
                                <p>
                                    You have the right to request or execute the total deletion of your account, associated WhatsApp integration tokens, customer contact lists, automation workflows, and stored communication histories at any time.
                                </p>
                            </div>
                        </section>

                        {/* Section 2: Self-Service Deletion */}
                        <section className="relative overflow-hidden rounded-2xl border-2 border-brand-500/40 bg-gradient-to-b from-brand-50/50 to-white p-6 shadow-md sm:p-8 dark:border-brand-500/30 dark:from-brand-950/20 dark:to-slate-900">
                            <div className="flex items-center gap-3 border-b border-brand-200/80 pb-4 dark:border-brand-800/80">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white shadow-sm">
                                    2
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Option 1: Self-Service Instant Account &amp; Data Deletion
                                </h2>
                            </div>
                            <div className="mt-4 space-y-4 leading-relaxed text-sm">
                                <p className="font-semibold text-slate-900 dark:text-white">
                                    The fastest way to purge your data and disconnect Meta services is directly through your RAVISN Dashboard:
                                </p>

                                <div className="space-y-3 rounded-xl border border-brand-300/70 bg-white p-5 shadow-sm dark:border-brand-800/80 dark:bg-slate-950">
                                    <ol className="space-y-3 text-xs sm:text-sm font-medium">
                                        <li className="flex items-start gap-3">
                                            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-800 dark:bg-brand-950 dark:text-brand-400">
                                                1
                                            </span>
                                            <div>
                                                Log in to your <strong>RAVISN Dashboard</strong> at{' '}
                                                <span className="tabular-nums text-brand-700 dark:text-brand-400">
                                                    https://ravisn.com/login
                                                </span>
                                            </div>
                                        </li>
                                        <li className="flex items-start gap-3">
                                            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-800 dark:bg-brand-950 dark:text-brand-400">
                                                2
                                            </span>
                                            <div>
                                                Navigate to <strong>Account Settings</strong> &gt; <strong>Security</strong> tab in the navigation menu.
                                            </div>
                                        </li>
                                        <li className="flex items-start gap-3">
                                            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-800 dark:bg-brand-950 dark:text-brand-400">
                                                3
                                            </span>
                                            <div>
                                                Scroll to the bottom danger zone and click{' '}
                                                <span className="rounded bg-rose-100 px-2 py-0.5 font-bold text-rose-700 dark:bg-rose-950 dark:text-rose-300">
                                                    Delete Account &amp; Disconnect WABA
                                                </span>
                                                .
                                            </div>
                                        </li>
                                        <li className="flex items-start gap-3">
                                            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-800 dark:bg-brand-950 dark:text-brand-400">
                                                4
                                            </span>
                                            <div>
                                                Confirm your password to authorize immediate revocation of Meta OAuth tokens and database record purging.
                                            </div>
                                        </li>
                                    </ol>
                                </div>
                            </div>
                        </section>

                        {/* Section 3: Email Request Process */}
                        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8 dark:border-slate-800 dark:bg-slate-900">
                            <div className="flex items-center gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-sm font-bold text-brand-700 dark:bg-brand-950 dark:text-brand-400">
                                    3
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Option 2: Email Data Deletion Request Process
                                </h2>
                            </div>
                            <div className="mt-4 space-y-4 text-sm leading-relaxed">
                                <p>
                                    If you cannot access your RAVISN account dashboard or wish to submit a formal data deletion request through our compliance department, follow these steps:
                                </p>

                                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-950">
                                    <div className="flex items-start gap-3">
                                        <Mail className="mt-1 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                        <div className="space-y-2 text-xs sm:text-sm">
                                            <p>
                                                Send an email from your registered account email address to:
                                            </p>
                                            <p className="font-bold text-slate-900 dark:text-white">
                                                Email Target: <a href="mailto:ravisn.uk@gmail.com" className="text-brand-600 underline dark:text-brand-400">ravisn.uk@gmail.com</a>
                                            </p>
                                            <p className="font-bold text-slate-900 dark:text-white">
                                                Subject Line: <span className="tabular-nums text-brand-700 dark:text-brand-400">&quot;Data Deletion Request&quot;</span>
                                            </p>
                                            <p className="text-slate-600 dark:text-slate-400">
                                                Please include your organization name and WhatsApp Phone Number ID (if applicable) to expedite identity verification.
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </section>

                        {/* Section 4: Scope of Data Deleted */}
                        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8 dark:border-slate-800 dark:bg-slate-900">
                            <div className="flex items-center gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-sm font-bold text-brand-700 dark:bg-brand-950 dark:text-brand-400">
                                    4
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Scope of Data Deleted
                                </h2>
                            </div>
                            <div className="mt-4 space-y-4 text-sm leading-relaxed">
                                <p>
                                    When an account deletion request is processed, the following categories of data are permanently destroyed from our active databases and backup stores:
                                </p>
                                <ul className="grid gap-3 sm:grid-cols-2">
                                    <li className="flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-950/40">
                                        <UserCheck className="mt-0.5 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                        <div>
                                            <span className="font-semibold text-slate-900 dark:text-white">Account Credentials:</span>{' '}
                                            User profiles, passwords, emails, and organization structures.
                                        </div>
                                    </li>
                                    <li className="flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-950/40">
                                        <Shield className="mt-0.5 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                        <div>
                                            <span className="font-semibold text-slate-900 dark:text-white">WABA Access Tokens:</span>{' '}
                                            Meta OAuth tokens, Phone Number IDs, and WABA configuration data.
                                        </div>
                                    </li>
                                    <li className="flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-950/40">
                                        <Database className="mt-0.5 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                        <div>
                                            <span className="font-semibold text-slate-900 dark:text-white">Uploaded Contacts &amp; CSVs:</span>{' '}
                                            All uploaded recipient phone numbers, contact groups, and custom fields.
                                        </div>
                                    </li>
                                    <li className="flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-950/40">
                                        <FileCheck className="mt-0.5 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                        <div>
                                            <span className="font-semibold text-slate-900 dark:text-white">Campaign &amp; Chat History:</span>{' '}
                                            Broadcast history, message logs, AI chat transcripts, and webhook payloads.
                                        </div>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* Section 5: Processing Timeline */}
                        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8 dark:border-slate-800 dark:bg-slate-900">
                            <div className="flex items-center gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-sm font-bold text-brand-700 dark:bg-brand-950 dark:text-brand-400">
                                    5
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Processing Timeline &amp; Compliance
                                </h2>
                            </div>
                            <div className="mt-4 space-y-3 leading-relaxed text-sm">
                                <div className="flex items-start gap-3 rounded-lg bg-brand-50/70 p-4 text-brand-900 dark:bg-brand-950/30 dark:text-brand-200 border border-brand-200 dark:border-brand-800">
                                    <Clock className="mt-0.5 h-5 w-5 shrink-0 text-brand-600 dark:text-brand-400" />
                                    <div className="text-xs sm:text-sm">
                                        <p className="font-semibold">30-Day Completion Guarantee</p>
                                        <p className="mt-1 leading-relaxed">
                                            All valid data deletion requests submitted via dashboard self-service or email are acknowledged within 48 hours and fully executed across all primary and secondary storage systems within <strong>30 days</strong>.
                                        </p>
                                    </div>
                                </div>
                            </div>
                        </section>

                        {/* Section 6: Data Retention Exceptions */}
                        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8 dark:border-slate-800 dark:bg-slate-900">
                            <div className="flex items-center gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-sm font-bold text-brand-700 dark:bg-brand-950 dark:text-brand-400">
                                    6
                                </span>
                                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                                    Data Retention Exceptions
                                </h2>
                            </div>
                            <div className="mt-4 space-y-3 leading-relaxed text-sm">
                                <div className="flex items-start gap-3">
                                    <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-slate-500" />
                                    <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400">
                                        Certain limited records may be retained beyond the 30-day window solely to comply with applicable legal, financial, accounting, or regulatory requirements. This includes anonymized, non-identifiable aggregated operational metrics (e.g., total system throughput statistics) and tax/billing transaction logs as required by law.
                                    </p>
                                </div>
                            </div>
                        </section>
                    </div>
                </main>

                {/* Simple Footer */}
                <footer className="border-t border-slate-200 bg-white py-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                    <div className="mx-auto max-w-4xl px-4">
                        <p>&copy; {new Date().getFullYear()} RAVISN Technologies. All rights reserved. Powered by Meta WhatsApp Cloud API.</p>
                        <div className="mt-2 flex flex-wrap justify-center gap-4 text-slate-400">
                            <a href="https://ravisn.com" target="_blank" rel="noopener noreferrer" className="hover:text-brand-600 dark:hover:text-brand-400 font-medium">
                                ravisn.com
                            </a>
                            <span>&bull;</span>
                            <Link href="/privacy" className="hover:text-slate-600 dark:hover:text-slate-200">
                                Privacy Policy
                            </Link>
                            <span>&bull;</span>
                            <Link href="/terms" className="hover:text-slate-600 dark:hover:text-slate-200">
                                Terms of Service
                            </Link>
                            <span>&bull;</span>
                            <Link href="/data-deletion" className="hover:text-slate-600 dark:hover:text-slate-200">
                                Data Deletion
                            </Link>
                            <span>&bull;</span>
                            <Link href="/login" className="hover:text-slate-600 dark:hover:text-slate-200">
                                Login
                            </Link>
                        </div>
                    </div>
                </footer>
            </div>
        </>
    );
}
