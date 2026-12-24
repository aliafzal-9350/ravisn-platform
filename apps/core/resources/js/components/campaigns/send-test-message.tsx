import { Send } from 'lucide-react';
import * as React from 'react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

/** Sends the campaign's message to one number, to check it before the customers get it. */
export function SendTestMessage({ campaignId }: { campaignId: string | number }) {
    const [phone, setPhone] = React.useState('');
    const [sending, setSending] = React.useState(false);

    const send = async (event: React.FormEvent) => {
        event.preventDefault();
        setSending(true);

        try {
            const response = await fetch(`/dashboard/campaigns/${campaignId}/test`, {
                method: 'POST',
                body: JSON.stringify({ phone_number: phone }),
                headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
            });
            const { message } = await response.json();
            (response.ok ? toast.success : toast.error)(message);
        } catch {
            toast.error('The test message could not be sent. Please try again.');
        } finally {
            setSending(false);
        }
    };

    return (
        <form onSubmit={send} className="flex flex-col gap-3 rounded-xl border bg-card p-5 sm:flex-row sm:items-end">
            <div className="sm:w-80">
                <Label htmlFor="test-phone">Send a test to your own number first</Label>
                <p id="test-phone-help" className="mt-1 mb-2 text-xs text-muted-foreground">
                    You get the message exactly as your first customer will. It is not counted in this campaign.
                </p>
                <Input
                    id="test-phone"
                    type="tel"
                    required
                    placeholder="0300 1234567"
                    value={phone}
                    onChange={(event) => setPhone(event.target.value)}
                    aria-describedby="test-phone-help"
                    className="w-full"
                />
            </div>
            <Button type="submit" variant="outline" size="sm" disabled={sending} className="gap-1.5">
                <Send className="h-4 w-4" />
                <span>{sending ? 'Sending…' : 'Send test'}</span>
            </Button>
        </form>
    );
}
