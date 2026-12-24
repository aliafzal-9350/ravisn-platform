import { Head, Link, router, usePoll } from '@inertiajs/react';
import { RefreshCw } from 'lucide-react';
import * as React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Progress } from '@/components/ui/progress';
import { Textarea } from '@/components/ui/textarea';

interface Topic {
    name: string;
    summary: string;
    chats: number;
    unhappy: number;
    examples: { id: string; name: string }[];
}

interface Suggestion {
    id: string;
    question: string;
    answer: string | null;
    asked: number;
}

type Scores = { accuracy: number; helpfulness: number; tone: number };

interface WeakReply extends Scores {
    id: string;
    thread_id: string;
    text: string;
    author: string;
    problem: string | null;
    sent_at: string;
}

interface Props {
    days: number;
    daily: boolean;
    running: boolean;
    last: { finished_at: string; problem: string | null; replies_checked: number } | null;
    topics: Topic[];
    chats: { read: number; total: number };
    suggestions: Suggestion[];
    quality: ({ by_ai: boolean; replies: number } & Scores)[];
    weak: WeakReply[];
}

const POINTS: [keyof Scores, string][] = [
    ['accuracy', 'Correct'],
    ['helpfulness', 'Helpful'],
    ['tone', 'Polite'],
];

const chatLink = (thread: string) => `/dashboard/inbox?thread_id=${thread}`;
const dateTime = (value: string) => new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });

function SuggestionForm({ suggestion }: { suggestion: Suggestion }) {
    const [question, setQuestion] = React.useState(suggestion.question);
    const [answer, setAnswer] = React.useState(suggestion.answer ?? '');
    const [busy, setBusy] = React.useState(false);

    const send = (data: Record<string, string>) =>
        router.patch(`/dashboard/insights/suggestions/${suggestion.id}`, data, {
            preserveScroll: true,
            onStart: () => setBusy(true),
            onFinish: () => setBusy(false),
        });

    return (
        <li className="flex flex-col gap-3 py-4">
            <div className="flex flex-wrap items-center gap-2">
                <Badge variant="outline">Asked {suggestion.asked === 1 ? 'once' : `${suggestion.asked} times`}</Badge>
                {suggestion.answer && <Badge variant="secondary">Draft from your team&apos;s reply</Badge>}
            </div>
            <div className="grid gap-1.5">
                <Label htmlFor={`question-${suggestion.id}`}>Question</Label>
                <Input id={`question-${suggestion.id}`} maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} />
            </div>
            <div className="grid gap-1.5">
                <Label htmlFor={`answer-${suggestion.id}`}>Answer</Label>
                <Textarea
                    id={`answer-${suggestion.id}`}
                    rows={3}
                    maxLength={2000}
                    placeholder="Nobody has answered this in a chat yet. Write the answer here."
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                />
            </div>
            <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={busy || !question.trim() || !answer.trim()} onClick={() => send({ status: 'added', question, answer })}>
                    Add to knowledge base
                </Button>
                <Button size="sm" variant="outline" disabled={busy} onClick={() => send({ status: 'dismissed' })}>
                    Dismiss
                </Button>
            </div>
        </li>
    );
}

export default function InsightsIndex({ days, daily, running, last, topics, chats, suggestions, quality, weak }: Props) {
    const { start, stop } = usePoll(5000, {}, { autoStart: false });

    React.useEffect(() => {
        if (running) {
            start();
        } else {
            stop();
        }

        return stop;
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [running]);

    const most = Math.max(1, ...topics.map((topic) => topic.chats));

    return (
        <>
            <Head title="Insights" />
            <div className="flex flex-col gap-6 text-left">
                <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="min-w-0">
                        <h1 className="text-2xl font-semibold tracking-tight text-foreground md:text-[1.75rem] md:leading-9">
                            Insights
                        </h1>
                        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
                            What customers wrote about in the last {days} days, what the AI could not answer, and how good the replies were.
                        </p>
                        {last && (
                            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
                                Last report: {dateTime(last.finished_at)}, {last.replies_checked} replies checked.
                            </p>
                        )}
                        {last?.problem && (
                            <p role="alert" className="mt-1 text-xs text-destructive">
                                {last.problem} Older results are still shown.
                            </p>
                        )}
                    </div>
                    <div className="flex flex-col items-start gap-3 sm:items-end">
                        <Button disabled={running} onClick={() => router.post('/dashboard/insights', {}, { preserveScroll: true })}>
                            <RefreshCw className={running ? 'animate-spin' : ''} /> {running ? 'Reading your chats…' : 'Make a new report'}
                        </Button>
                        <div className="flex items-center gap-2">
                            <Checkbox
                                id="daily"
                                checked={daily}
                                onCheckedChange={(checked) => router.put('/dashboard/insights/daily', { daily: checked === true }, { preserveScroll: true })}
                            />
                            <Label htmlFor="daily" className="text-xs">
                                Make one every night
                            </Label>
                        </div>
                    </div>
                </div>

                <Card>
                    <CardHeader>
                        <CardTitle>What customers write about</CardTitle>
                        <CardDescription>
                            {chats.read < chats.total ? `The latest ${chats.read} of ${chats.total} chats.` : `${chats.read} chats.`}
                        </CardDescription>
                    </CardHeader>
                    <CardContent>
                        {topics.length === 0 && (
                            <p className="text-xs text-muted-foreground">Nothing here yet. Make a report once customers have written to you.</p>
                        )}
                        <ul className="divide-y divide-border">
                            {topics.map((topic) => (
                                <li key={topic.name} className="grid gap-2 py-3 text-xs">
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                        <p className="text-sm font-semibold text-foreground">{topic.name}</p>
                                        <div className="flex items-center gap-2">
                                            {topic.unhappy > 0 && <Badge variant="destructive">{topic.unhappy} unhappy</Badge>}
                                            <span className="tabular-nums text-muted-foreground">
                                                {topic.chats} {topic.chats === 1 ? 'chat' : 'chats'}
                                            </span>
                                        </div>
                                    </div>
                                    <Progress value={topic.chats} max={most} className="h-2" aria-hidden />
                                    <p className="text-muted-foreground">{topic.summary}</p>
                                    {topic.examples.length > 0 && (
                                        <p className="text-muted-foreground">
                                            Examples:{' '}
                                            {topic.examples.map((example, index) => (
                                                <React.Fragment key={example.id}>
                                                    {index > 0 && ', '}
                                                    <Link href={chatLink(example.id)} className="text-foreground underline underline-offset-2">
                                                        {example.name}
                                                    </Link>
                                                </React.Fragment>
                                            ))}
                                        </p>
                                    )}
                                </li>
                            ))}
                        </ul>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle>Questions the AI could not answer</CardTitle>
                        <CardDescription>
                            Check the answer and add it. The AI uses it for the next customer who asks. Nothing is added without you.
                        </CardDescription>
                    </CardHeader>
                    <CardContent>
                        {suggestions.length === 0 && <p className="text-xs text-muted-foreground">No open questions.</p>}
                        <ul className="divide-y divide-border">
                            {suggestions.map((suggestion) => (
                                <SuggestionForm key={suggestion.id} suggestion={suggestion} />
                            ))}
                        </ul>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle>Quality of replies</CardTitle>
                        <CardDescription>
                            An AI model scores each reply from 1 (bad) to 5 (very good). It can be wrong, so read the chat before you judge a colleague.
                        </CardDescription>
                    </CardHeader>
                    <CardContent className="grid gap-5">
                        {quality.length === 0 && <p className="text-xs text-muted-foreground">No replies have been scored yet.</p>}
                        <div className="grid gap-4 sm:grid-cols-2">
                            {[...quality]
                                .sort((a, b) => Number(b.by_ai) - Number(a.by_ai))
                                .map((group) => (
                                    <div key={String(group.by_ai)} className="grid gap-3 rounded-lg border border-border p-4 text-xs">
                                        <p className="font-semibold text-foreground">
                                            {group.by_ai ? 'AI' : 'Your team'}{' '}
                                            <span className="font-normal text-muted-foreground">
                                                {group.replies} {group.replies === 1 ? 'reply' : 'replies'}
                                            </span>
                                        </p>
                                        {POINTS.map(([key, label]) => (
                                            <div key={key} className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2">
                                                <span className="text-muted-foreground">{label}</span>
                                                <Progress
                                                    value={group[key]}
                                                    max={5}
                                                    // Blue is the AI and amber is the team, as everywhere else.
                                                    className={group.by_ai ? 'h-2' : 'h-2 *:bg-chart-2'}
                                                    aria-hidden
                                                />
                                                <span className="text-right font-semibold tabular-nums">{group[key].toFixed(1)}</span>
                                            </div>
                                        ))}
                                    </div>
                                ))}
                        </div>
                        {weak.length > 0 && (
                            <div>
                                <h2 className="text-xs font-semibold text-foreground">Replies to look at</h2>
                                <ul className="divide-y divide-border">
                                    {weak.map((reply) => (
                                        <li key={reply.id} className="grid gap-1.5 py-3 text-xs">
                                            <div className="flex flex-wrap items-center gap-2">
                                                <Badge variant="outline">{reply.author}</Badge>
                                                {POINTS.filter(([key]) => reply[key] <= 3).map(([key, label]) => (
                                                    <Badge key={key} variant="destructive">
                                                        {label} {reply[key]}/5
                                                    </Badge>
                                                ))}
                                                <span className="text-muted-foreground">{dateTime(reply.sent_at)}</span>
                                            </div>
                                            <p className="break-words text-foreground">{reply.text}</p>
                                            {reply.problem && <p className="text-muted-foreground">{reply.problem}</p>}
                                            <Link href={chatLink(reply.thread_id)} className="inline-flex min-h-10 w-fit items-center text-sm font-medium text-foreground underline underline-offset-2 md:min-h-8">
                                                Open chat
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                            </div>
                        )}
                    </CardContent>
                </Card>
            </div>
        </>
    );
}
