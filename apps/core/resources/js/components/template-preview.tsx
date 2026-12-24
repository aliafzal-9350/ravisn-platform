import { CornerDownLeft, ExternalLink, FileText, Film, Image, Phone } from 'lucide-react';
import { cn } from '@/lib/utils';

interface TemplatePreviewProps {
    name: string;
    language?: string;
    category?: string;
    headerType?: 'TEXT' | 'IMAGE' | 'VIDEO' | 'DOCUMENT' | 'NONE';
    headerText?: string;
    /** Object URL for locally-selected image/video files */
    headerMediaUrl?: string | null;
    /** The media header format (IMAGE | VIDEO | DOCUMENT) — used when no file is uploaded yet */
    headerMediaType?: 'IMAGE' | 'VIDEO' | 'DOCUMENT';
    bodyText?: string;
    footerText?: string;
    buttons?: Array<{
        type: 'QUICK_REPLY' | 'PHONE_NUMBER' | 'URL';
        text: string;
        phone_number?: string;
        url?: string;
    }>;
    variables?: Record<string, string>;
    className?: string;
}

export function TemplatePreview({
    language,
    category,
    headerType = 'NONE',
    headerText = '',
    headerMediaUrl,
    headerMediaType,
    bodyText = '',
    footerText = '',
    buttons = [],
    variables = {},
    className,
}: TemplatePreviewProps) {
    // Helper to replace variables in text
    const replaceVariables = (text: string) => {
        if (!text) {
            return '';
        }

        let result = text;
        Object.entries(variables).forEach(([key, val]) => {
            result = result.replaceAll(`{{${key}}}`, val || `[${key}]`);
        });

        // For unfilled variables, highlight them
        return result.split(/(\{\{\d+\}\})/).map((part, index) => {
            if (part.startsWith('{{') && part.endsWith('}}')) {
                const varNum = part.slice(2, -2);
                const customVal = variables[varNum];

                return (
                    <span
                        key={index}
                        className="inline-block rounded border border-brand-300/30 bg-brand-100 px-1 text-xs font-semibold text-brand-800 dark:bg-brand-950/50 dark:text-brand-300"
                    >
                        {customVal || `{{${varNum}}}`}
                    </span>
                );
            }

            return part;
        });
    };

    const isMediaHeader =
        headerType === 'IMAGE' ||
        headerType === 'VIDEO' ||
        headerType === 'DOCUMENT';

    const effectiveMediaType = headerMediaType ?? (isMediaHeader ? headerType : undefined);

    return (
        <div
            className={cn(
                'relative mx-auto flex w-full max-w-sm flex-col items-center justify-center overflow-hidden rounded-xl border border-slate-200 bg-slate-100 p-6 dark:border-slate-800 dark:bg-slate-950',
                className,
            )}
        >
            {/* Header info */}
            <div className="absolute top-2 left-3 flex gap-2">
                {category && (
                    <span className="rounded bg-slate-200 px-1.5 py-0.5 text-2xs font-bold text-muted-foreground dark:bg-slate-800">
                        {category}
                    </span>
                )}
                {language && (
                    <span className="rounded bg-slate-200 px-1.5 py-0.5 text-2xs font-bold text-muted-foreground dark:bg-slate-800">
                        {language}
                    </span>
                )}
            </div>

            {/* Chat background simulation */}
            <div className="mt-4 flex w-full flex-col space-y-1.5 rounded-lg border border-[#e1d9cd] bg-[#efeae2] p-4 shadow-inner dark:border-slate-900 dark:bg-[#0b141a]">
                {/* Chat Bubble */}
                <div className="relative max-w-[90%] self-start overflow-hidden rounded-lg rounded-tl-none border border-t-0 border-slate-200/50 bg-white text-left text-foreground shadow-sm dark:border-slate-800/20 dark:bg-[#1f2c34]">
                    {/* ── Media Header ── */}
                    {isMediaHeader && (
                        <>
                            {effectiveMediaType === 'IMAGE' && headerMediaUrl ? (
                                <img
                                    src={headerMediaUrl}
                                    alt="Header media"
                                    className="w-full object-cover"
                                    style={{ maxHeight: '160px' }}
                                />
                            ) : effectiveMediaType === 'IMAGE' ? (
                                /* Placeholder when no image uploaded yet */
                                <div className="flex h-28 w-full flex-col items-center justify-center gap-1.5 bg-slate-200 dark:bg-slate-800">
                                    <Image className="h-7 w-7 text-slate-400" />
                                    <span className="text-2xs text-slate-400">
                                        Image preview
                                    </span>
                                </div>
                            ) : null}

                            {effectiveMediaType === 'VIDEO' && headerMediaUrl ? (
                                <div className="relative flex h-28 w-full items-center justify-center bg-slate-900">
                                    {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
                                    <video
                                        src={headerMediaUrl}
                                        className="h-full w-full object-cover opacity-60"
                                    />
                                    <div className="absolute inset-0 flex items-center justify-center">
                                        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/80">
                                            <Film className="h-5 w-5 text-slate-800" />
                                        </div>
                                    </div>
                                </div>
                            ) : effectiveMediaType === 'VIDEO' ? (
                                <div className="flex h-28 w-full flex-col items-center justify-center gap-1.5 bg-slate-200 dark:bg-slate-800">
                                    <Film className="h-7 w-7 text-slate-400" />
                                    <span className="text-2xs text-slate-400">
                                        Video preview
                                    </span>
                                </div>
                            ) : null}

                            {effectiveMediaType === 'DOCUMENT' && (
                                <div className="flex items-center gap-2.5 border-b border-slate-100 bg-slate-50 px-3 py-2.5 dark:border-slate-700/50 dark:bg-slate-800/50">
                                    <div className="flex h-9 w-9 items-center justify-center rounded bg-rose-100 dark:bg-rose-900/30">
                                        <FileText className="h-4 w-4 text-rose-600 dark:text-rose-400" />
                                    </div>
                                    <div className="flex flex-col">
                                        <span className="text-2xs font-semibold text-foreground">
                                            Document
                                        </span>
                                        <span className="text-2xs text-slate-400">
                                            PDF / DOC / DOCX
                                        </span>
                                    </div>
                                </div>
                            )}
                        </>
                    )}

                    {/* ── Bubble Content ── */}
                    <div className="p-3">
                        {/* Text Header */}
                        {headerType === 'TEXT' && headerText && (
                            <div className="mb-1 text-sm font-bold text-foreground">
                                {replaceVariables(headerText)}
                            </div>
                        )}

                        {/* Body */}
                        <div className="text-sm leading-relaxed whitespace-pre-wrap text-foreground">
                            {bodyText ? (
                                replaceVariables(bodyText)
                            ) : (
                                <span className="text-slate-400 italic">
                                    Enter template body text...
                                </span>
                            )}
                        </div>

                        {/* Footer */}
                        {footerText && (
                            <div className="mt-1 text-2xs text-slate-500 dark:text-slate-400">
                                {replaceVariables(footerText)}
                            </div>
                        )}

                        {/* Time Stamp */}
                        <div className="mt-1 text-right tabular-nums text-2xs text-slate-400 dark:text-slate-500">
                            {new Date().toLocaleTimeString([], {
                                hour: '2-digit',
                                minute: '2-digit',
                            })}
                        </div>
                    </div>
                </div>

                {/* Buttons (drawn as separate elements below/attached to the bubble, like standard WhatsApp Templates) */}
                {buttons && buttons.length > 0 && (
                    <div className="flex w-full max-w-[90%] flex-col gap-1 self-start">
                        {buttons.map((btn, index) => (
                            <div
                                key={index}
                                className="flex cursor-pointer items-center justify-center rounded-lg border border-slate-200/50 bg-white px-3 py-2 text-center text-xs font-semibold text-sky-600 shadow-sm transition-colors hover:bg-slate-50 dark:border-slate-800/20 dark:bg-[#1f2c34] dark:text-sky-400 dark:hover:bg-slate-800/50"
                            >
                                {btn.type === 'QUICK_REPLY' && (
                                    <CornerDownLeft className="mr-1.5 h-3 w-3 shrink-0" />
                                )}
                                {btn.type === 'PHONE_NUMBER' && (
                                    <Phone className="mr-1.5 h-3 w-3 shrink-0" />
                                )}
                                {btn.type === 'URL' && (
                                    <ExternalLink className="mr-1.5 h-3 w-3 shrink-0" />
                                )}
                                {btn.text || 'Button'}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
