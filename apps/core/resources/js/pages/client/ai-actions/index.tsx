import { Head, router, useForm } from '@inertiajs/react';
import { Bot } from 'lucide-react';
import * as React from 'react';
import InputError from '@/components/input-error';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';

interface Product {
    name: string;
    price: number;
    available?: boolean;
}

interface Settings {
    enabled: boolean;
    timezone: string;
    order_approval_limit: number;
    products: Product[];
    booking: { days: number[]; open: string; close: string; slot_minutes: number };
}

interface ActionRecord {
    id: string;
    customer: string;
    details: string;
    when: string;
    status: string;
}

interface ActionEvent {
    id: number;
    event: string;
    actor: string;
    type: string | null;
    reason: string | null;
    when: string;
}

interface Props {
    settings: Settings;
    bookings: ActionRecord[];
    orders: ActionRecord[];
    followUps: ActionRecord[];
    events: ActionEvent[];
}

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const readable = (value: string) => value.replaceAll('_', ' ');

const OUT_OF_STOCK = /\(?\s*out of stock\s*\)?\s*$/i;

/** One product per line, as "Blue Kurta = 2500" or "Khussa = 3000 (out of stock)". */
const toText = (products: Product[]) =>
    products.map((p) => `${p.name} = ${p.price}${p.available === false ? ' (out of stock)' : ''}`).join('\n');

const fromText = (text: string) =>
    text
        .split('\n')
        .filter((line) => line.trim() !== '')
        .map((written) => {
            const available = !OUT_OF_STOCK.test(written);
            const line = written.replace(OUT_OF_STOCK, '');
            const split = line.lastIndexOf('=');

            return split < 0
                ? { name: line.trim(), price: '', available }
                : { name: line.slice(0, split).trim(), price: line.slice(split + 1).replaceAll(',', '').trim(), available };
        });

function Records({
    title,
    empty,
    type,
    records,
    actions,
}: {
    title: string;
    empty: string;
    type: 'booking' | 'order' | 'follow_up';
    records: ActionRecord[];
    /** Buttons to offer for a record in each status. */
    actions: Record<string, { label: string; status: string }[]>;
}) {
    const change = (record: ActionRecord, status: string) =>
        router.patch(`/dashboard/ai-actions/${type}/${record.id}`, { status }, { preserveScroll: true });

    return (
        <Card>
            <CardHeader>
                <CardTitle className="text-sm">{title}</CardTitle>
            </CardHeader>
            <CardContent>
                {records.length === 0 && <p className="text-xs text-muted-foreground">{empty}</p>}
                <ul className="divide-y divide-border">
                    {records.map((record) => (
                        <li key={record.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
                            <div className="min-w-0">
                                <p className="font-semibold text-foreground">{record.customer}</p>
                                <p className="break-words text-muted-foreground">{record.details}</p>
                                <p className="text-muted-foreground">{record.when}</p>
                            </div>
                            <div className="flex items-center gap-2">
                                <Badge variant={record.status.startsWith('needs') ? 'destructive' : 'outline'}>{readable(record.status)}</Badge>
                                {(actions[record.status] ?? []).map((action) => (
                                    <Button key={action.status} size="sm" variant="outline" onClick={() => change(record, action.status)}>
                                        {action.label}
                                    </Button>
                                ))}
                            </div>
                        </li>
                    ))}
                </ul>
            </CardContent>
        </Card>
    );
}

export default function AiActionsIndex({ settings, bookings, orders, followUps, events }: Props) {
    const { data, setData, transform, put, processing, errors } = useForm({ ...settings, products: toText(settings.products) });
    const allErrors = errors as Record<string, string | undefined>;
    const productError = Object.entries(allErrors).find(([field]) => field.startsWith('products'));

    transform((form) => ({ ...form, products: fromText(form.products) }) as never);

    const setBooking = (change: Partial<Settings['booking']>) => setData('booking', { ...data.booking, ...change });

    const save = (event: React.FormEvent) => {
        event.preventDefault();
        put('/dashboard/ai-actions/settings', { preserveScroll: true });
    };

    return (
        <>
            <Head title="AI Actions" />
            <div className="mx-auto flex max-w-5xl flex-col gap-6 px-1 py-2 text-left">
                <div className="border-b border-border/80 pb-5">
                    <h1 className="flex items-center gap-2 text-2xl font-black tracking-tight text-foreground">
                        <Bot className="h-6 w-6" /> AI Actions
                    </h1>
                    <p className="mt-1 text-xs text-muted-foreground">
                        The AI can take bookings, cash-on-delivery orders and follow-up requests in chat. It always shows the customer the details
                        and waits for their yes. When it is unsure, it hands the chat to your team.
                    </p>
                </div>

                <Card>
                    <CardHeader>
                        <CardTitle className="text-sm">Settings</CardTitle>
                        <CardDescription className="text-xs">The AI only uses these prices and hours.</CardDescription>
                    </CardHeader>
                    <CardContent>
                        <form onSubmit={save} className="flex flex-col gap-5">
                            <div className="flex items-center gap-2">
                                <Checkbox id="enabled" checked={data.enabled} onCheckedChange={(checked) => setData('enabled', checked === true)} />
                                <Label htmlFor="enabled">Let the AI take bookings, orders and follow-ups</Label>
                            </div>

                            <div className="grid gap-2">
                                <Label htmlFor="products">Price list in rupees, one product per line</Label>
                                <Textarea
                                    id="products"
                                    rows={6}
                                    placeholder={'Blue Kurta = 2500\nKhussa = 3000'}
                                    value={data.products}
                                    onChange={(event) => setData('products', event.target.value)}
                                />
                                <p className="text-xs text-muted-foreground">
                                    Add &quot;(out of stock)&quot; after a price and the AI stops selling that product.
                                </p>
                                {productError && (
                                    <InputError message={`Write each line as "name = price", with every name only once. ${productError[1]}`} />
                                )}
                            </div>

                            <div className="grid gap-2 sm:max-w-xs">
                                <Label htmlFor="limit">Orders above this amount need your approval (Rs)</Label>
                                <Input
                                    id="limit"
                                    type="number"
                                    min={0}
                                    value={data.order_approval_limit}
                                    onChange={(event) => setData('order_approval_limit', event.target.valueAsNumber)}
                                />
                                <InputError message={errors.order_approval_limit} />
                            </div>

                            <fieldset className="grid gap-2">
                                <legend className="mb-2 text-sm font-medium">Booking days</legend>
                                <div className="flex flex-wrap gap-4">
                                    {DAYS.map((name, index) => {
                                        const day = index + 1;

                                        return (
                                            <div key={name} className="flex items-center gap-1.5">
                                                <Checkbox
                                                    id={`day-${day}`}
                                                    checked={data.booking.days.includes(day)}
                                                    onCheckedChange={(checked) =>
                                                        setBooking({
                                                            days: checked === true ? [...data.booking.days, day].sort() : data.booking.days.filter((d) => d !== day),
                                                        })
                                                    }
                                                />
                                                <Label htmlFor={`day-${day}`}>{name}</Label>
                                            </div>
                                        );
                                    })}
                                </div>
                            </fieldset>

                            <div className="grid gap-4 sm:grid-cols-4">
                                <div className="grid content-start gap-2">
                                    <Label htmlFor="open">Opens</Label>
                                    <Input id="open" type="time" value={data.booking.open} onChange={(event) => setBooking({ open: event.target.value })} />
                                    <InputError message={allErrors['booking.open']} />
                                </div>
                                <div className="grid content-start gap-2">
                                    <Label htmlFor="close">Closes</Label>
                                    <Input id="close" type="time" value={data.booking.close} onChange={(event) => setBooking({ close: event.target.value })} />
                                    <InputError message={allErrors['booking.close']} />
                                </div>
                                <div className="grid content-start gap-2">
                                    <Label htmlFor="slot">Minutes per booking</Label>
                                    <Input
                                        id="slot"
                                        type="number"
                                        min={5}
                                        max={480}
                                        value={data.booking.slot_minutes}
                                        onChange={(event) => setBooking({ slot_minutes: event.target.valueAsNumber })}
                                    />
                                    <InputError message={allErrors['booking.slot_minutes']} />
                                </div>
                                <div className="grid content-start gap-2">
                                    <Label htmlFor="timezone">Timezone</Label>
                                    <Input id="timezone" value={data.timezone} onChange={(event) => setData('timezone', event.target.value)} />
                                    <InputError message={errors.timezone} />
                                </div>
                            </div>

                            <Button type="submit" disabled={processing} className="self-start">
                                Save settings
                            </Button>
                        </form>
                    </CardContent>
                </Card>

                <Records
                    title="Orders"
                    empty="No orders yet."
                    type="order"
                    records={orders}
                    actions={{
                        needs_approval: [
                            { label: 'Approve', status: 'confirmed' },
                            { label: 'Cancel', status: 'cancelled' },
                        ],
                        confirmed: [{ label: 'Cancel', status: 'cancelled' }],
                    }}
                />
                <Records
                    title="Bookings"
                    empty="No bookings yet."
                    type="booking"
                    records={bookings}
                    actions={{ confirmed: [{ label: 'Cancel', status: 'cancelled' }] }}
                />
                <Records
                    title="Follow-ups"
                    empty="No follow-ups yet."
                    type="follow_up"
                    records={followUps}
                    actions={{
                        scheduled: [{ label: 'Cancel', status: 'cancelled' }],
                        needs_staff: [{ label: 'Close', status: 'cancelled' }],
                    }}
                />

                <Card>
                    <CardHeader>
                        <CardTitle className="text-sm">Activity record</CardTitle>
                        <CardDescription className="text-xs">The last 50 steps by the AI, customers and your team.</CardDescription>
                    </CardHeader>
                    <CardContent>
                        {events.length === 0 && <p className="text-xs text-muted-foreground">Nothing recorded yet.</p>}
                        <ul className="space-y-1.5 text-xs text-muted-foreground">
                            {events.map((event) => (
                                <li key={event.id}>
                                    {event.when}: <span className="font-medium text-foreground">{readable(event.event)}</span> by {event.actor}
                                    {event.type && ` (${readable(event.type)})`}
                                    {event.reason && `: ${readable(event.reason)}`}
                                </li>
                            ))}
                        </ul>
                    </CardContent>
                </Card>
            </div>
        </>
    );
}
