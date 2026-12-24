import { Head } from '@inertiajs/react';
import {
    RotateCcw,
    Send,
    } from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { channelMeta } from '@/components/channel-mark';
import { PageHeader } from '@/components/page-header';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';

interface MessageItem {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    timestamp: string;
    provider?: string;
}

interface SimulatorTelemetry {
    intent: string | null;
    provider_route: string | null;
    telemetry: {
        inference_ms: number | null;
        total_ms: number | null;
        prompt_tokens: number | null;
        completion_tokens: number | null;
    };
    lead_score: { score: number | null; category: string | null } | null;
}

/** Shown wherever the AI engine has not reported a value yet. */
const NONE = '—';

const GREETING = 'Send a message to test how your AI agent answers customers, using your knowledge base and your AI instructions.';

interface SimulatorProps {
    initialConfig: {
        channel: string;
        rag_enabled: boolean;
    };
    samplePrompts: string[];
}

export default function SimulatorIndex({ initialConfig, samplePrompts = [] }: SimulatorProps) {
    const [selectedChannel, setSelectedChannel] = React.useState<'whatsapp' | 'instagram' | 'messenger'>('whatsapp');
    const [messages, setMessages] = React.useState<MessageItem[]>([
        {
            id: '1',
            role: 'assistant',
            content: GREETING,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
    ]);
    const [inputText, setInputText] = React.useState('');
    const [isLoading, setIsLoading] = React.useState(false);
    const [lastTelemetry, setLastTelemetry] = React.useState<SimulatorTelemetry | null>(null);

    const messagesEndRef = React.useRef<HTMLDivElement>(null);

    React.useEffect(() => {
        // Scroll the chat only; scrollIntoView would move the whole page too.
        const chat = messagesEndRef.current?.parentElement;
        chat?.scrollTo({ top: chat.scrollHeight, behavior: 'smooth' });
    }, [messages]);

    const handleSendMessage = async (customText?: string) => {
        const textToSend = (customText || inputText).trim();

        if (!textToSend || isLoading) {
return;
}

        const userMsg: MessageItem = {
            id: String(Date.now()),
            role: 'user',
            content: textToSend,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };

        setMessages((prev) => [...prev, userMsg]);
        setInputText('');
        setIsLoading(true);

        try {
            const res = await fetch('/dashboard/simulator/query', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-TOKEN': (document.querySelector('meta[name="csrf-token"]') as any)?.content || '',
                },
                body: JSON.stringify({
                    message: textToSend,
                    channel: selectedChannel,
                }),
            });

            if (res.ok) {
                const data = await res.json();
                const botMsg: MessageItem = {
                    id: String(Date.now() + 1),
                    role: 'assistant',
                    content: data.response,
                    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
                    provider: data.provider_route ?? undefined,
                };
                setMessages((prev) => [...prev, botMsg]);
                setLastTelemetry(data);
            } else {
                const error = await res.json().catch(() => null);
                toast.error(error?.message ?? 'The AI engine could not answer this message.');
            }
        } catch {
            toast.error('Failed to communicate with simulator service.');
        } finally {
            setIsLoading(false);
        }
    };

    const handleReset = () => {
        setMessages([
            {
                id: '1',
                role: 'assistant',
                content: GREETING,
                timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            },
        ]);
        setLastTelemetry(null);
        toast.info('Conversation history reset.');
    };

    return (
        <>
            <Head title="Test the AI" />

            <div className="flex flex-col gap-6 text-left">
                {/* Header */}
                <PageHeader
                    title="Test the AI"
                    description="Write as if you were a customer. Nothing here is sent to anyone."
                >
                    <Button
                        variant="outline"
                        size="sm"
                        onClick={handleReset}
                        className="gap-1.5 text-xs border-border shadow-xs"
                    >
                        <RotateCcw className="h-3.5 w-3.5" />
                        <span>Start again</span>
                    </Button>
                </PageHeader>

                {/* Main 2-Column Sandbox Layout */}
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                    {/* Left Column: Interactive Chat Stream (7 cols) */}
                    <div className="flex flex-col gap-3 lg:col-span-7">
                        <Card className="flex flex-col h-[min(36rem,calc(100dvh-14rem))] gap-0 py-0 border-border/80 bg-card overflow-hidden shadow-xs">
                            {/* Channel the test pretends to come from */}
                            <div className="flex flex-wrap items-center justify-between gap-3 border-b p-3">
                                <span className="text-sm font-medium">Pretend to write from</span>
                                <div className="flex gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Channel">
                                    {(['whatsapp', 'instagram', 'messenger'] as const).map((ch) => (
                                        <button
                                            key={ch}
                                            type="button"
                                            aria-pressed={selectedChannel === ch}
                                            onClick={() => setSelectedChannel(ch)}
                                            className={`h-9 rounded-md px-3 text-sm font-medium transition-colors ${
                                                selectedChannel === ch
                                                    ? 'bg-card text-foreground shadow-xs'
                                                    : 'text-muted-foreground hover:text-foreground'
                                            }`}
                                        >
                                            {channelMeta(ch).label}
                                        </button>
                                    ))}
                                </div>
                            </div>

                            {/* Chat Messages */}
                            <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-3.5 text-xs bg-background/50">
                                {messages.map((msg) => {
                                    const isUser = msg.role === 'user';

                                    return (
                                        <div
                                            key={msg.id}
                                            className={`flex flex-col max-w-[85%] ${
                                                isUser ? 'self-start items-start' : 'self-end items-end'
                                            }`}
                                        >
                                            <div
                                                className={`rounded-2xl px-4 py-2.5 leading-relaxed text-sm ${
                                                    isUser
                                                        ? 'bg-card text-foreground border rounded-bl-none'
                                                        : 'bg-brand-100 text-brand-950 dark:bg-brand-900 dark:text-brand-50 rounded-br-none'
                                                }`}
                                            >
                                                <p className="whitespace-pre-wrap">{msg.content}</p>
                                            </div>
                                            <div className="flex items-center gap-1.5 mt-1 px-1 text-2xs text-muted-foreground">
                                                <span>{msg.timestamp}</span>
                                                {msg.provider && (
                                                    <>
                                                        <span>&bull;</span>
                                                        <span className="text-brand-600 dark:text-brand-400 font-medium">{msg.provider}</span>
                                                    </>
                                                )}
                                            </div>
                                        </div>
                                    );
                                })}

                                {isLoading && (
                                    <div className="self-end flex items-center gap-2 rounded-2xl bg-card border border-border/80 px-4 py-2 text-xs text-muted-foreground">
                                        <div className="flex gap-1">
                                            <div className="size-1.5 rounded-full bg-brand-500 animate-bounce" />
                                            <div className="size-1.5 rounded-full bg-brand-500 animate-bounce [animation-delay:0.2s]" />
                                            <div className="size-1.5 rounded-full bg-brand-500 animate-bounce [animation-delay:0.4s]" />
                                        </div>
                                        <span>The AI is writing…</span>
                                    </div>
                                )}
                                <div ref={messagesEndRef} />
                            </div>

                            {/* Quick Sample Chips */}
                            <div className="px-3 py-2 border-t border-border/60 bg-muted/20 flex flex-col gap-1">
                                <span className="text-2xs font-semibold text-muted-foreground">Try one of these</span>
                                <div className="flex gap-1.5 overflow-x-auto pb-1 no-scrollbar">
                                    {samplePrompts.map((prompt, idx) => (
                                        <button
                                            key={idx}
                                            onClick={() => handleSendMessage(prompt)}
                                            disabled={isLoading}
                                            className="shrink-0 rounded-full border border-border bg-card px-3 py-2 text-xs text-foreground hover:bg-brand-500/10 hover:border-brand-500/40 hover:text-brand-600 transition-colors"
                                        >
                                            {prompt}
                                        </button>
                                    ))}
                                </div>
                            </div>

                            {/* Chat Composer Input */}
                            <form
                                onSubmit={(e) => {
                                    e.preventDefault();
                                    handleSendMessage();
                                }}
                                className="p-3 border-t border-border bg-card flex items-center gap-2"
                            >
                                <Input
                                    placeholder="Write as a customer"
                                    value={inputText}
                                    onChange={(e) => setInputText(e.target.value)}
                                    disabled={isLoading}
                                    className="text-xs bg-background border-border"
                                />
                                <Button
                                    type="submit"
                                    size="sm"
                                    aria-label="Send test message"
                                    disabled={isLoading || !inputText.trim()}
                                    className="shrink-0 px-4"
                                >
                                    <Send className="h-4 w-4" />
                                </Button>
                            </form>
                        </Card>
                    </div>

                    {/* What happened behind the last reply */}
                    <Card className="self-start lg:col-span-5">
                        <CardHeader>
                            <CardTitle>About the last reply</CardTitle>
                            <CardDescription>
                                {lastTelemetry ? 'How the AI read the message and what it used.' : 'Send a message to fill this in.'}
                            </CardDescription>
                        </CardHeader>
                        <CardContent>
                            <dl className="divide-y text-sm">
                                {[
                                    ['The customer wants', lastTelemetry?.intent?.replace('_', ' ') ?? NONE],
                                    ['Lead score', lastTelemetry?.lead_score?.score != null ? `${lastTelemetry.lead_score.score} / 100` : NONE],
                                    ['Lead type', lastTelemetry?.lead_score?.category ?? NONE],
                                    ['Answered by', lastTelemetry?.provider_route ?? NONE],
                                    ['Time taken', lastTelemetry?.telemetry?.total_ms != null ? `${lastTelemetry.telemetry.total_ms} ms` : NONE],
                                    [
                                        'Tokens read / written',
                                        `${lastTelemetry?.telemetry?.prompt_tokens ?? NONE} / ${lastTelemetry?.telemetry?.completion_tokens ?? NONE}`,
                                    ],
                                ].map(([label, value]) => (
                                    <div key={label} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
                                        <dt className="text-muted-foreground">{label}</dt>
                                        <dd className="text-right font-medium first-letter:uppercase">{value}</dd>
                                    </div>
                                ))}
                            </dl>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </>
    );
}
